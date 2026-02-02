from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session
from app.core.logging import get_logger
from app.database.connection import get_session
from app.models.job import Job
from app.models.schema import SchemaDetection, SchemaReview
logger = get_logger(__name__)
router = APIRouter(prefix='/api/schema', tags=['schema'])

@router.post('/review', response_model=SchemaReview)
def review_schema(review: SchemaReview, session: Session=Depends(get_session)):
    logger.info('Schema review received', job_id=review.job_id, approved=review.approved, overrides_count=len(review.user_overrides))
    job = session.get(Job, review.job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Job not found')
    if not job.job_metadata:
        job.job_metadata = {}
    job.job_metadata['schema_review'] = {'approved': review.approved, 'field_mappings': [fm.model_dump() for fm in review.field_mappings], 'user_overrides': review.user_overrides, 'reviewed': True}
    if review.user_overrides and job.job_metadata.get('schema_detection'):
        schema_detection = job.job_metadata['schema_detection']
        fields = schema_detection.get('fields', [])
        for override_field, override_value in review.user_overrides.items():
            for field in fields:
                if field.get('source_field') == override_field:
                    if 'canonical_field' in override_value:
                        field['canonical_field'] = override_value['canonical_field']
                    if 'data_type' in override_value:
                        field['data_type'] = override_value['data_type']
                    if 'confidence' in override_value:
                        field['confidence'] = override_value['confidence']
                    field['user_override'] = True
                    break
        job.job_metadata['schema_detection'] = schema_detection
    from sqlalchemy.orm.attributes import flag_modified
    flag_modified(job, 'job_metadata')
    session.commit()
    logger.info('Schema review saved', job_id=review.job_id)
    return review

@router.get('/{job_id}', response_model=SchemaDetection)
def get_schema(job_id: int, session: Session=Depends(get_session)):
    logger.info('Getting schema detection', job_id=job_id)
    job = session.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Job not found')
    if not job.job_metadata or not job.job_metadata.get('schema_detection'):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Schema detection not found. Please run diagnosis first.')
    schema_detection = job.job_metadata['schema_detection']
    from app.models.schema import FieldMapping
    detected_fields = [FieldMapping(**field) for field in schema_detection.get('fields', [])]
    return SchemaDetection(job_id=job_id, detected_fields=detected_fields, sample_data=schema_detection.get('sample_data', []), confidence_score=schema_detection.get('overall_confidence', 0.0), raw_schema=schema_detection)