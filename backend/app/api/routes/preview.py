
from pathlib import Path
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlmodel import Session, select

from app.core.config import get_settings
from app.core.logging import get_logger
from app.database.connection import get_session
from app.models.job import Job, JobStatus
from app.models.preview import (
    FieldPreview, 
    FilePreview, 
    ProcessingPreviewResponse,
    TransformationsPreviewResponse,
    FileTransformations,
    FieldTransformation
)
from app.models.relationship import Relationship, RelationshipCandidate, ValidationStatus
from app.services.ingestion.manager import IngestionManager
from app.services.preview.transformation_preview_service import TransformationPreviewService

settings = get_settings()
logger = get_logger(__name__)

router = APIRouter(prefix="/api/preview", tags=["preview"])


def generate_preview_for_job(job: Job, all_relationships: List[Relationship], session: Session) -> FilePreview:
    job_id = job.id
    
    file_path = settings.UPLOAD_DIR / job.filename
    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"File not found: {job.filename}")
    
    ingestion_manager = IngestionManager()
    ingestion_result = ingestion_manager.ingest_file(file_path)
    df = ingestion_result["data"]
        
    schema = job.job_metadata.get("schema_detection", {})
    if not schema:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Schema detection not found for {job.filename}. Please run diagnosis first.",
        )
    
    relationships = [rel for rel in all_relationships if rel.source_file_id == job_id or rel.target_file_id == job_id]
    
    candidates = []
    if job.job_metadata and job.job_metadata.get("relationships"):
        candidates_data = job.job_metadata.get("relationships", {}).get("candidates", [])
        for cand_data in candidates_data:
            if isinstance(cand_data, dict):
                candidates.append(cand_data)
            else:
                try:
                    candidates.append(cand_data.model_dump() if hasattr(cand_data, 'model_dump') else cand_data.dict())
                except Exception as e:
                    logger.warning("Failed to parse candidate relationship", error=str(e), candidate=cand_data)
    
    relationships_by_field = {}
    
    for rel in relationships:
        if rel.source_file_id == job_id:
            field_key = rel.source_field
            if field_key not in relationships_by_field:
                relationships_by_field[field_key] = []
            target_job = session.get(Job, rel.target_file_id)
            target_filename = target_job.filename if target_job else f"job_{rel.target_file_id}"
            
            relationships_by_field[field_key].append({
                "type": "approved",
                "relationship_id": rel.id,
                "target_file_id": rel.target_file_id,
                "target_filename": target_filename,
                "target_field": rel.target_field,
                "relationship_type": rel.relationship_type.value,
                "confidence": rel.confidence,
                "match_strategy": rel.match_strategy.value,
            })
        
    for cand in candidates:
        source_file_id = cand.get('source_file_id') if isinstance(cand, dict) else getattr(cand, 'source_file_id', None)
        if source_file_id == job_id:
            source_field = cand.get('source_field') if isinstance(cand, dict) else getattr(cand, 'source_field', None)
            if not source_field:
                continue
                
            field_key = source_field
            if field_key not in relationships_by_field:
                relationships_by_field[field_key] = []
            
            if isinstance(cand, dict):
                target_filename = cand.get('target_filename')
                target_file_id = cand.get('target_file_id')
                target_field = cand.get('target_field')
                relationship_type = cand.get('relationship_type', 'equivalence')
                confidence = cand.get('confidence', 0.5)
                match_strategy = cand.get('match_strategy', 'hybrid')
            else:
                target_filename = getattr(cand, 'target_filename', None)
                target_file_id = getattr(cand, 'target_file_id', None)
                target_field = getattr(cand, 'target_field', None)
                relationship_type = getattr(cand, 'relationship_type', 'equivalence')
                if hasattr(relationship_type, 'value'):
                    relationship_type = relationship_type.value
                confidence = getattr(cand, 'confidence', 0.5)
                match_strategy = getattr(cand, 'match_strategy', 'hybrid')
                if hasattr(match_strategy, 'value'):
                    match_strategy = match_strategy.value
            
            if not target_filename and target_file_id:
                target_job = session.get(Job, target_file_id)
                target_filename = target_job.filename if target_job else f"job_{target_file_id}"
            
            if target_field:
                relationships_by_field[field_key].append({
                    "type": "candidate",
                    "target_file_id": target_file_id,
                    "target_filename": target_filename,
                    "target_field": target_field,
                    "relationship_type": relationship_type,
                    "confidence": confidence,
                    "match_strategy": match_strategy,
                })
    
    field_previews = []
    fields = schema.get("fields", [])
    
    schema_fields_map = {f.get("source_field"): f for f in fields if f.get("source_field")}
    
    all_field_names = set(df.columns.tolist())
    schema_field_names = set(schema_fields_map.keys())
    
    missing_fields = all_field_names - schema_field_names
    for missing_field in missing_fields:
        actual_dtype = str(df[missing_field].dtype)
        if "int" in actual_dtype.lower():
            data_type = "integer"
        elif "float" in actual_dtype.lower():
            data_type = "float"
        elif "bool" in actual_dtype.lower():
            data_type = "boolean"
        elif "datetime" in actual_dtype.lower() or "date" in actual_dtype.lower():
            data_type = "datetime"
        else:
            data_type = "string"
        
        schema_fields_map[missing_field] = {
            "source_field": missing_field,
            "data_type": data_type,
            "description": f"Field '{missing_field}' detected from data",
            "confidence": 0.7
        }
    
    def convert_to_native(obj):
        import pandas as pd
        import numpy as np
        if pd.isna(obj):
            return None
        if isinstance(obj, (np.integer, np.int64, np.int32)):
            return int(obj)
        if isinstance(obj, (np.floating, np.float64, np.float32)):
            return float(obj)
        if isinstance(obj, np.bool_):
            return bool(obj)
        if isinstance(obj, (np.str_, np.unicode_)):
            return str(obj)
        return obj
    
    for source_field_name in sorted(all_field_names):
        field_data = schema_fields_map.get(source_field_name, {})
        if not field_data.get("source_field"):
            field_data["source_field"] = source_field_name
        source_field = field_data.get("source_field")
        
        sample_values = []
        if source_field in df.columns:
            sample_values_raw = df[source_field].dropna().head(5).tolist()
            sample_values = [convert_to_native(v) for v in sample_values_raw]
        
        field_relationships = relationships_by_field.get(source_field, [])
        
        data_type = field_data.get("data_type", "string")
        if source_field in df.columns:
            actual_dtype = str(df[source_field].dtype)
            if "int" in actual_dtype.lower():
                data_type = "integer"
            elif "float" in actual_dtype.lower():
                data_type = "float"
            elif "bool" in actual_dtype.lower():
                data_type = "boolean"
            elif "datetime" in actual_dtype.lower() or "date" in actual_dtype.lower():
                data_type = "datetime"
            else:
                data_type = "string"
        
        canonical_field = field_data.get("canonical_field")
        transformation = None
        if canonical_field and canonical_field != source_field:
            transformation = f"Mapped to {canonical_field}"
        
        confidence = field_data.get("confidence", 0.8)
        
        field_previews.append(FieldPreview(
            source_field=source_field,
            canonical_field=canonical_field if canonical_field != source_field else None,
            data_type_before=data_type,
            data_type_after=data_type,
            sample_values_before=sample_values[:5],
            sample_values_after=sample_values[:5],
            transformation_applied=transformation,
            confidence=confidence,
            relationships=field_relationships,
        ))
        
    sample_data = df.head(10).to_dict("records")
    sample_data = [{k: convert_to_native(v) for k, v in row.items()} for row in sample_data]
    
    json_schema = {
        "filename": job.filename,
        "file_type": job.file_type or "csv",
        "type": "object",
        "properties": {},
        "required": [],
    }
    
    for source_field_name in sorted(all_field_names):
        field_data = schema_fields_map.get(source_field_name, {})
        if not field_data.get("source_field"):
            field_data["source_field"] = source_field_name
        source_field = field_data.get("source_field")
        
        data_type = field_data.get("data_type", "string")
        json_type = "string"
        if data_type == "integer":
            json_type = "integer"
        elif data_type == "float":
            json_type = "number"
        elif data_type == "boolean":
            json_type = "boolean"
        elif data_type == "datetime":
            json_type = "string"
        else:
            json_type = "string"
        
        field_schema = {"type": json_type}
        if data_type == "datetime":
            field_schema["format"] = "date-time"
        
        description = field_data.get("description")
        if not description:
            description = f"Field '{source_field}' of type {data_type}"
        field_schema["description"] = description
        
        canonical_field = field_data.get("canonical_field")
        if canonical_field and str(canonical_field).strip() != str(source_field).strip():
            field_schema["canonical_field"] = canonical_field
            field_schema["transformation"] = f"Mapped from '{source_field}' to '{canonical_field}'"
        
        field_relationships = relationships_by_field.get(source_field, [])
        if field_relationships:
            field_schema["relationships"] = field_relationships
        
        field_schema["data_type"] = data_type
        json_schema["properties"][source_field] = field_schema
    
    standardization_changes = len([f for f in field_previews if f.canonical_field and f.canonical_field != f.source_field])
    
    return FilePreview(
        filename=job.filename,
        file_type=job.file_type,
        row_count_before=len(df),
        row_count_after=len(df),
        column_count_before=len(df.columns),
        column_count_after=len(df.columns),
        fields=field_previews,
        sample_data_before=sample_data,
        sample_data_after=sample_data,
        transformations_summary={
            "standardization_changes": standardization_changes,
            "json_schema": json_schema,
            "total_relationships": len(relationships) + len(candidates),
        },
    )
        

