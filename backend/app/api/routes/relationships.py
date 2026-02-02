from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select
from app.core.logging import get_logger
from app.database.connection import get_session
from app.models.job import Job
from app.models.relationship import AllFieldsResponse, FieldWithRelationships, MatchStrategy, Relationship, RelationshipApprovalRequest, RelationshipCandidate, RelationshipDetectionRequest, RelationshipRequest, RelationshipResponse, RelationshipType, ValidationStatus
from app.services.relationships.detector import RelationshipDetector
from app.services.relationships.validator import RelationshipValidator
from app.services.relationships.matcher import EntityMatcher
logger = get_logger(__name__)
router = APIRouter(prefix='/api/relationships', tags=['relationships'])

@router.post('/detect', response_model=RelationshipResponse)
def detect_relationships(request: RelationshipDetectionRequest, session: Session=Depends(get_session)):
    if not request.job_ids:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='At least one job_id is required')
    jobs = []
    for job_id in request.job_ids:
        job = session.get(Job, job_id)
        if not job:
            continue
        jobs.append(job)
    if not jobs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='No valid jobs found')
    jobs_with_schema = []
    for job in jobs:
        if job.job_metadata and job.job_metadata.get('schema_detection'):
            jobs_with_schema.append(job)
    if not jobs_with_schema:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='No jobs with schema detection found. Please run diagnosis first.')
    logger.info('Starting relationship detection via API', job_ids=request.job_ids, strategies=request.detection_strategies, min_confidence=request.min_confidence, jobs_with_schema_count=len(jobs_with_schema))
    detector = RelationshipDetector()
    candidates = detector.detect_relationships(jobs_with_schema, strategies=request.detection_strategies, min_confidence=request.min_confidence)
    logger.info('Relationship detection completed via API', candidates_found=len(candidates), job_ids=request.job_ids)
    existing_relationships = session.exec(select(Relationship).where(Relationship.job_id.in_(request.job_ids))).all()
    logger.info('Existing relationships retrieved', existing_count=len(existing_relationships))
    stats = {'total_candidates': len(candidates), 'by_type': {}, 'by_strategy': {}}
    for candidate in candidates:
        rel_type = candidate.relationship_type.value
        strategy = candidate.match_strategy.value
        stats['by_type'][rel_type] = stats['by_type'].get(rel_type, 0) + 1
        stats['by_strategy'][strategy] = stats['by_strategy'].get(strategy, 0) + 1
    candidates_dict = []
    for cand in candidates:
        try:
            if hasattr(cand, 'model_dump'):
                candidates_dict.append(cand.model_dump())
            elif hasattr(cand, 'dict'):
                candidates_dict.append(cand.dict())
            else:
                candidates_dict.append({'source_file_id': cand.source_file_id, 'source_field': cand.source_field, 'source_filename': cand.source_filename, 'target_file_id': cand.target_file_id, 'target_field': cand.target_field, 'target_filename': cand.target_filename, 'relationship_type': cand.relationship_type.value if hasattr(cand.relationship_type, 'value') else str(cand.relationship_type), 'confidence': cand.confidence, 'match_strategy': cand.match_strategy.value if hasattr(cand.match_strategy, 'value') else str(cand.match_strategy), 'evidence': cand.evidence, 'sample_matches': cand.sample_matches})
        except Exception as e:
            pass
    stored_count = 0
    from sqlalchemy.orm.attributes import flag_modified
    for job_id in request.job_ids:
        job = session.get(Job, job_id)
        if job:
            if not job.job_metadata:
                job.job_metadata = {}
            else:
                job.job_metadata = dict(job.job_metadata)
            if 'relationships' not in job.job_metadata:
                job.job_metadata['relationships'] = {}
            else:
                job.job_metadata['relationships'] = dict(job.job_metadata['relationships'])
            job.job_metadata['relationships']['candidates'] = candidates_dict
            job.job_metadata['relationships']['detection_stats'] = stats
            flag_modified(job, 'job_metadata')
            session.add(job)
            stored_count += 1
    
    logger.info('Evaluating relationships', job_ids=request.job_ids)
    try:
        from app.services.evaluation.relationship_evaluator import RelationshipEvaluator
        from app.services.ingestion.manager import IngestionManager
        from app.core.config import get_settings
        
        ingestion_manager = IngestionManager()
        job_data = {}
        for job_id in request.job_ids:
            job = session.get(Job, job_id)
            if job:
                file_path = get_settings().UPLOAD_DIR / job.filename
                if file_path.exists():
                    try:
                        ingestion_result = ingestion_manager.ingest_file(file_path)
                        job_data[job_id] = {'df': ingestion_result['data']}
                    except Exception as e:
                        logger.warning('Failed to load data for evaluation', job_id=job_id, error=str(e))
        
        relationship_evaluator = RelationshipEvaluator()
        relationship_evaluation = relationship_evaluator.evaluate_relationships(
            list(existing_relationships),
            job_data,
            candidates
        )
        
        for job_id in request.job_ids:
            job = session.get(Job, job_id)
            if job:
                if not job.job_metadata:
                    job.job_metadata = {}
                else:
                    job.job_metadata = dict(job.job_metadata)
                job.job_metadata['relationship_evaluation'] = relationship_evaluation.model_dump()
                flag_modified(job, 'job_metadata')
                session.add(job)
        
        logger.info('Relationship evaluation completed and stored', 
                   overall_score=relationship_evaluation.overall_score,
                   grade=relationship_evaluation.evaluation_grade)
    except Exception as e:
        logger.warning('Relationship evaluation failed, continuing without evaluation', error=str(e))
    
    session.commit()
    if request.job_ids:
        verify_job = session.get(Job, request.job_ids[0])
        if verify_job:
            session.expire(verify_job)
            session.refresh(verify_job)
    return RelationshipResponse(relationships=list(existing_relationships), candidates=candidates, detection_stats=stats)

