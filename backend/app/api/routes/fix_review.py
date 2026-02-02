from pathlib import Path
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session
from app.core.config import get_settings
from app.core.logging import get_logger
from app.database.connection import get_session
from app.models.fix_review import FixApplicationResult, FixProposal, FixReviewRequest, FixReviewResponse
from app.models.job import Job, JobResponse, JobStatus
from app.services.data_quality.fixer import DataQualityFixer
from app.services.ingestion.manager import IngestionManager
from app.services.llm.groq_client import GroqClient
settings = get_settings()
logger = get_logger(__name__)
router = APIRouter(prefix='/api/fix-review', tags=['fix-review'])

@router.get('/{job_id}', response_model=FixReviewResponse)
def get_fix_proposals(job_id: int, session: Session=Depends(get_session)):
    logger.info('Getting fix proposals', job_id=job_id)
    job = session.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Job not found')
    if not job.job_metadata or not job.job_metadata.get('diagnosis_completed'):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Job must be diagnosed first. Please run diagnosis step before reviewing fixes.')
    issues = job.job_metadata.get('quality_issues', [])
    if not issues:
        return FixReviewResponse(job_id=job_id, total_issues=0, total_fixes_proposed=0, fixes_by_category={}, fixes=[], can_skip=True)
    file_path = settings.UPLOAD_DIR / job.filename
    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='File not found')
    try:
        ingestion_manager = IngestionManager()
        ingestion_result = ingestion_manager.ingest_file(file_path)
        df = ingestion_result['data']
        try:
            llm_client = GroqClient()
        except (ValueError, Exception) as e:
            logger.warning('LLM client not available for fix proposals', error=str(e))
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail='Fix proposal generation requires GROQ_API_KEY to be set in environment variables. Please configure your API key to use fix review features.'
            )
        fixer = DataQualityFixer(llm_client=llm_client)
        proposals = fixer.generate_fix_proposals(df, issues)
        fixes_by_category = {}
        for proposal in proposals:
            category = proposal.get('fix_category', 'general')
            fixes_by_category[category] = fixes_by_category.get(category, 0) + 1
        if not job.job_metadata:
            job.job_metadata = {}
        job.job_metadata['fix_proposals'] = proposals
        from sqlalchemy.orm.attributes import flag_modified
        flag_modified(job, 'job_metadata')
        session.commit()
        return FixReviewResponse(job_id=job_id, total_issues=len(issues), total_fixes_proposed=len(proposals), fixes_by_category=fixes_by_category, fixes=[FixProposal(**p) for p in proposals], can_skip=True)
    except Exception as e:
        logger.error('Failed to generate fix proposals', job_id=job_id, error=str(e))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f'Failed to generate fix proposals: {str(e)}')

@router.post('/{job_id}/approve', response_model=FixApplicationResult)
def approve_and_apply_fixes(job_id: int, request: FixReviewRequest, session: Session=Depends(get_session)):
    import time
    start_time = time.time()
    max_timeout = 300
    logger.info('Approving fixes', job_id=job_id, approved_count=len(request.approved_fix_ids), rejected_count=len(request.rejected_fix_ids), skip_all=request.skip_all)
    job = session.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Job not found')
    if request.skip_all:
        if not job.job_metadata:
            job.job_metadata = {}
        job.job_metadata['fixes_skipped'] = True
        from sqlalchemy.orm.attributes import flag_modified
        flag_modified(job, 'job_metadata')
        session.commit()
        return FixApplicationResult(job_id=job_id, fixes_applied=0, fixes_rejected=0, manual_fixes_applied=0, rows_affected=0, before_stats={}, after_stats={})
    fix_proposals = job.job_metadata.get('fix_proposals', [])
    if not fix_proposals:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='No fix proposals found. Please call GET /api/fix-review/{job_id} first.')
    issues = job.job_metadata.get('quality_issues', [])
    file_path = settings.UPLOAD_DIR / job.filename
    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='File not found')
    try:
        ingestion_manager = IngestionManager()
        ingestion_result = ingestion_manager.ingest_file(file_path)
        df = ingestion_result['data']
        before_stats = {'total_rows': len(df), 'total_columns': len(df.columns), 'null_count': int(df.isna().sum().sum()), 'duplicate_count': int(df.duplicated().sum())}
        try:
            if time.time() - start_time > max_timeout:
                raise HTTPException(status_code=status.HTTP_408_REQUEST_TIMEOUT, detail='Request timeout. Too many fixes to apply. Please try with fewer fixes or wait and retry.')
            logger.info('Starting fix application', job_id=job_id, approved_count=len(request.approved_fix_ids), total_issues=len(issues))
            try:
                llm_client = GroqClient()
            except (ValueError, Exception) as e:
                logger.warning('LLM client not available for fix application', error=str(e))
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail='Fix application requires GROQ_API_KEY to be set in environment variables. Please configure your API key to use fix review features.'
                )
            fixer = DataQualityFixer(llm_client=llm_client)
            fixed_df, fixes_applied_list = fixer.apply_selected_fixes(df, issues, request.approved_fix_ids, fix_proposals)
            elapsed = time.time() - start_time
            logger.info('Fix application completed', job_id=job_id, fixes_applied=len(fixes_applied_list), elapsed_seconds=elapsed)
        except ValueError as e:
            if 'too many values to unpack' in str(e) or 'not enough values to unpack' in str(e):
                logger.error('Fix application returned wrong number of values', error=str(e), job_id=job_id)
                logger.warning('Falling back to applying all fixes')
                fixed_df = fixer.apply_all_fixes(df, issues)
                fixes_applied_list = fixed_df.attrs.get('fixes_applied', []) if hasattr(fixed_df, 'attrs') else []
            else:
                raise
        manual_fixes_applied = 0
        for manual_fix in request.manual_fixes:
            column = manual_fix.get('column')
            fix_type = manual_fix.get('type')
            value = manual_fix.get('value')
            if column and column in fixed_df.columns:
                if fix_type == 'fill_null':
                    fixed_df[column] = fixed_df[column].fillna(value)
                    manual_fixes_applied += 1
                elif fix_type == 'replace':
                    old_value = manual_fix.get('old_value')
                    fixed_df[column] = fixed_df[column].replace(old_value, value)
                    manual_fixes_applied += 1
        after_stats = {'total_rows': len(fixed_df), 'total_columns': len(fixed_df.columns), 'null_count': int(fixed_df.isna().sum().sum()), 'duplicate_count': int(fixed_df.duplicated().sum())}
        if not job.job_metadata:
            job.job_metadata = {}
        job.job_metadata['approved_fix_ids'] = request.approved_fix_ids
        job.job_metadata['rejected_fix_ids'] = request.rejected_fix_ids
        job.job_metadata['manual_fixes'] = request.manual_fixes
        job.job_metadata['fixes_applied'] = fixes_applied_list
        job.job_metadata['fixed_dataframe_ready'] = True
        from sqlalchemy.orm.attributes import flag_modified
        flag_modified(job, 'job_metadata')
        session.commit()
        rows_affected = before_stats['total_rows'] - after_stats['total_rows'] + (before_stats['null_count'] - after_stats['null_count'])
        return FixApplicationResult(job_id=job_id, fixes_applied=len(fixes_applied_list), fixes_rejected=len(request.rejected_fix_ids), manual_fixes_applied=manual_fixes_applied, rows_affected=max(0, rows_affected), before_stats=before_stats, after_stats=after_stats)
    except Exception as e:
        logger.error('Failed to apply fixes', job_id=job_id, error=str(e))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f'Failed to apply fixes: {str(e)}')