@router.get("/{job_id}", response_model=ProcessingPreviewResponse)
def get_schema_preview(
    job_id: int,
    job_ids: str = Query(None, description="Comma-separated job IDs for multiple files"),
    session: Session = Depends(get_session),
):
    logger.info("Generating schema preview", job_id=job_id, job_ids=job_ids)
    
    job_id_list = []
    if job_ids:
        try:
            job_id_list = [int(jid.strip()) for jid in job_ids.split(",") if jid.strip()]
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid job_ids format. Expected comma-separated integers (e.g., '1,2,3')",
            )
    
    if not job_id_list:
        job_id_list = [job_id]
    elif job_id not in job_id_list:
        job_id_list.append(job_id)
    
    logger.info("Processing schema preview request", job_ids=job_id_list, primary_job_id=job_id)
    
    jobs = []
    for jid in job_id_list:
        try:
            job = session.get(Job, jid)
            if not job:
                logger.warning("Job not found", job_id=jid)
                continue
            if not job.job_metadata or not job.job_metadata.get("diagnosis_completed"):
                logger.warning("Job not diagnosed, skipping", job_id=jid, filename=job.filename)
                continue
            jobs.append(job)
        except Exception as e:
            logger.error("Failed to load job", job_id=jid, error=str(e))
            continue
    
    if not jobs:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No valid diagnosed jobs found. Please run diagnosis first.",
        )
    
    try:
        all_relationships = session.exec(
            select(Relationship).where(Relationship.job_id.in_([j.id for j in jobs]))
        ).all()
        logger.info("Relationships loaded", relationships_count=len(all_relationships))
    except Exception as e:
        logger.warning("Failed to load relationships, continuing without them", error=str(e))
        all_relationships = []
    
    all_file_previews = []
    total_rows_before = 0
    total_rows_after = 0
    total_columns_before = 0
    total_columns_after = 0
    total_standardization_changes = 0
    
    for job in jobs:
        try:
            file_preview = generate_preview_for_job(job, all_relationships, session)
            all_file_previews.append(file_preview)
            total_rows_before += file_preview.row_count_before
            total_rows_after += file_preview.row_count_after
            total_columns_before += file_preview.column_count_before
            total_columns_after += file_preview.column_count_after
            total_standardization_changes += file_preview.transformations_summary.get("standardization_changes", 0)
        except Exception as e:
            logger.error("Failed to generate preview for job", job_id=job.id, filename=job.filename, error=str(e), exc_info=True)
            continue
    
    if not all_file_previews:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate previews for any files.",
        )

    logger.info("Schema preview generated successfully", 
               job_id=job_id,
               files_count=len(all_file_previews),
               total_transformations=total_standardization_changes)

    return ProcessingPreviewResponse(
        job_id=job_id,
        files=all_file_previews,
        total_rows_before=total_rows_before,
        total_rows_after=total_rows_after,
        total_columns_before=total_columns_before,
        total_columns_after=total_columns_after,
        fixes_to_apply=0,
        standardization_changes=total_standardization_changes,
    )

