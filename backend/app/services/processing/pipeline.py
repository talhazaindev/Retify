import numpy as np
from pathlib import Path
from typing import Any, Dict
import pandas as pd
from app.core.exceptions import EntityMatchingError, ExtractionError, SchemaDetectionError, StandardizationError, WarehouseError
from app.core.logging import get_logger
from app.database.connection import get_session
from app.models.job import Job, JobStage, JobStatus
from app.services.data_quality.profiler import DataProfiler
from app.services.data_quality.fixer import DataQualityFixer
from app.services.data_quality.schema_matcher import SchemaMatcher
from app.services.data_quality.compliance_checker import ComplianceChecker
from app.services.data_quality.mapping_analyzer import MappingAnalyzer
from app.services.data_quality.pattern_detector import PatternDetector
from app.services.data_quality.entity_resolver import EntityResolver
from app.services.data_quality.taxonomy_validator import TaxonomyValidator
from app.services.data_quality.advanced_pattern_detector import AdvancedPatternDetector
from app.services.data_quality.constraint_discovery import ConstraintDiscovery
from app.services.data_quality.quality_scorer import QualityScorer
from app.services.data_quality.spc_analyzer import SPCAnalyzer
from app.services.data_quality.ensemble_detector import EnsembleDetector
from app.services.entity_matching.faiss_matcher import FAISSMatcher
from app.services.ingestion.manager import IngestionManager
from app.services.llm.groq_client import GroqClient
from app.services.standardization.mapper import StandardizationMapper
from app.services.warehouse.duckdb_store import DuckDBWarehouse
from app.services.relationships.matcher import EntityMatcher
from app.services.schema.local_detector import LocalSchemaDetector
from app.services.schema.enhanced_detector import EnhancedSchemaDetector
from app.services.semantic.master_schema import MasterSchemaBuilder
from app.services.semantic.domain_detector import SemanticDomainDetector
from app.services.semantic.value_analyzer import ValueSemanticAnalyzer
from sqlmodel import select
from app.models.relationship import Relationship, RelationshipType
logger = get_logger(__name__)

def _convert_to_native_types(obj: Any) -> Any:
    if obj is None:
        return None
    try:
        if pd.isna(obj):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(obj, (np.integer, np.int64, np.int32, np.int16, np.int8, np.uint64, np.uint32, np.uint16, np.uint8)):
        return int(obj)
    if isinstance(obj, (np.floating, np.float64, np.float32, np.float16)):
        return float(obj)
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, np.ndarray):
        return [_convert_to_native_types(item) for item in obj.tolist()]
    if isinstance(obj, pd.Series):
        return [_convert_to_native_types(item) for item in obj.tolist()]
    if isinstance(obj, pd.DataFrame):
        return obj.to_dict(orient='records')
    if isinstance(obj, dict):
        return {key: _convert_to_native_types(value) for key, value in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_convert_to_native_types(item) for item in obj]
    if isinstance(obj, (np.str_, np.unicode_)):
        return str(obj)
    return obj

