from typing import Any, Dict, List
import pandas as pd
from app.core.logging import get_logger
from app.models.relationship import Relationship, RelationshipType
from app.services.ingestion.manager import IngestionManager
logger = get_logger(__name__)

class RelationshipValidator:

    def __init__(self):
        self.ingestion_manager = IngestionManager()

    def validate_relationship(self, relationship: Relationship, source_job, target_job) -> Dict[str, Any]:
        logger.info('Validating relationship', relationship_id=relationship.id, source_file_id=relationship.source_file_id, target_file_id=relationship.target_file_id, relationship_type=relationship.relationship_type.value)
        validation_result = {'relationship_id': relationship.id, 'validations': [], 'overall_status': 'pass', 'confidence_adjustment': 0.0}
        try:
            from app.core.config import get_settings
            settings = get_settings()
            source_path = settings.UPLOAD_DIR / source_job.filename
            target_path = settings.UPLOAD_DIR / target_job.filename
            source_result = self.ingestion_manager.ingest_file(source_path)
            target_result = self.ingestion_manager.ingest_file(target_path)
            source_df = source_result.get('data')
            target_df = target_result.get('data')
            if source_df is None or target_df is None:
                validation_result['overall_status'] = 'fail'
                validation_result['validations'].append({'type': 'data_load', 'status': 'fail', 'message': 'Failed to load source or target data'})
                return validation_result
            if relationship.relationship_type == RelationshipType.FOREIGN_KEY:
                fk_validation = self._validate_foreign_key(relationship, source_df, target_df)
                validation_result['validations'].append(fk_validation)
            elif relationship.relationship_type == RelationshipType.EQUIVALENCE:
                equiv_validation = self._validate_equivalence(relationship, source_df, target_df)
                validation_result['validations'].append(equiv_validation)
            failed_validations = [v for v in validation_result['validations'] if v['status'] == 'fail']
            warnings = [v for v in validation_result['validations'] if v['status'] == 'warning']
            if failed_validations:
                validation_result['overall_status'] = 'fail'
                validation_result['confidence_adjustment'] = -0.2
            elif warnings:
                validation_result['overall_status'] = 'warning'
                validation_result['confidence_adjustment'] = -0.1
            else:
                validation_result['overall_status'] = 'pass'
                validation_result['confidence_adjustment'] = 0.1
        except Exception as e:
            logger.error('Relationship validation failed', relationship_id=relationship.id, error=str(e))
            validation_result['overall_status'] = 'fail'
            validation_result['validations'].append({'type': 'error', 'status': 'fail', 'message': f'Validation error: {str(e)}'})
        return validation_result

    def _validate_foreign_key(self, relationship: Relationship, source_df: pd.DataFrame, target_df: pd.DataFrame) -> Dict[str, Any]:
        source_field = relationship.source_field
        target_field = relationship.target_field
        if source_field not in source_df.columns or target_field not in target_df.columns:
            return {'type': 'referential_integrity', 'status': 'fail', 'message': f'Fields not found: {source_field} or {target_field}', 'details': {}}
        source_values = set(source_df[source_field].dropna().astype(str).str.strip().unique())
        target_values = set(target_df[target_field].dropna().astype(str).str.strip().unique())
        missing_values = source_values - target_values
        missing_count = len(missing_values)
        total_source = len(source_values)
        if total_source == 0:
            return {'type': 'referential_integrity', 'status': 'warning', 'message': 'Source field has no values', 'details': {'missing_count': 0, 'total_source': 0}}
        integrity_ratio = 1.0 - missing_count / total_source
        if integrity_ratio == 1.0:
            status = 'pass'
            message = 'All source values exist in target (100% integrity)'
        elif integrity_ratio >= 0.95:
            status = 'warning'
            message = f'High integrity ({integrity_ratio * 100:.1f}%), {missing_count} missing values'
        else:
            status = 'fail'
            message = f'Low integrity ({integrity_ratio * 100:.1f}%), {missing_count} missing values'
        return {'type': 'referential_integrity', 'status': status, 'message': message, 'details': {'missing_count': missing_count, 'total_source': total_source, 'integrity_ratio': integrity_ratio, 'missing_samples': list(missing_values)[:10]}}

    def _validate_equivalence(self, relationship: Relationship, source_df: pd.DataFrame, target_df: pd.DataFrame) -> Dict[str, Any]:
        source_field = relationship.source_field
        target_field = relationship.target_field
        if source_field not in source_df.columns or target_field not in target_df.columns:
            return {'type': 'data_consistency', 'status': 'fail', 'message': f'Fields not found: {source_field} or {target_field}', 'details': {}}
        source_values = set(source_df[source_field].dropna().astype(str).str.strip().unique())
        target_values = set(target_df[target_field].dropna().astype(str).str.strip().unique())
        if len(source_values) == 0 or len(target_values) == 0:
            return {'type': 'data_consistency', 'status': 'warning', 'message': 'One or both fields have no values', 'details': {'source_count': len(source_values), 'target_count': len(target_values)}}
        overlap = len(source_values & target_values)
        union = len(source_values | target_values)
        overlap_ratio = overlap / union if union > 0 else 0.0
        source_total = len(source_df[source_field].dropna())
        target_total = len(target_df[target_field].dropna())
        if overlap_ratio >= 0.8:
            status = 'pass'
            message = f'High overlap ({overlap_ratio * 100:.1f}%) - strong equivalence'
        elif overlap_ratio >= 0.5:
            status = 'warning'
            message = f'Moderate overlap ({overlap_ratio * 100:.1f}%) - partial equivalence'
        else:
            status = 'fail'
            message = f'Low overlap ({overlap_ratio * 100:.1f}%) - weak equivalence'
        return {'type': 'data_consistency', 'status': status, 'message': message, 'details': {'overlap_count': overlap, 'overlap_ratio': overlap_ratio, 'source_unique_count': len(source_values), 'target_unique_count': len(target_values), 'source_total': source_total, 'target_total': target_total}}

    def validate_all_relationships(self, relationships: List[Relationship], jobs: Dict[int, Any]) -> List[Dict[str, Any]]:
        results = []
        for relationship in relationships:
            source_job = jobs.get(relationship.source_file_id)
            target_job = jobs.get(relationship.target_file_id)
            if not source_job or not target_job:
                logger.warning('Job not found for relationship validation', relationship_id=relationship.id, source_file_id=relationship.source_file_id, target_file_id=relationship.target_file_id)
                continue
            result = self.validate_relationship(relationship, source_job, target_job)
            results.append(result)
        return results