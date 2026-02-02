"""API routes for semantic domain discovery and master schema."""

from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlmodel import Session, select
from app.core.logging import get_logger
from app.database.connection import get_session
from app.models.job import Job
from app.models.semantic import Domain, DomainView, MasterSchema
from app.services.ingestion.manager import IngestionManager
from app.services.semantic.domain_detector import SemanticDomainDetector
from app.services.semantic.domain_union import DomainUnionEngine
from app.services.semantic.master_schema import MasterSchemaBuilder
from app.services.semantic.value_analyzer import ValueSemanticAnalyzer
from app.services.semantic.unit_normalizer import UnitNormalizer

logger = get_logger(__name__)
router = APIRouter(prefix="/api/semantic", tags=["semantic"])


@router.post("/domains/discover", response_model=Dict[str, Domain])
def discover_domains(
    job_ids: str = Query(..., description="Comma-separated job IDs (e.g., '1,2,3')"),
    session: Session = Depends(get_session)
):
    """Trigger domain discovery for jobs"""
    try:
        # Parse job IDs
        job_id_list = [int(jid.strip()) for jid in job_ids.split(",") if jid.strip()]
        if not job_id_list:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No valid job IDs provided"
            )

        # Get jobs
        jobs = []
        for job_id in job_id_list:
            job = session.get(Job, job_id)
            if not job:
                logger.warning("Job not found", job_id=job_id)
                continue
            if not job.job_metadata or not job.job_metadata.get("diagnosis_completed"):
                logger.warning("Job not diagnosed, skipping", job_id=job_id)
                continue
            jobs.append(job)

        if not jobs:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No valid diagnosed jobs found. Please run diagnosis first."
            )

        # Initialize services
        ingestion_manager = IngestionManager()
        try:
            from app.services.llm.groq_client import GroqClient
            llm_client = GroqClient()
        except:
            llm_client = None

        value_analyzer = ValueSemanticAnalyzer(llm_client=llm_client)
        domain_detector = SemanticDomainDetector(value_analyzer=value_analyzer, llm_client=llm_client)

        # Discover domains
        domains = domain_detector.discover_domains(jobs, ingestion_manager)

        # Store in job metadata
        for job in jobs:
            if not job.job_metadata:
                job.job_metadata = {}
            job.job_metadata["semantic_domains"] = {
                domain_name: {
                    "name": domain.name,
                    "semantic_meaning": domain.semantic_meaning,
                    "master_field": domain.master_field,
                    "column_count": len(domain.columns),
                    "columns": [(job_id, field_name) for job_id, field_name in domain.columns]
                }
                for domain_name, domain in domains.items()
            }
            from sqlalchemy.orm.attributes import flag_modified
            flag_modified(job, "job_metadata")
            session.add(job)

        session.commit()

        # Convert to response format (convert sets to lists for JSON serialization)
        domains_dict = {}
        for domain_name, domain in domains.items():
            domain_dict = domain.model_dump()
            domain_dict["units"] = list(domain_dict.get("units", []))
            domain_dict["value_patterns"] = list(domain_dict.get("value_patterns", []))
            domains_dict[domain_name] = domain_dict

        logger.info("Domain discovery completed", job_ids=job_id_list, domain_count=len(domains))
        return domains_dict

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Domain discovery failed", error=str(e), exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Domain discovery failed: {str(e)}"
        )


@router.get("/domains", response_model=Dict[str, Domain])
def get_semantic_domains(
    job_ids: str = Query(..., description="Comma-separated job IDs (e.g., '1,2,3')"),
    session: Session = Depends(get_session)
):
    """Get discovered semantic domains for jobs"""
    try:
        job_id_list = [int(jid.strip()) for jid in job_ids.split(",") if jid.strip()]
        if not job_id_list:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No valid job IDs provided"
            )

        # Get jobs and check for existing domain discovery
        jobs = []
        for job_id in job_id_list:
            job = session.get(Job, job_id)
            if not job:
                continue
            jobs.append(job)

        if not jobs:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No jobs found"
            )

        # Check if domains already discovered
        all_domains = {}
        for job in jobs:
            if job.job_metadata and job.job_metadata.get("semantic_domains"):
                all_domains.update(job.job_metadata["semantic_domains"])

        if not all_domains:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No semantic domains found. Please run domain discovery first using POST /api/semantic/domains/discover"
            )

        return all_domains

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get semantic domains", error=str(e), exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get semantic domains: {str(e)}"
        )