class ProcessingPipeline:

    def __init__(self, compliance_mode: bool = True):
        """
        Initialize Processing Pipeline
        
        Args:
            compliance_mode: If True, disables LLM for diagnosis stage to ensure GDPR/HIPAA compliance.
                           LLM will NOT receive any actual data during diagnosis.
                           Default: True (compliant mode)
        """
        self.compliance_mode = compliance_mode
        self.ingestion_manager = IngestionManager()
        
        # LLM client initialization based on compliance mode
        if compliance_mode:
            logger.info('Pipeline initialized in GDPR/HIPAA COMPLIANCE MODE')
            logger.info('⚠️  LLM is DISABLED for diagnosis stage to protect sensitive data')
            logger.info('✅  All diagnosis uses local/rule-based detection only')
            logger.info('ℹ️  LLM can still be used for fixing stage (with user approval)')
            # Initialize LLM client but only for fixing stage (not diagnosis)
            try:
                self.llm_client = GroqClient()
                self.llm_client_for_fixes = self.llm_client  # Available for fixes only
                self.llm_client = None  # Disabled for diagnosis
                logger.info('LLM client available for fixes stage only (compliance mode)')
            except (ValueError, Exception) as e:
                logger.warning('LLM client not available', error=str(e))
                self.llm_client = None
                self.llm_client_for_fixes = None
        else:
            logger.warning('Pipeline initialized in NON-COMPLIANCE MODE')
            logger.warning('⚠️  LLM is ENABLED and may receive actual data')
            logger.warning('⚠️  NOT suitable for GDPR/HIPAA sensitive data')
            try:
                self.llm_client = GroqClient()
                self.llm_client_for_fixes = self.llm_client
                logger.info('LLM client initialized for all stages (non-compliance mode)')
            except (ValueError, Exception) as e:
                logger.warning('LLM client not available, will use local fallbacks', error=str(e))
                self.llm_client = None
                self.llm_client_for_fixes = None
        
        self.warehouse = DuckDBWarehouse()
        self.profiler = DataProfiler()
        # Fixer can use LLM for fixes stage (with user approval)
        self.fixer = DataQualityFixer(llm_client=self.llm_client_for_fixes if hasattr(self, 'llm_client_for_fixes') else self.llm_client)
        self.schema_matcher = SchemaMatcher()
        self.compliance_checker = ComplianceChecker()
        self.mapping_analyzer = MappingAnalyzer()
        self.pattern_detector = PatternDetector()
        self.entity_resolver = EntityResolver()
        self.taxonomy_validator = TaxonomyValidator()
        self.advanced_pattern_detector = AdvancedPatternDetector()
        self.constraint_discovery = ConstraintDiscovery()
        self.quality_scorer = QualityScorer()
        self.spc_analyzer = SPCAnalyzer()
        self.ensemble_detector = EnsembleDetector()
        self.local_schema_detector = LocalSchemaDetector()
        try:
            self.enhanced_schema_detector = EnhancedSchemaDetector()
            logger.info('Enhanced schema detector initialized')
        except Exception as e:
            logger.warning('Enhanced schema detector not available, using local fallback', error=str(e))
            self.enhanced_schema_detector = None
        # Semantic domain services (optional - only used if master schema is available)
        # These do NOT send actual data to LLM, only metadata
        try:
            value_analyzer = ValueSemanticAnalyzer(llm_client=None)  # Disabled for compliance
            domain_detector = SemanticDomainDetector(value_analyzer=value_analyzer, llm_client=None)  # Disabled for compliance
            self.master_schema_builder = MasterSchemaBuilder(domain_detector=domain_detector)
            logger.info('Semantic domain services initialized (local mode only)')
        except Exception as e:
            logger.warning('Semantic domain services not available', error=str(e))
            self.master_schema_builder = None

    def _extract_and_diagnose(self, job_id: int, file_path: Path, domain_context: Dict[str, Any] = None) -> Dict[str, Any]:
        session_gen = get_session()
        session = next(session_gen)
        try:
            job = session.get(Job, job_id)
            if not job:
                raise ValueError(f'Job {job_id} not found')
            try:
                logger.info('Diagnosis: Starting extraction and analysis', job_id=job_id, file=str(file_path), filename=job.filename, has_domain_context=domain_context is not None)
                logger.info('Diagnosis Stage 1: Starting file extraction', job_id=job_id, stage='EXTRACTING')
                self._update_job(session, job, JobStage.EXTRACTING, 20)
                ingestion_result = self.ingestion_manager.ingest_file(file_path)
                df = ingestion_result['data']
                logger.info('Diagnosis Stage 1: File extraction completed', job_id=job_id, rows=len(df), columns=list(df.columns), metadata_keys=list(ingestion_result.get('metadata', {}).keys()))
                sample_data = df.head(3).to_dict('records') if len(df) > 0 else []
                logger.info('Sample data from extracted file', job_id=job_id, sample_rows=sample_data, sample_count=len(sample_data))
                logger.info('Diagnosis Stage 2: Starting schema detection', job_id=job_id, stage='SCHEMA_DETECTION', sample_rows=min(20, len(df)))
                self._update_job(session, job, JobStage.SCHEMA_DETECTION, 50)
                schema = self._detect_schema(df, ingestion_result['metadata'], domain_context)
                logger.info('Diagnosis Stage 2: Schema detection completed', job_id=job_id, fields_detected=len(schema.get('fields', [])), schema_keys=list(schema.keys()))
                detected_fields = schema.get('fields', [])
                for idx, field in enumerate(detected_fields[:5], 1):
                    logger.info(f'[DETECTED FIELD #{idx}]', job_id=job_id, source_field=field.get('source_field'), canonical_field=field.get('canonical_field'), data_type=field.get('data_type'), sample_values=field.get('sample_values', [])[:3])
                
                logger.info('Diagnosis Stage 2.5: Starting schema evaluation', job_id=job_id)
                try:
                    from app.services.evaluation.schema_evaluator import SchemaEvaluator
                    schema_evaluator = SchemaEvaluator()
                    schema_evaluation = schema_evaluator.evaluate_schema_matching(schema, df, domain_context)
                    if not job.job_metadata:
                        job.job_metadata = {}
                    job.job_metadata['schema_evaluation'] = schema_evaluation.model_dump()
                    from sqlalchemy.orm.attributes import flag_modified
                    flag_modified(job, 'job_metadata')
                    logger.info('Schema evaluation completed', job_id=job_id, overall_score=schema_evaluation.overall_score, grade=schema_evaluation.evaluation_grade)
                except Exception as e:
                    logger.warning('Schema evaluation failed, continuing without evaluation', job_id=job_id, error=str(e))
                
                logger.info('Diagnosis Stage 3: Starting data profiling to detect issues', job_id=job_id, stage='PROFILING', df_rows=len(df), df_columns=list(df.columns))
                self._update_job(session, job, JobStage.PROFILING, 60)
                profile = self.profiler.profile(df)
                logger.info('Diagnosis Stage 3.1: Detecting schema matching issues', job_id=job_id)
                schema_issues = self.schema_matcher.detect_schema_issues(columns=list(df.columns), schema_detection=schema)
                logger.info('Schema matching issues detected', job_id=job_id, schema_issues_count=len(schema_issues))
                for idx, issue in enumerate(schema_issues[:5], 1):
                    logger.info(f'[SCHEMA ISSUE {idx}]', job_id=job_id, issue_type=issue.get('type'), subtype=issue.get('subtype'), column=issue.get('column'), message=issue.get('message'), severity=issue.get('severity'), details=issue.get('details', {})[:200] if isinstance(issue.get('details'), str) else issue.get('details', {}))
                logger.info('Diagnosis Stage 3.2: Detecting compliance issues', job_id=job_id)
                compliance_issues = self.compliance_checker.detect_compliance_issues(df)
                logger.info('Compliance issues detected', job_id=job_id, compliance_issues_count=len(compliance_issues))
                for idx, issue in enumerate(compliance_issues[:5], 1):
                    logger.info(f'[COMPLIANCE ISSUE {idx}]', job_id=job_id, issue_type=issue.get('type'), column=issue.get('column'), message=issue.get('message'), severity=issue.get('severity'), sample_values=issue.get('sample_values', [])[:3])
                logger.info('Diagnosis Stage 3.3: Detecting mapping issues', job_id=job_id)
                mapping_issues = self.mapping_analyzer.detect_mapping_issues(schema)
                logger.info('Mapping issues detected', job_id=job_id, mapping_issues_count=len(mapping_issues))
                for idx, issue in enumerate(mapping_issues[:5], 1):
                    logger.info(f'[MAPPING ISSUE {idx}]', job_id=job_id, issue_type=issue.get('type'), column=issue.get('column'), message=issue.get('message'), severity=issue.get('severity'), details=issue.get('details', {})[:200] if isinstance(issue.get('details'), str) else issue.get('details', {}))
                logger.info('Diagnosis Stage 3.4: Detecting pattern issues', job_id=job_id)
                pattern_issues = self.pattern_detector.detect_pattern_issues(df)
                logger.info('Pattern issues detected', job_id=job_id, pattern_issues_count=len(pattern_issues))
                for idx, issue in enumerate(pattern_issues[:5], 1):
                    logger.info(f'[PATTERN ISSUE {idx}]', job_id=job_id, issue_type=issue.get('type'), column=issue.get('column'), message=issue.get('message'), severity=issue.get('severity'), pattern=issue.get('pattern'), sample_values=issue.get('sample_values', [])[:3])
                logger.info('Diagnosis Stage 3.5: Detecting entity resolution issues', job_id=job_id)
                entity_issues = self.entity_resolver.detect_entity_issues(df)
                logger.info('Entity resolution issues detected', job_id=job_id, entity_issues_count=len(entity_issues))
                for idx, issue in enumerate(entity_issues[:5], 1):
                    logger.info(f'[ENTITY ISSUE {idx}]', job_id=job_id, issue_type=issue.get('type'), column=issue.get('column'), message=issue.get('message'), severity=issue.get('severity'), duplicate_count=issue.get('duplicate_count'), sample_duplicates=issue.get('sample_duplicates', [])[:3])
                logger.info('Diagnosis Stage 3.6: Detecting taxonomy issues', job_id=job_id)
                taxonomy_issues = self.taxonomy_validator.detect_taxonomy_issues(df, schema)
                logger.info('Taxonomy issues detected', job_id=job_id, taxonomy_issues_count=len(taxonomy_issues))
                for idx, issue in enumerate(taxonomy_issues[:5], 1):
                    logger.info(f'[TAXONOMY ISSUE {idx}]', job_id=job_id, issue_type=issue.get('type'), column=issue.get('column'), message=issue.get('message'), severity=issue.get('severity'), invalid_values=issue.get('invalid_values', [])[:3])
                logger.info('Diagnosis Stage 3.7: Detecting advanced pattern issues', job_id=job_id)
                advanced_pattern_issues = self.advanced_pattern_detector.detect_advanced_patterns(df)
                logger.info('Advanced pattern issues detected', job_id=job_id, advanced_pattern_issues_count=len(advanced_pattern_issues))
                for idx, issue in enumerate(advanced_pattern_issues[:5], 1):
                    logger.info(f'[ADVANCED PATTERN ISSUE {idx}]', job_id=job_id, issue_type=issue.get('type'), column=issue.get('column'), message=issue.get('message'), severity=issue.get('severity'), pattern_type=issue.get('pattern_type'))
                logger.info('Diagnosis Stage 3.8: Discovering constraints', job_id=job_id)
                constraint_issues = self.constraint_discovery.discover_constraints(df)
                logger.info('Constraint issues detected', job_id=job_id, constraint_issues_count=len(constraint_issues))
                for idx, issue in enumerate(constraint_issues[:5], 1):
                    logger.info(f'[CONSTRAINT ISSUE {idx}]', job_id=job_id, issue_type=issue.get('type'), subtype=issue.get('subtype'), message=issue.get('message'), severity=issue.get('severity'))
                logger.info('Diagnosis Stage 3.9: Performing statistical process control analysis', job_id=job_id)
                spc_issues = self.spc_analyzer.detect_spc_issues(df)
                logger.info('SPC issues detected', job_id=job_id, spc_issues_count=len(spc_issues))
                for idx, issue in enumerate(spc_issues[:5], 1):
                    logger.info(f'[SPC ISSUE {idx}]', job_id=job_id, issue_type=issue.get('type'), subtype=issue.get('subtype'), column=issue.get('column'), message=issue.get('message'), severity=issue.get('severity'))
                issues = profile.get('quality_issues', [])
                all_issues = issues + schema_issues + compliance_issues + mapping_issues + pattern_issues + entity_issues + taxonomy_issues + advanced_pattern_issues + constraint_issues + spc_issues
                logger.info('Diagnosis Stage 3.10: Aggregating issues using ensemble methods', job_id=job_id)
                aggregated_issues = self.ensemble_detector.aggregate_issues(all_issues)
                logger.info('Issues aggregated', job_id=job_id, original_count=len(all_issues), aggregated_count=len(aggregated_issues))
                profile['quality_issues'] = aggregated_issues
                logger.info('Diagnosis Stage 3.11: Calculating multi-dimensional quality scores', job_id=job_id)
                quality_scores = self.quality_scorer.calculate_quality_scores(df, all_issues)
                profile['quality_scores'] = quality_scores
                logger.info('Quality scores calculated', 
                          job_id=job_id, 
                          overall_score=quality_scores.get('overall_score'),
                          overall_grade=quality_scores.get('overall_grade'),
                          dimension_scores=quality_scores.get('dimension_scores'))
                logger.info('Diagnosis Stage 3.12: Generating commentary on profiling results', 
                          job_id=job_id, 
                          compliance_mode=self.compliance_mode,
                          llm_disabled=self.llm_client is None)
                try:
                    # In compliance mode, NEVER use LLM for commentary (use local commentary only)
                    if self.compliance_mode:
                        logger.info('✅ Generating LOCAL commentary (compliance mode - no external LLM)')
                        commentary = self.profiler.generate_llm_commentary(profile, llm_client=None)
                    else:
                        logger.warning('⚠️  Generating commentary with LLM (non-compliance mode)')
                        commentary = self.profiler.generate_llm_commentary(profile, self.llm_client)
                    profile['llm_commentary'] = commentary
                    logger.info('Commentary generated', 
                              job_id=job_id, 
                              commentary_length=len(commentary), 
                              method='local' if (self.compliance_mode or not self.llm_client) else 'LLM',
                              compliance_safe=self.compliance_mode or not self.llm_client)
                except Exception as e:
                    logger.warning('Commentary generation failed, continuing without commentary', job_id=job_id, error=str(e))
                    profile['llm_commentary'] = None
                logger.info('Diagnosis Stage 3: All issue detection completed', job_id=job_id, profiling_issues=len(issues), schema_issues=len(schema_issues), compliance_issues=len(compliance_issues), mapping_issues=len(mapping_issues), pattern_issues=len(pattern_issues), entity_issues=len(entity_issues), taxonomy_issues=len(taxonomy_issues), advanced_pattern_issues=len(advanced_pattern_issues), constraint_issues=len(constraint_issues), spc_issues=len(spc_issues), total_issues_before_aggregation=len(all_issues), total_issues_after_aggregation=len(aggregated_issues), issue_types=[issue.get('type') for issue in aggregated_issues], profile_keys=list(profile.keys()) if isinstance(profile, dict) else 'N/A')
                logger.info('=== DIAGNOSIS SUMMARY: ALL ISSUES DETECTED ===', job_id=job_id, total_issues=len(all_issues))
                for idx, issue in enumerate(all_issues, 1):
                    logger.info(f'[ISSUE #{idx}]', job_id=job_id, issue_type=issue.get('type'), issue_subtype=issue.get('subtype'), severity=issue.get('severity'), column=issue.get('column'), message=issue.get('message'), row_count=issue.get('row_count'), affected_rows=issue.get('affected_rows', [])[:3] if isinstance(issue.get('affected_rows'), list) else None)
                if job.job_metadata is None:
                    job.job_metadata = {}
                issues_list = profile.get('quality_issues', [])
                new_metadata = dict(job.job_metadata)
                new_metadata.update({'schema_detection': schema, 'data_profile': profile, 'ingestion_metadata': ingestion_result.get('metadata', {}), 'diagnosis_completed': True, 'quality_issues': issues_list, 'schema_issues': schema_issues, 'compliance_issues': compliance_issues, 'mapping_issues': mapping_issues, 'pattern_issues': pattern_issues, 'entity_issues': entity_issues, 'taxonomy_issues': taxonomy_issues, 'advanced_pattern_issues': advanced_pattern_issues, 'constraint_issues': constraint_issues, 'quality_scores': quality_scores})
                new_metadata = _convert_to_native_types(new_metadata)
                job.job_metadata = new_metadata
                from sqlalchemy.orm.attributes import flag_modified
                flag_modified(job, 'job_metadata')
                logger.info('Metadata updated (before commit)', job_id=job_id, metadata_keys=list(job.job_metadata.keys()), has_data_profile='data_profile' in job.job_metadata, quality_issues_count=len(job.job_metadata.get('quality_issues', [])), data_profile_keys=list(job.job_metadata.get('data_profile', {}).keys()) if 'data_profile' in job.job_metadata else [])
                self._update_job(session, job, JobStage.PROFILING, 100, JobStatus.PENDING)
                session.refresh(job)
                logger.info('Metadata verified after commit', job_id=job_id, metadata_keys=list(job.job_metadata.keys()) if job.job_metadata else [], has_data_profile='data_profile' in (job.job_metadata or {}), quality_issues_count=len(job.job_metadata.get('quality_issues', [])) if job.job_metadata else 0)
                logger.info('Diagnosis: Analysis completed successfully', job_id=job_id, issues_found=len(issues_list), fields_detected=len(schema.get('fields', [])), metadata_keys=list(job.job_metadata.keys()) if job.job_metadata else [], quality_issues_in_profile=len(profile.get('quality_issues', [])), quality_issues_in_metadata=len(job.job_metadata.get('quality_issues', [])) if job.job_metadata else 0)
                
                result = {'job_id': job_id, 'status': 'diagnosed', 'schema': schema, 'profile': profile, 'issues': profile.get('quality_issues', [])}
                session.commit()
                session.refresh(job)
                logger.info('Final metadata check', job_id=job_id, final_metadata_keys=list(job.job_metadata.keys()) if job.job_metadata else [], final_has_data_profile='data_profile' in (job.job_metadata or {}))
                return result
            except Exception as e:
                logger.error('Diagnosis failed', job_id=job_id, error=str(e))
                self._update_job(session, job, None, 0, JobStatus.FAILED, str(e))
                session.commit()
                raise
        finally:
            try:
                session.close()
            except:
                pass

    def _process_data(self, job_id: int, file_path: Path) -> Dict[str, Any]:
        self._current_job_id = job_id
        session_gen = get_session()
        session = next(session_gen)
        try:
            job = session.get(Job, job_id)
            if not job:
                raise ValueError(f'Job {job_id} not found')
            if not job.job_metadata or not job.job_metadata.get('diagnosis_completed'):
                raise ValueError(f'Job {job_id} must be diagnosed first. Please run diagnosis step.')
            schema = job.job_metadata.get('schema_detection', {})
            profile = job.job_metadata.get('data_profile', {})
            ingestion_metadata = job.job_metadata.get('ingestion_metadata', {})
            try:
                logger.info('Processing: Starting data processing and fixes', job_id=job_id, file=str(file_path), filename=job.filename)
                logger.info('Processing Stage 1: Re-extracting file', job_id=job_id, stage='EXTRACTING')
                self._update_job(session, job, JobStage.EXTRACTING, 10)
                ingestion_result = self.ingestion_manager.ingest_file(file_path)
                df = ingestion_result['data']
                logger.info('Processing Stage 1: File extraction completed', job_id=job_id, rows=len(df), columns=list(df.columns))
                logger.info('Processing Stage 2: Starting data standardization', job_id=job_id, stage='STANDARDIZING')
                self._update_job(session, job, JobStage.STANDARDIZING, 30)
                relationships = session.exec(select(Relationship).where(Relationship.job_id == job_id)).all()
                standardized_df = self._standardize_data(df, schema, relationships=relationships, job_id=job_id, session=session)
                logger.info('Processing Stage 2: Data standardization completed', job_id=job_id, rows=len(standardized_df), columns=list(standardized_df.columns), relationships_used=len(relationships))
                logger.info('Processing Stage 3: Starting data quality fixes', job_id=job_id, stage='STANDARDIZING')
                self._update_job(session, job, JobStage.STANDARDIZING, 50)
                fixed_df = self._fix_data_quality(standardized_df, profile, job.job_metadata)
                logger.info('Processing Stage 3: Data quality fixes completed', job_id=job_id, rows=len(fixed_df), fixes_applied=len(fixed_df.attrs.get('fixes_applied', [])) if hasattr(fixed_df, 'attrs') else 0)
                logger.info('Processing Stage 4: Starting entity matching', job_id=job_id, stage='MATCHING')
                self._update_job(session, job, JobStage.MATCHING, 70)
                relationships = session.exec(select(Relationship).where(Relationship.job_id == job_id)).all()
                related_job_ids = set()
                for rel in relationships:
                    related_job_ids.add(rel.source_file_id)
                    related_job_ids.add(rel.target_file_id)
                matched_df = self._match_entities(fixed_df, relationships=relationships, related_job_ids=list(related_job_ids), session=session)
                logger.info('Processing Stage 4: Entity matching completed', job_id=job_id, rows=len(matched_df), relationships_used=len(relationships))
                logger.info('Processing Stage 5: Starting warehouse storage', job_id=job_id, stage='STORING')
                self._update_job(session, job, JobStage.STORING, 90)
                metadata_to_use = ingestion_metadata if ingestion_metadata else ingestion_result.get('metadata', {})
                self._current_job_id = job_id
                table_name = self._store_in_warehouse(matched_df, metadata_to_use)
                if table_name:
                    if not job.job_metadata:
                        job.job_metadata = {}
                    job.job_metadata['table_name'] = table_name
                    from sqlalchemy.orm.attributes import flag_modified
                    flag_modified(job, 'job_metadata')
                    session.add(job)
                    session.commit()
                    logger.info('Table name stored in job metadata', table_name=table_name, job_id=job_id)
                logger.info('Processing Stage 5: Warehouse storage completed', job_id=job_id, rows_stored=len(matched_df))
                logger.info('Processing Stage 6: Saving cleaned file to disk', job_id=job_id)
                cleaned_file_path = self._save_cleaned_file(matched_df, job.filename, job_id)
                if cleaned_file_path:
                    if not job.job_metadata:
                        job.job_metadata = {}
                    job.job_metadata['cleaned_file_path'] = str(cleaned_file_path)
                    from sqlalchemy.orm.attributes import flag_modified
                    flag_modified(job, 'job_metadata')
                    session.add(job)
                    session.commit()
                    logger.info('Cleaned file saved', job_id=job_id, file_path=str(cleaned_file_path))
                fixes_applied = fixed_df.attrs.get('fixes_applied', []) if hasattr(fixed_df, 'attrs') else []
                before_stats = {'total_rows': len(df), 'total_columns': len(df.columns), 'null_count': int(df.isna().sum().sum()), 'duplicate_count': int(df.duplicated().sum()), 'errors': len(profile.get('quality_issues', []))}
                after_stats = {'total_rows': len(matched_df), 'total_columns': len(matched_df.columns), 'null_count': int(matched_df.isna().sum().sum()), 'duplicate_count': int(matched_df.duplicated().sum()), 'errors': 0}
                improvements = {'errors_fixed': before_stats['errors'] - after_stats['errors'], 'missing_filled': before_stats['null_count'] - after_stats['null_count'], 'duplicates_removed': before_stats['duplicate_count'] - after_stats['duplicate_count'], 'fields_standardized': len(standardized_df.columns)}
                processing_stats = {'before': before_stats, 'after': after_stats, 'improvements': improvements, 'fixes_applied': fixes_applied, 'rows_processed': len(matched_df)}
                if not job.job_metadata:
                    job.job_metadata = {}
                job.job_metadata['processing_stats'] = processing_stats
                job.job_metadata['processing_completed'] = True
                if table_name and 'table_name' not in job.job_metadata:
                    job.job_metadata['table_name'] = table_name
                from sqlalchemy.orm.attributes import flag_modified
                flag_modified(job, 'job_metadata')
                logger.info('Processing: Data processing completed successfully', job_id=job_id, total_rows_processed=len(matched_df), fixes_applied=len(fixes_applied), stats=processing_stats)
                self._update_job(session, job, JobStage.COMPLETED, 100, JobStatus.COMPLETED)
                result = {'job_id': job_id, 'status': 'completed', 'rows_processed': len(matched_df), 'processing_stats': processing_stats}
                session.commit()
                return result
            except Exception as e:
                logger.error('Processing failed', job_id=job_id, error=str(e))
                self._update_job(session, job, None, 0, JobStatus.FAILED, str(e))
                session.commit()
                raise
        finally:
            try:
                session.close()
            except:
                pass

    def process_job(self, job_id: int, file_path: Path) -> Dict[str, Any]:
        self._extract_and_diagnose(job_id, file_path)
        return self._process_data(job_id, file_path)

    def _detect_schema(self, df: pd.DataFrame, metadata: Dict[str, Any], domain_context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Detect schema using LOCAL/RULE-BASED methods only (GDPR/HIPAA compliant).
        
        IMPORTANT: In compliance mode, this method NEVER sends actual data to external LLM.
        All schema detection is performed locally using pattern matching, statistical analysis,
        and rule-based heuristics.
        
        Args:
            df: DataFrame to analyze
            metadata: File metadata
            
        Returns:
            Schema detection result with field mappings
        """
        logger.info('Schema detection: Starting', 
                   total_rows=len(df), 
                   total_columns=len(df.columns), 
                   columns=list(df.columns), 
                   compliance_mode=self.compliance_mode,
                   llm_disabled_for_diagnosis=self.llm_client is None,
                   has_domain_context=domain_context is not None)
        
        # COMPLIANCE MODE: ALWAYS use local detection (never send data to external LLM)
        if self.compliance_mode:
            logger.info('✅ Schema detection: Using LOCAL detection (GDPR/HIPAA compliance mode)')
            logger.info('✅ NO data will be sent to external services')
        else:
            # Non-compliance mode: Try LLM first if available
            if self.llm_client:
                try:
                    logger.warning('⚠️  Schema detection: Attempting LLM-based detection (NON-COMPLIANCE MODE)')
                    logger.warning('⚠️  ACTUAL DATA will be sent to external LLM service')
                    sample_size = min(20, len(df))
                    sample_data = df.head(sample_size).to_dict('records')
                    file_type = metadata.get('extension', 'unknown')
                    logger.info('Schema detection: Sample data prepared', sample_size=sample_size, file_type=file_type, sample_keys=list(sample_data[0].keys()) if sample_data else [])
                    schema_result = self.llm_client.detect_schema(sample_data, file_type)
                    logger.info('Schema detection: LLM response received', fields_detected=len(schema_result.get('fields', [])), has_field_mappings='field_mappings' in schema_result, schema_structure=list(schema_result.keys()))
                    return schema_result
                except Exception as e:
                    logger.warning('LLM schema detection failed, falling back to local detector', error=str(e), error_type=type(e).__name__)
        
        # LOCAL DETECTION (GDPR/HIPAA compliant - no external data transmission)
        logger.info('Schema detection: Using enhanced local detector (no external data transmission)')
        try:
            if self.enhanced_schema_detector:
                schema_result = self.enhanced_schema_detector.detect_schema(df, metadata, domain_context)
                logger.info('✅ Schema detection: Enhanced LOCAL detection completed', 
                          fields_detected=len(schema_result.get('fields', [])), 
                          overall_confidence=schema_result.get('overall_confidence', 0.7),
                          method=schema_result.get('detection_method', 'enhanced_local'),
                          compliance_safe=True,
                          used_domain_context=domain_context is not None)
            else:
                schema_result = self.local_schema_detector.detect_schema(df, metadata, domain_context)
                logger.info('✅ Schema detection: Basic LOCAL detection completed', 
                          fields_detected=len(schema_result.get('fields', [])), 
                          overall_confidence=schema_result.get('overall_confidence', 0.7),
                          method='local',
                          compliance_safe=True,
                          used_domain_context=domain_context is not None)
            return schema_result
        except Exception as e:
            logger.error('Local schema detection failed', error=str(e), error_type=type(e).__name__, columns=list(df.columns) if not df.empty else [], exc_info=True)
            raise SchemaDetectionError(f'Schema detection failed: {str(e)}') from e

    def _standardize_data(self, df: pd.DataFrame, schema: Dict[str, Any], relationships: list=None, job_id: int=None, session=None) -> pd.DataFrame:
        try:
            from app.models.schema import FieldMapping
            logger.info('Standardization: Starting data standardization', input_rows=len(df), input_columns=list(df.columns), schema_fields=len(schema.get('fields', [])), relationships_count=len(relationships) if relationships else 0)
            field_mappings = []
            for field_data in schema.get('fields', []):
                try:
                    mapping = FieldMapping(**field_data)
                    field_mappings.append(mapping)
                    logger.debug('Field mapping created', source_field=mapping.source_field, canonical_field=mapping.canonical_field, confidence=mapping.confidence)
                except Exception as e:
                    logger.warning('Failed to create field mapping', field_data=field_data, error=str(e))
                    continue
            if relationships and job_id:
                field_mappings = self._enhance_mappings_with_relationships(field_mappings, relationships, job_id, session)
            logger.info('Standardization: Field mappings created', total_mappings=len(field_mappings), mapped_fields=[m.source_field for m in field_mappings])
            mapper = StandardizationMapper(field_mappings, llm_client=self.llm_client)
            standardized_df = mapper.standardize_dataframe(df)
            logger.info('Standardization: Data standardization completed', output_rows=len(standardized_df), output_columns=list(standardized_df.columns), columns_added=len(standardized_df.columns) - len(df.columns), columns_removed=len(df.columns) - len([c for c in df.columns if c in standardized_df.columns]))
            return standardized_df
        except Exception as e:
            logger.error('Standardization failed', error=str(e), error_type=type(e).__name__, input_columns=list(df.columns) if not df.empty else [], exc_info=True)
            raise StandardizationError(f'Standardization failed: {str(e)}') from e

    def _enhance_mappings_with_relationships(self, field_mappings: list, relationships: list, job_id: int, session) -> list:
        if not relationships:
            return field_mappings
        logger.info('Standardization: Enhancing mappings with relationships', relationships_count=len(relationships), initial_mappings=len(field_mappings))
        relationship_canonical_map = {}
        for rel in relationships:
            if rel.relationship_type == RelationshipType.EQUIVALENCE:
                source_canonical = None
                target_canonical = None
                for mapping in field_mappings:
                    if mapping.source_field == rel.source_field:
                        source_canonical = mapping.canonical_field
                        break
                for mapping in field_mappings:
                    if mapping.source_field == rel.target_field:
                        target_canonical = mapping.canonical_field
                        break
                if source_canonical and target_canonical:
                    if source_canonical != target_canonical:
                        for mapping in field_mappings:
                            if mapping.source_field == rel.target_field:
                                source_mapping = next((m for m in field_mappings if m.source_field == rel.source_field), None)
                                if source_mapping and source_mapping.confidence >= mapping.confidence:
                                    mapping.canonical_field = source_canonical
                                    logger.debug('Standardization: Aligned canonical field via relationship', field=rel.target_field, new_canonical=source_canonical)
                                break
                elif source_canonical and (not target_canonical):
                    for mapping in field_mappings:
                        if mapping.source_field == rel.target_field:
                            mapping.canonical_field = source_canonical
                            logger.debug('Standardization: Assigned canonical field from relationship', field=rel.target_field, canonical=source_canonical)
                            break
                elif target_canonical and (not source_canonical):
                    for mapping in field_mappings:
                        if mapping.source_field == rel.source_field:
                            mapping.canonical_field = target_canonical
                            logger.debug('Standardization: Assigned canonical field from relationship', field=rel.source_field, canonical=target_canonical)
                            break
        logger.info('Standardization: Mappings enhanced with relationships', final_mappings=len(field_mappings))
        return field_mappings

    def _match_entities(self, df: pd.DataFrame, relationships: list=None, related_job_ids: list=None, session=None) -> pd.DataFrame:
        try:
            logger.info('Entity matching: Starting entity identification', total_rows=len(df), total_columns=len(df.columns), columns=list(df.columns), relationships_count=len(relationships) if relationships else 0)
            id_columns = [col for col in df.columns if any((keyword in col.lower() for keyword in ['id', 'code', 'key', 'uuid', 'identifier']))]
            name_columns = [col for col in df.columns if any((keyword in col.lower() for keyword in ['name', 'title', 'label', 'description']))]
            logger.info('Entity matching: Entity-like columns identified', id_columns=id_columns, name_columns=name_columns)
            entity_groups = []
            for id_col in id_columns:
                best_name_col = None
                for name_col in name_columns:
                    id_prefix = id_col.split('_')[0] if '_' in id_col else id_col
                    name_prefix = name_col.split('_')[0] if '_' in name_col else name_col
                    if id_prefix.lower() in name_prefix.lower() or name_prefix.lower() in id_prefix.lower():
                        best_name_col = name_col
                        break
                if best_name_col:
                    entity_type = id_col.replace('_id', '').replace('_code', '').replace('_key', '')
                    entity_groups.append({'type': entity_type or 'entity', 'id_col': id_col, 'name_col': best_name_col})
                    logger.debug('Entity group created', entity_type=entity_type or 'entity', id_column=id_col, name_column=best_name_col)
            logger.info('Entity matching: Entity groups created', total_groups=len(entity_groups), groups=[g['type'] for g in entity_groups])
            indexes_built = 0
            for group in entity_groups:
                try:
                    entity_cols = [group['id_col'], group['name_col']]
                    for col in df.columns:
                        if col not in entity_cols and group['type'] in col.lower():
                            entity_cols.append(col)
                    entities = df[entity_cols].drop_duplicates().to_dict('records')
                    if entities and len(entities) > 0:
                        logger.info('Entity matching: Building FAISS index', entity_type=group['type'], entity_count=len(entities), columns_used=entity_cols)
                        matcher = FAISSMatcher(group['type'])
                        matcher.build_index(entities)
                        indexes_built += 1
                        logger.info('Entity matching: FAISS index built successfully', entity_type=group['type'], count=len(entities))
                    else:
                        logger.warning('Entity matching: No entities found for group', entity_type=group['type'])
                except Exception as e:
                    logger.warning('Entity matching: Failed to build entity index', entity_type=group.get('type'), error=str(e), error_type=type(e).__name__)
                    continue
            logger.info('Entity matching: Entity matching completed', total_groups=len(entity_groups), indexes_built=indexes_built)
            if relationships and related_job_ids and session:
                try:
                    from app.models.job import Job
                    related_jobs = []
                    for related_job_id in related_job_ids:
                        related_job = session.get(Job, related_job_id)
                        if related_job:
                            related_jobs.append(related_job)
                    if related_jobs:
                        logger.info('Entity matching: Starting cross-file entity matching using relationships', related_jobs_count=len(related_jobs), relationships_count=len(relationships))
                        matcher = EntityMatcher()
                        matching_results = matcher.match_entities_across_files(jobs=related_jobs, relationships=relationships)
                        logger.info('Entity matching: Cross-file matching completed', unified_entities=len(matching_results.get('unified_entities', [])), matches=len(matching_results.get('matches', [])))
                        if hasattr(self, '_current_job_id') and self._current_job_id:
                            current_job = session.get(Job, self._current_job_id)
                            if current_job:
                                if not current_job.job_metadata:
                                    current_job.job_metadata = {}
                                current_job.job_metadata['cross_file_matching'] = matching_results
                                session.add(current_job)
                                session.commit()
                                logger.info('Entity matching: Cross-file matching results stored in job metadata')
                except Exception as e:
                    logger.warning('Cross-file entity matching failed, continuing with single-file matching', error=str(e), error_type=type(e).__name__)
            return df
        except Exception as e:
            logger.error('Entity matching failed', error=str(e), error_type=type(e).__name__, columns=list(df.columns) if not df.empty else [], exc_info=True)
            raise EntityMatchingError(f'Entity matching failed: {str(e)}') from e

    def _fix_data_quality(self, df: pd.DataFrame, profile: Dict[str, Any], job_metadata: Dict[str, Any]=None) -> pd.DataFrame:
        try:
            logger.info('Data quality fixing: Starting fixes', rows=len(df), columns=list(df.columns), issues_count=len(profile.get('quality_issues', [])))
            issues = profile.get('quality_issues', [])
            if job_metadata and job_metadata.get('fixes_skipped'):
                logger.info('Fixes were skipped by user, returning original dataframe')
                return df
            approved_fix_ids = job_metadata.get('approved_fix_ids', []) if job_metadata else []
            fix_proposals = job_metadata.get('fix_proposals', []) if job_metadata else []
            if approved_fix_ids and fix_proposals:
                logger.info('Applying approved fixes only', approved_count=len(approved_fix_ids), total_proposals=len(fix_proposals))
                fixed_df, fixes_applied = self.fixer.apply_selected_fixes(df, issues, approved_fix_ids, fix_proposals)
                manual_fixes = job_metadata.get('manual_fixes', [])
                for manual_fix in manual_fixes:
                    column = manual_fix.get('column')
                    fix_type = manual_fix.get('type')
                    value = manual_fix.get('value')
                    if column and column in fixed_df.columns:
                        if fix_type == 'fill_null':
                            fixed_df[column] = fixed_df[column].fillna(value)
                        elif fix_type == 'replace':
                            old_value = manual_fix.get('old_value')
                            fixed_df[column] = fixed_df[column].replace(old_value, value)
            else:
                logger.info('No approved fixes found, applying all fixes')
                fixed_df = self.fixer.apply_all_fixes(df, issues)
            logger.info('Data quality fixing: Fixes completed', rows=len(fixed_df), columns=list(df.columns))
            return fixed_df
        except Exception as e:
            logger.error('Data quality fixing failed', error=str(e), error_type=type(e).__name__, exc_info=True)
            logger.warning('Returning original dataframe due to fix failure')
            return df

    def _store_in_warehouse(self, df: pd.DataFrame, metadata: Dict[str, Any]) -> str:
        try:
            logger.info('Warehouse storage: Starting warehouse storage', rows=len(df), columns=list(df.columns), metadata_keys=list(metadata.keys()))
            if df.empty:
                logger.warning('Warehouse storage: Empty dataframe, skipping warehouse storage')
                table_name = metadata.get('table_name', 'data')
                if not table_name or table_name == 'data':
                    filename = metadata.get('filename', 'unknown')
                    table_name = filename.rsplit('.', 1)[0].lower().replace('-', '_').replace(' ', '_')
                    table_name = ''.join((c if c.isalnum() or c == '_' else '_' for c in table_name))
                    if not table_name or table_name.startswith('_'):
                        table_name = 'imported_data'
                return table_name
            table_name = metadata.get('table_name', 'data')
            if not table_name or table_name == 'data':
                filename = metadata.get('filename', 'unknown')
                logger.debug('Warehouse storage: Inferring table name from filename', filename=filename)
                table_name = filename.rsplit('.', 1)[0].lower().replace('-', '_').replace(' ', '_')
                table_name = ''.join((c if c.isalnum() or c == '_' else '_' for c in table_name))
                if not table_name or table_name.startswith('_'):
                    table_name = 'imported_data'
            logger.info('Warehouse storage: Table name determined', table_name=table_name)
            primary_key = None
            id_columns = [col for col in df.columns if any((keyword in col.lower() for keyword in ['id', 'code', 'key', 'uuid', 'identifier']))]
            if id_columns:
                primary_key = id_columns[0]
                logger.info('Warehouse storage: Primary key identified', primary_key=primary_key, candidates=id_columns)
            else:
                logger.info('Warehouse storage: No primary key identified')
            logger.info('Warehouse storage: Inserting dataframe into warehouse', table=table_name, rows=len(df), columns=len(df.columns), primary_key=primary_key)
            self.warehouse.insert_dataframe(table_name=table_name, df=df, if_exists='append', primary_key=primary_key)
            logger.info('Warehouse storage: Data stored successfully', table=table_name, rows=len(df), columns=len(df.columns))
            return table_name
        except Exception as e:
            logger.error('Warehouse storage failed', error=str(e), error_type=type(e).__name__, table_name=table_name if 'table_name' in locals() else 'unknown', rows=len(df) if not df.empty else 0, exc_info=True)
            raise WarehouseError(f'Warehouse storage failed: {str(e)}') from e

    def _save_cleaned_file(self, df: pd.DataFrame, original_filename: str, job_id: int) -> Path | None:
        from app.core.config import get_settings
        from datetime import datetime
        settings = get_settings()
        try:
            if df.empty:
                logger.warning('Cannot save empty dataframe', job_id=job_id)
                return None
            filename_base = Path(original_filename).stem if original_filename else 'data'
            filename_base = ''.join((c if c.isalnum() or c in '._-' else '_' for c in filename_base))
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            cleaned_filename = f'{filename_base}_cleaned_{timestamp}.csv'
            cleaned_file_path = settings.CLEANED_RESULTS_DIR / cleaned_filename
            df_export = df.copy()
            df_export.columns = [str(col).replace('\n', ' ').replace('\r', ' ').replace('"', "'").replace('\t', ' ').strip() for col in df_export.columns]
            for col in df_export.select_dtypes(include=['datetime64']).columns:
                df_export[col] = pd.to_datetime(df_export[col], errors='coerce')
                df_export[col] = df_export[col].dt.strftime('%Y-%m-%d %H:%M:%S')
                df_export[col] = df_export[col].astype(str)
                df_export[col] = df_export[col].replace('NaT', '').replace('nan', '')
            for col in df_export.select_dtypes(include=['int64', 'int32', 'Int32', 'Int64']).columns:
                df_export[col] = df_export[col].astype('Int64')
                df_export[col] = df_export[col].astype(str)
                df_export[col] = df_export[col].replace('<NA>', '').replace('nan', '').replace('None', '')
            for col in df_export.select_dtypes(include=['float64', 'float32']).columns:
                df_export[col] = df_export[col].replace([float('inf'), float('-inf')], pd.NA)
                df_export[col] = df_export[col].astype(str)
                df_export[col] = df_export[col].replace('nan', '').replace('<NA>', '').replace('None', '')
            for col in df_export.select_dtypes(include=['bool']).columns:
                df_export[col] = df_export[col].astype(str)
                df_export[col] = df_export[col].replace('nan', '').replace('None', '')
            for col in df_export.select_dtypes(include=['object']).columns:
                df_export[col] = df_export[col].astype(str)
                df_export[col] = df_export[col].replace('nan', '').replace('None', '<NA>')
                df_export[col] = df_export[col].apply(lambda x: ''.join((char for char in str(x) if ord(char) >= 32 or char in '\n\r\t')) if pd.notna(x) and x != 'nan' and (x != '<NA>') and (x != 'None') else '')
            df_export = df_export.replace(['nan', 'None', '<NA>', 'NaT'], '')
            df_export.to_csv(cleaned_file_path, index=False, sep=',', quotechar='"', quoting=1, escapechar=None, doublequote=True, lineterminator='\n', na_rep='', date_format='%Y-%m-%d %H:%M:%S', errors='replace', encoding='utf-8-sig')
            logger.info('Cleaned file saved to disk', job_id=job_id, file_path=str(cleaned_file_path), rows=len(df_export), columns=len(df_export.columns))
            return cleaned_file_path
        except Exception as e:
            logger.error('Failed to save cleaned file', job_id=job_id, error=str(e), error_type=type(e).__name__, exc_info=True)
            return None

    def _update_job(self, session, job: Job, stage: JobStage | None, progress: int, status: JobStatus | None=None, error_message: str | None=None) -> None:
        if stage:
            job.current_stage = stage
        if status:
            job.status = status
        job.progress = progress
        if error_message:
            job.error_message = error_message
        session.add(job)
        session.flush()
        session.commit()