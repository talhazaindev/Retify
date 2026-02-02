from typing import Any, Dict, List, Optional
from sqlmodel import Session, select
from app.core.logging import get_logger
from app.database.connection import get_session
from app.models.job import Job
from app.services.warehouse.duckdb_store import DuckDBWarehouse
logger = get_logger(__name__)

class ContextRetriever:

    def __init__(self):
        self.warehouse = DuckDBWarehouse()

    def get_context(self, job_id: int, session: Session) -> Dict[str, Any]:
        context = {'job_id': job_id, 'schema': {}, 'issues': [], 'stats': {}, 'warehouse_schema': {}, 'sample_data': {}, 'processing_history': {}}
        try:
            job = session.get(Job, job_id)
            if not job:
                logger.warning('Job not found for context retrieval', job_id=job_id)
                return context
            metadata = job.job_metadata or {}
            schema_detection = metadata.get('schema_detection', {})
            if schema_detection:
                context['schema'] = {'fields': schema_detection.get('fields', []), 'overall_confidence': schema_detection.get('overall_confidence', 0.0), 'field_count': len(schema_detection.get('fields', []))}
            quality_issues = metadata.get('quality_issues', [])
            if quality_issues:
                context['issues'] = quality_issues
                context['total_issues'] = len(quality_issues)
                issues_by_type = {}
                for issue in quality_issues:
                    issue_type = issue.get('type', 'unknown')
                    if issue_type not in issues_by_type:
                        issues_by_type[issue_type] = []
                    issues_by_type[issue_type].append(issue)
                context['issues_by_type'] = issues_by_type
            processing_stats = metadata.get('processing_stats', {})
            if processing_stats:
                context['stats'] = processing_stats
            data_profile = metadata.get('data_profile', {})
            if data_profile:
                context['data_profile'] = {'shape': data_profile.get('shape', {}), 'completeness_score': data_profile.get('completeness_score', 0.0), 'columns': data_profile.get('columns', [])}
            try:
                warehouse_schema = self.warehouse.get_schema_info()
                if warehouse_schema:
                    context['warehouse_schema'] = warehouse_schema
                    context['warehouse_tables'] = list(warehouse_schema.keys())
            except Exception as e:
                logger.warning('Failed to get warehouse schema', error=str(e), job_id=job_id)
            table_name = metadata.get('table_name')
            if table_name:
                try:
                    sample_query = f'SELECT * FROM {table_name} LIMIT 5'
                    sample_data = self.warehouse.query(sample_query)
                    if sample_data:
                        context['sample_data'] = {'table': table_name, 'rows': sample_data, 'row_count': len(sample_data)}
                except Exception as e:
                    logger.warning('Failed to get sample data', error=str(e), table_name=table_name, job_id=job_id)
            context['processing_history'] = {'status': job.status.value if hasattr(job.status, 'value') else str(job.status), 'current_stage': job.current_stage.value if job.current_stage and hasattr(job.current_stage, 'value') else str(job.current_stage) if job.current_stage else None, 'progress': job.progress, 'filename': job.filename, 'file_type': job.file_type, 'file_size': job.file_size}
            logger.info('Context retrieved successfully', job_id=job_id, has_schema=bool(context['schema']), has_issues=bool(context['issues']), has_stats=bool(context['stats']), has_warehouse=bool(context['warehouse_schema']))
        except Exception as e:
            logger.error('Error retrieving context', error=str(e), job_id=job_id, exc_info=True)
        return context

    def format_context_for_prompt(self, context: Dict[str, Any]) -> str:
        parts = []
        parts.append(f"Job ID: {context.get('job_id')}")
        if context.get('processing_history'):
            history = context['processing_history']
            parts.append(f"File: {history.get('filename')} ({history.get('file_type')})")
            parts.append(f"Status: {history.get('status')}")
            if history.get('current_stage'):
                parts.append(f"Current Stage: {history.get('current_stage')}")
        if context.get('schema', {}).get('fields'):
            schema = context['schema']
            parts.append(f'\n## Schema Information')
            parts.append(f"Total Fields: {schema.get('field_count', 0)}")
            parts.append('Fields:')
            for field in schema.get('fields', [])[:20]:
                source = field.get('source_field', 'unknown')
                canonical = field.get('canonical_field', source)
                data_type = field.get('data_type', 'unknown')
                parts.append(f'  - {source} → {canonical} ({data_type})')
        if context.get('issues'):
            issues = context['issues']
            parts.append(f'\n## Data Quality Issues')
            parts.append(f'Total Issues Found: {len(issues)}')
            if context.get('issues_by_type'):
                for issue_type, issue_list in list(context.get('issues_by_type', {}).items())[:10]:
                    parts.append(f'  - {issue_type}: {len(issue_list)} issues')
        if context.get('stats'):
            stats = context['stats']
            parts.append(f'\n## Processing Statistics')
            if stats.get('before'):
                before = stats['before']
                parts.append(f"Before Processing: {before.get('total_rows', 0)} rows, {before.get('errors', 0)} errors")
            if stats.get('after'):
                after = stats['after']
                parts.append(f"After Processing: {after.get('total_rows', 0)} rows, {after.get('errors', 0)} errors")
            if stats.get('improvements'):
                improvements = stats['improvements']
                parts.append(f"Improvements: {improvements.get('errors_fixed', 0)} errors fixed")
        if context.get('warehouse_schema'):
            parts.append(f'\n## Warehouse Tables')
            for table_name, table_info in list(context.get('warehouse_schema', {}).items())[:10]:
                columns = table_info.get('columns', [])
                column_names = [col.get('column_name', col.get('name', 'unknown')) for col in columns[:10]]
                parts.append(f"  - {table_name}: {', '.join(column_names)}")
        if context.get('sample_data', {}).get('rows'):
            sample = context['sample_data']
            parts.append(f"\n## Sample Data (from {sample.get('table')})")
            parts.append(f"Showing {sample.get('row_count', 0)} sample rows")
            if sample.get('rows'):
                first_row = sample['rows'][0]
                parts.append(f'Example row: {str(first_row)[:200]}')
        return '\n'.join(parts)