@router.get('/{job_id}', response_model=RelationshipResponse)
def get_relationships(job_id: int, session: Session=Depends(get_session)):
    job = session.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Job not found')
    relationships = session.exec(select(Relationship).where(Relationship.job_id == job_id)).all()
    candidates = []
    if job.job_metadata and job.job_metadata.get('relationships'):
        candidates_data = job.job_metadata.get('relationships', {}).get('candidates', [])
        for cand_data in candidates_data:
            try:
                candidates.append(RelationshipCandidate(**cand_data))
            except Exception as e:
                pass
    return RelationshipResponse(relationships=list(relationships), candidates=candidates, detection_stats={})

@router.get('/fields/all', response_model=AllFieldsResponse)
def get_all_fields_with_relationships(job_ids: str=None, session: Session=Depends(get_session)):
    if not job_ids:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='job_ids query parameter is required (e.g., ?job_ids=1,2,3)')
    try:
        job_id_list = [int(jid.strip()) for jid in job_ids.split(',') if jid.strip()]
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid job_ids format. Expected comma-separated integers (e.g., '1,2,3')")
    if not job_id_list:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='At least one job_id is required')
    jobs = []
    for job_id in job_id_list:
        job = session.get(Job, job_id)
        if job:
            jobs.append(job)
    if not jobs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='No valid jobs found')
    all_relationships = session.exec(select(Relationship).where(Relationship.job_id.in_(job_id_list))).all()
    all_candidates = []
    for job in jobs:
        if job.job_metadata and job.job_metadata.get('relationships'):
            candidates_data = job.job_metadata.get('relationships', {}).get('candidates', [])
            for cand_data in candidates_data:
                try:
                    all_candidates.append(RelationshipCandidate(**cand_data))
                except Exception as e:
                    pass
    relationships_by_field = {}
    for rel in all_relationships:
        source_key = (rel.source_file_id, rel.source_field)
        target_key = (rel.target_file_id, rel.target_field)
        if source_key not in relationships_by_field:
            relationships_by_field[source_key] = []
        relationships_by_field[source_key].append({'type': 'approved', 'relationship_id': rel.id, 'target_file_id': rel.target_file_id, 'target_field': rel.target_field, 'relationship_type': rel.relationship_type.value, 'confidence': rel.confidence, 'match_strategy': rel.match_strategy.value, 'validation_status': rel.validation_status.value})
        if target_key not in relationships_by_field:
            relationships_by_field[target_key] = []
        relationships_by_field[target_key].append({'type': 'approved', 'relationship_id': rel.id, 'source_file_id': rel.source_file_id, 'source_field': rel.source_field, 'relationship_type': rel.relationship_type.value, 'confidence': rel.confidence, 'match_strategy': rel.match_strategy.value, 'validation_status': rel.validation_status.value})
    for cand in all_candidates:
        source_key = (cand.source_file_id, cand.source_field)
        target_key = (cand.target_file_id, cand.target_field)
        if source_key not in relationships_by_field:
            relationships_by_field[source_key] = []
        relationships_by_field[source_key].append({'type': 'candidate', 'target_file_id': cand.target_file_id, 'target_field': cand.target_field, 'target_filename': cand.target_filename, 'relationship_type': cand.relationship_type.value, 'confidence': cand.confidence, 'match_strategy': cand.match_strategy.value, 'evidence': cand.evidence})
        if target_key not in relationships_by_field:
            relationships_by_field[target_key] = []
        relationships_by_field[target_key].append({'type': 'candidate', 'source_file_id': cand.source_file_id, 'source_field': cand.source_field, 'source_filename': cand.source_filename, 'relationship_type': cand.relationship_type.value, 'confidence': cand.confidence, 'match_strategy': cand.match_strategy.value, 'evidence': cand.evidence})
    all_fields = []
    for job in jobs:
        schema = job.job_metadata.get('schema_detection', {}) if job.job_metadata else {}
        fields = schema.get('fields', [])
        if not fields:
            ingestion_metadata = job.job_metadata.get('ingestion_metadata', {}) if job.job_metadata else {}
            pass
        for field_data in fields:
            source_field = field_data.get('source_field')
            if not source_field:
                continue
            field_key = (job.id, source_field)
            field_relationships = relationships_by_field.get(field_key, [])
            all_fields.append(FieldWithRelationships(job_id=job.id, filename=job.filename, source_field=source_field, canonical_field=field_data.get('canonical_field'), data_type=field_data.get('data_type'), relationships=field_relationships))
        if job.job_metadata:
            ingestion_metadata = job.job_metadata.get('ingestion_metadata', {})
    total_relationships = len(all_relationships) + len(all_candidates)
    return AllFieldsResponse(fields=all_fields, total_fields=len(all_fields), total_relationships=total_relationships)