@router.get("/transformations/{job_id}", response_model=TransformationsPreviewResponse)
def get_transformations_preview(
    job_id: int,
    job_ids: str = Query(None, description="Comma-separated job IDs for multiple files"),
    session: Session = Depends(get_session),
):
    logger.info("Generating transformations preview", job_id=job_id, job_ids=job_ids)
    
    job_id_list = []
    if job_ids:
        try:
            job_id_list = [int(jid.strip()) for jid in job_ids.split(",") if jid.strip()]
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid job_ids format. Expected comma-separated integers (e.g., '1,2,3')",
            )
    
    if not job_id_list:
        job_id_list = [job_id]
    elif job_id not in job_id_list:
        job_id_list.append(job_id)
    
    logger.info("Processing transformations preview request", job_ids=job_id_list, primary_job_id=job_id)
    
    jobs = []
    for jid in job_id_list:
        try:
            job = session.get(Job, jid)
            if not job:
                logger.warning("Job not found", job_id=jid)
                continue
            if not job.job_metadata or not job.job_metadata.get("diagnosis_completed"):
                logger.warning("Job not diagnosed, skipping", job_id=jid, filename=job.filename)
                continue
            jobs.append(job)
        except Exception as e:
            logger.error("Failed to load job", job_id=jid, error=str(e))
            continue
    
    if not jobs:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No valid diagnosed jobs found. Please run diagnosis first.",
        )
    
    try:
        all_relationships = session.exec(
            select(Relationship).where(
                Relationship.job_id.in_([j.id for j in jobs]),
                Relationship.validation_status == ValidationStatus.APPROVED
            )
        ).all()
        logger.info("Approved relationships loaded", relationships_count=len(all_relationships))
    except Exception as e:
        logger.warning("Failed to load relationships, continuing without them", error=str(e))
        all_relationships = []
    
    try:
        preview_service = TransformationPreviewService()
        preview_result = preview_service.generate_transformations_preview(jobs, all_relationships)
        
        file_transformations = []
        for file_data in preview_result.get('files', []):
            transformations = [
                FieldTransformation(**t) for t in file_data.get('transformations', [])
            ]
            
            file_transformation = FileTransformations(
                filename=file_data.get('filename', ''),
                file_type=file_data.get('file_type', 'csv'),
                transformations=transformations,
                json_schema=file_data.get('json_schema', {}),
                total_transformations=file_data.get('total_transformations', 0),
                mapped_fields=file_data.get('mapped_fields', 0),
                unmapped_fields=file_data.get('unmapped_fields', 0)
            )
            file_transformations.append(file_transformation)
        
        response = TransformationsPreviewResponse(
            job_id=job_id,
            files=file_transformations,
            total_files=preview_result.get('total_files', 0),
            total_transformations=preview_result.get('total_transformations', 0),
            total_mapped_fields=preview_result.get('total_mapped_fields', 0),
            total_unmapped_fields=preview_result.get('total_unmapped_fields', 0)
        )
        
        logger.info("Transformations preview generated successfully", 
                   job_id=job_id,
                   files_count=len(file_transformations),
                   total_transformations=response.total_transformations)
        
        return response
        
    except ValueError as e:
        logger.error("Validation error in transformations preview", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except Exception as e:
        logger.error("Failed to generate transformations preview", 
                    job_id=job_id, 
                    error=str(e), 
                    exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate transformations preview: {str(e)}",
        )