@router.get("/domains/{domain_name}", response_model=Domain)
def get_domain_details(
    domain_name: str,
    job_ids: str = Query(..., description="Comma-separated job IDs (e.g., '1,2,3')"),
    session: Session = Depends(get_session)
):
    """Get details of a specific domain"""
    try:
        job_id_list = [int(jid.strip()) for jid in job_ids.split(",") if jid.strip()]

        # Get domains
        domains_response = get_semantic_domains(job_ids=job_ids, session=session)
        if domain_name not in domains_response:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Domain '{domain_name}' not found"
            )

        return domains_response[domain_name]

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get domain details", domain_name=domain_name, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get domain details: {str(e)}"
        )


@router.get("/domains/{domain_name}/unified", response_model=DomainView)
def get_unified_domain_view(
    domain_name: str,
    job_ids: str = Query(..., description="Comma-separated job IDs (e.g., '1,2,3')"),
    session: Session = Depends(get_session)
):
    """Get unified view of a domain across all files"""
    try:
        job_id_list = [int(jid.strip()) for jid in job_ids.split(",") if jid.strip()]

        # Get jobs
        jobs = []
        for job_id in job_id_list:
            job = session.get(Job, job_id)
            if not job:
                continue
            jobs.append(job)

        if not jobs:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No jobs found"
            )

        # Build master schema
        ingestion_manager = IngestionManager()
        try:
            from app.services.llm.groq_client import GroqClient
            llm_client = GroqClient()
        except:
            llm_client = None

        value_analyzer = ValueSemanticAnalyzer(llm_client=llm_client)
        domain_detector = SemanticDomainDetector(value_analyzer=value_analyzer, llm_client=llm_client)
        schema_builder = MasterSchemaBuilder(domain_detector=domain_detector)
        master_schema = schema_builder.build_master_schema(jobs, ingestion_manager)

        if domain_name not in master_schema.domains:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Domain '{domain_name}' not found in master schema"
            )

        # Create unified view
        unit_normalizer = UnitNormalizer()
        union_engine = DomainUnionEngine(master_schema=master_schema, unit_normalizer=unit_normalizer)
        unified_df = union_engine.create_unified_domain_view(domain_name, jobs, ingestion_manager)

        # Convert to response format
        domain_info = master_schema.domains[domain_name]
        columns_info = []
        for (job_id, field_name), mapping in master_schema.column_mappings.items():
            if mapping["domain"] == domain_name:
                job = next((j for j in jobs if j.id == job_id), None)
                columns_info.append({
                    "job_id": job_id,
                    "filename": job.filename if job else f"job_{job_id}",
                    "field_name": field_name,
                    "master_field": mapping["master_field"]
                })

        unified_data = unified_df.to_dict("records") if not unified_df.empty else []

        return DomainView(
            domain_name=domain_name,
            master_field=domain_info["master_field"],
            columns=columns_info,
            unified_data=unified_data,
            normalization_applied=True,
            total_rows=len(unified_df)
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to create unified domain view", domain_name=domain_name, error=str(e), exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create unified domain view: {str(e)}"
        )


@router.get("/master-schema", response_model=MasterSchema)
def get_master_schema(
    job_ids: str = Query(..., description="Comma-separated job IDs (e.g., '1,2,3')"),
    session: Session = Depends(get_session)
):
    """Get master schema with all domains"""
    try:
        job_id_list = [int(jid.strip()) for jid in job_ids.split(",") if jid.strip()]

        # Get jobs
        jobs = []
        for job_id in job_id_list:
            job = session.get(Job, job_id)
            if not job:
                continue
            if not job.job_metadata or not job.job_metadata.get("diagnosis_completed"):
                continue
            jobs.append(job)

        if not jobs:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No valid diagnosed jobs found. Please run diagnosis first."
            )

        # Build master schema
        ingestion_manager = IngestionManager()
        try:
            from app.services.llm.groq_client import GroqClient
            llm_client = GroqClient()
        except:
            llm_client = None

        value_analyzer = ValueSemanticAnalyzer(llm_client=llm_client)
        domain_detector = SemanticDomainDetector(value_analyzer=value_analyzer, llm_client=llm_client)
        schema_builder = MasterSchemaBuilder(domain_detector=domain_detector)
        master_schema = schema_builder.build_master_schema(jobs, ingestion_manager)

        return master_schema

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to build master schema", error=str(e), exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to build master schema: {str(e)}"
        )