@router.post('', response_model=Relationship, status_code=status.HTTP_201_CREATED)
def create_relationship(request: RelationshipRequest, session: Session=Depends(get_session)):
    source_job = session.get(Job, request.source_file_id)
    target_job = session.get(Job, request.target_file_id)
    if not source_job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f'Source job {request.source_file_id} not found')
    if not target_job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f'Target job {request.target_file_id} not found')
    job_id = request.source_file_id
    existing = session.exec(select(Relationship).where(Relationship.source_file_id == request.source_file_id, Relationship.source_field == request.source_field, Relationship.target_file_id == request.target_file_id, Relationship.target_field == request.target_field)).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Relationship already exists')
    relationship = Relationship(job_id=job_id, source_file_id=request.source_file_id, source_field=request.source_field, target_file_id=request.target_file_id, target_field=request.target_field, relationship_type=request.relationship_type, match_strategy=request.match_strategy or MatchStrategy.EXACT, confidence=request.confidence or 1.0, relationship_metadata=request.metadata, validation_status=ValidationStatus.PENDING)
    session.add(relationship)
    session.commit()
    session.refresh(relationship)
    return relationship

@router.put('/{relationship_id}', response_model=Relationship)
def update_relationship(relationship_id: int, request: RelationshipRequest, session: Session=Depends(get_session)):
    relationship = session.get(Relationship, relationship_id)
    if not relationship:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Relationship not found')
    relationship.source_file_id = request.source_file_id
    relationship.source_field = request.source_field
    relationship.target_file_id = request.target_file_id
    relationship.target_field = request.target_field
    relationship.relationship_type = request.relationship_type
    if request.match_strategy:
        relationship.match_strategy = request.match_strategy
    if request.confidence is not None:
        relationship.confidence = request.confidence
    relationship.relationship_metadata = request.metadata
    session.add(relationship)
    session.commit()
    session.refresh(relationship)
    return relationship

@router.delete('/{relationship_id}', status_code=status.HTTP_204_NO_CONTENT)
def delete_relationship(relationship_id: int, session: Session=Depends(get_session)):
    relationship = session.get(Relationship, relationship_id)
    if not relationship:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Relationship not found')
    session.delete(relationship)
    session.commit()

@router.post('/{job_id}/approve', response_model=RelationshipResponse)
def approve_relationships(job_id: int, request: RelationshipApprovalRequest, session: Session=Depends(get_session)):
    job = session.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Job not found')
    session.expire(job)
    session.refresh(job)
    candidates_data = None
    if job.job_metadata:
        relationships_meta = job.job_metadata.get('relationships', {})
        if relationships_meta:
            candidates_data = relationships_meta.get('candidates', [])
    if not candidates_data:
        all_jobs = session.exec(select(Job)).all()
        for other_job in all_jobs:
            session.expire(other_job)
            session.refresh(other_job)
            if other_job.job_metadata:
                other_relationships = other_job.job_metadata.get('relationships', {})
                if other_relationships:
                    other_candidates = other_relationships.get('candidates', [])
                    if other_candidates and len(other_candidates) > 0:
                        candidates_data = other_candidates
                        break
    if not candidates_data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='No relationship candidates found. Please run detection first.')
    all_candidates = []
    parse_errors = []
    for idx, cand_data in enumerate(candidates_data):
        try:
            if isinstance(cand_data, dict):
                if 'relationship_type' in cand_data and isinstance(cand_data['relationship_type'], str):
                    try:
                        cand_data['relationship_type'] = RelationshipType(cand_data['relationship_type'])
                    except (ValueError, KeyError):
                        pass
                if 'match_strategy' in cand_data and isinstance(cand_data['match_strategy'], str):
                    try:
                        cand_data['match_strategy'] = MatchStrategy(cand_data['match_strategy'])
                    except (ValueError, KeyError):
                        pass
            all_candidates.append(RelationshipCandidate(**cand_data))
        except Exception as e:
            parse_errors.append({'index': idx, 'error': str(e), 'data': str(cand_data)[:200]})
    if not all_candidates:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f'Failed to parse relationship candidates. {len(parse_errors)} errors occurred.')
    approved_relationships = []
    for approved_idx in request.approved_ids:
        if approved_idx < len(all_candidates):
            candidate = all_candidates[approved_idx]
            existing = session.exec(select(Relationship).where(Relationship.source_file_id == candidate.source_file_id, Relationship.source_field == candidate.source_field, Relationship.target_file_id == candidate.target_file_id, Relationship.target_field == candidate.target_field)).first()
            if not existing:
                relationship = Relationship(job_id=job_id, source_file_id=candidate.source_file_id, source_field=candidate.source_field, target_file_id=candidate.target_file_id, target_field=candidate.target_field, relationship_type=candidate.relationship_type, match_strategy=candidate.match_strategy, confidence=candidate.confidence, relationship_metadata={**candidate.evidence, 'source_filename': candidate.source_filename, 'target_filename': candidate.target_filename}, validation_status=ValidationStatus.APPROVED)
                session.add(relationship)
                approved_relationships.append(relationship)
    session.commit()
    remaining_candidates = []
    for idx, candidate in enumerate(all_candidates):
        if idx not in request.approved_ids and idx not in request.rejected_ids:
            if hasattr(candidate, 'model_dump'):
                remaining_candidates.append(candidate.model_dump())
            elif hasattr(candidate, 'dict'):
                remaining_candidates.append(candidate.dict())
            else:
                remaining_candidates.append({'source_file_id': candidate.source_file_id, 'source_field': candidate.source_field, 'source_filename': candidate.source_filename, 'target_file_id': candidate.target_file_id, 'target_field': candidate.target_field, 'target_filename': candidate.target_filename, 'relationship_type': candidate.relationship_type.value if hasattr(candidate.relationship_type, 'value') else candidate.relationship_type, 'confidence': candidate.confidence, 'match_strategy': candidate.match_strategy.value if hasattr(candidate.match_strategy, 'value') else candidate.match_strategy, 'evidence': candidate.evidence, 'sample_matches': candidate.sample_matches})
    source_job = None
    all_jobs = session.exec(select(Job)).all()
    for other_job in all_jobs:
        if other_job.job_metadata and other_job.job_metadata.get('relationships'):
            other_candidates = other_job.job_metadata.get('relationships', {}).get('candidates', [])
            if other_candidates and len(other_candidates) == len(all_candidates):
                source_job = other_job
                break
    if job.job_metadata:
        job.job_metadata.setdefault('relationships', {})['candidates'] = remaining_candidates
        job.job_metadata.setdefault('relationships', {})['approved'] = [r.id for r in approved_relationships]
        session.add(job)
    if source_job and source_job.id != job_id:
        source_job.job_metadata.setdefault('relationships', {})['candidates'] = remaining_candidates
        session.add(source_job)
    session.commit()
    all_relationships = session.exec(select(Relationship).where(Relationship.job_id == job_id)).all()
    return RelationshipResponse(relationships=list(all_relationships), candidates=remaining_candidates, detection_stats={})

@router.post('/{relationship_id}/validate')
def validate_relationship(relationship_id: int, session: Session=Depends(get_session)):
    relationship = session.get(Relationship, relationship_id)
    if not relationship:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Relationship not found')
    source_job = session.get(Job, relationship.source_file_id)
    target_job = session.get(Job, relationship.target_file_id)
    if not source_job or not target_job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Source or target job not found')
    validator = RelationshipValidator()
    validation_result = validator.validate_relationship(relationship, source_job, target_job)
    if validation_result.get('confidence_adjustment'):
        new_confidence = max(0.0, min(1.0, relationship.confidence + validation_result['confidence_adjustment']))
        relationship.confidence = new_confidence
        session.add(relationship)
        session.commit()
    return validation_result