from pathlib import Path
from typing import Dict, List, Tuple
import pandas as pd
from difflib import SequenceMatcher
from app.core.config import get_settings
from app.core.logging import get_logger
from app.models.job import Job
from app.models.relationship import MatchStrategy, RelationshipCandidate, RelationshipType
from app.services.ingestion.manager import IngestionManager
from app.services.llm.embeddings import EmbeddingService
from app.services.llm.groq_client import GroqClient
from app.services.relationships.field_profiler import FieldProfiler
from app.services.relationships.embedding_generator import EmbeddingGenerator
from app.services.relationships.similarity_calculator import SimilarityCalculator
from app.services.relationships.candidate_aggregator import CandidateAggregator
from app.services.relationships.relationship_validator import RelationshipValidator
from app.services.relationships.relationship_ranker import RelationshipRanker
settings = get_settings()
logger = get_logger(__name__)

class RelationshipDetector:

    def __init__(self):
        self.embedding_service = None
        self.llm_client = None
        self.field_profiler = FieldProfiler()
        self.embedding_generator = EmbeddingGenerator()
        self.similarity_calculator = SimilarityCalculator()
        self.candidate_aggregator = CandidateAggregator()
        self.relationship_validator = RelationshipValidator()
        self.relationship_ranker = RelationshipRanker()
        self.field_profiles_cache = {}
        self.field_embeddings_cache = {}
        self._invalid_combinations = {
            ('currency', 'current_stock'), ('currency', 'stock'), ('currency', 'inventory'),
            ('currency', 'quantity'), ('currency', 'qty'), ('currency', 'category'),
            ('location_name', 'sku_desc'), ('location_name', 'sku_name'), ('location_name', 'product_name'),
            ('location', 'product_name'), ('location', 'sku_desc'), ('location', 'sku_name'),
            ('current_stock', 'currency'), ('stock', 'currency'), ('inventory', 'currency'),
            ('quantity', 'currency'), ('qty', 'currency'),
            ('sku_desc', 'location_name'), ('sku_name', 'location_name'), ('product_name', 'location_name'),
            ('product_name', 'location'), ('sku_desc', 'location'), ('sku_name', 'location'),
            ('customer', 'location_name'), ('customer', 'product_code'), ('customer', 'current_stock'),
            ('customer', 'category'), ('customer', 'last_restocked'), ('customer', 'status'),
            ('customer', 'warehouse_manager'), ('customer', 'store_code'), ('customer', 'currency'),
            ('customer', 'loyalty_or_phone'), ('customer', 'supplier'), ('customer', 'supplier_code'),
            ('customer', 'unit_cost'), ('customer', 'lead_time'),
            ('ship_addr', 'warehouse_id'), ('ship_addr', 'unit_price'), ('ship_addr', 'last_restocked'),
            ('ship_addr', 'warehouse_manager'), ('ship_addr', 'store_code'), ('ship_addr', 'sku_desc'),
            ('ship_addr', 'supplier'), ('ship_addr', 'supplier_code'), ('ship_addr', 'sku_name'),
            ('ship_addr', 'valid_from'),
            ('order_id', 'product_code'), ('order_id', 'product_description'), ('order_id', 'reorder_level'),
            ('order_id', 'last_restocked'),
            ('items', 'category'), ('items', 'status'), ('items', 'txn_ts'),
            ('gross_amount', 'current_stock'), ('gross_amount', 'payment_method'), ('gross_amount', 'sku_name'),
            ('gross_amount', 'tax_notes'),
            ('status', 'category'), ('status', 'sku_desc'), ('status', 'sku'),
            ('created_at', 'warehouse_id'), ('created_at', 'location_name'), ('created_at', 'category'),
            ('created_at', 'current_stock'), ('created_at', 'last_restocked'), ('created_at', 'warehouse_manager'),
            ('created_at', 'register_id|sku'), ('created_at', 'payment_method'),
            ('last_event', 'location_name'), ('last_event', 'status'), ('last_event', 'store_code'),
            ('commentary', 'category'), ('commentary', 'status'), ('commentary', 'currency'),
            ('warehouse_id', 'txn_id'), ('warehouse_id', 'store_code'), ('warehouse_id', 'register_id|sku'),
            ('warehouse_id', 'sku_desc'), ('warehouse_id', 'payment_method'), ('warehouse_id', 'loyalty_or_phone'),
            ('warehouse_id', 'supplier_code'), ('warehouse_id', 'sku_name'),
            ('location_name', 'txn_id'), ('location_name', 'store_code'), ('location_name', 'txn_ts'),
            ('location_name', 'loyalty_or_phone'), ('location_name', 'lead_time'),
            ('product_code', 'store_code'), ('product_code', 'unit_price'),
            ('product_description', 'unit_price'), ('product_description', 'supplier_code'), ('product_description', 'unit_cost'),
            ('category', 'currency'), ('category', 'notes'), ('category', 'tax_notes'),
            ('current_stock', 'store_code'), ('current_stock', 'register_id|sku'), ('current_stock', 'txn_ts'),
            ('current_stock', 'payment_method'),
            ('reorder_level', 'store_code'),
            ('unit_price', 'store_code'), ('unit_price', 'sku_desc'), ('unit_price', 'payment_method'),
            ('unit_price', 'supplier'), ('unit_price', 'tax_notes'),
            ('price_currency', 'store_code'), ('price_currency', 'payment_method'), ('price_currency', 'supplier_code'),
            ('last_restocked', 'txn_id'), ('last_restocked', 'register_id|sku'), ('last_restocked', 'sku_desc'),
            ('last_restocked', 'unit_price'), ('last_restocked', 'payment_method'), ('last_restocked', 'loyalty_or_phone'),
            ('last_restocked', 'supplier_code'), ('last_restocked', 'valid_from'), ('last_restocked', 'tax_notes'),
            ('status', 'sku_desc'), ('status', 'sku'), ('status', 'tax_notes'),
            ('notes', 'txn_ts'),
            ('warehouse_manager', 'store_code'), ('warehouse_manager', 'loyalty_or_phone'),
            ('warehouse_manager', 'supplier'), ('warehouse_manager', 'supplier_code'), ('warehouse_manager', 'sku_name'),
            ('txn_id', 'supplier_code'), ('txn_id', 'tax_notes'),
            ('store_code', 'supplier_code'), ('store_code', 'unit_cost'),
            ('register_id|sku', 'supplier_code'), ('register_id|sku', 'sku_name'),
            ('sku_desc', 'supplier'), ('sku_desc', 'supplier_code'), ('sku_desc', 'currency'), ('sku_desc', 'tax_notes'),
            ('qty', 'moq'),
            ('unit_price', 'supplier'), ('unit_price', 'supplier_code'), ('unit_price', 'sku_name'),
            ('unit_price', 'currency'), ('unit_price', 'tax_notes'),
            ('txn_ts', 'unit_cost'), ('txn_ts', 'lead_time'), ('txn_ts', 'tax_notes'),
            ('payment_method', 'supplier_code'), ('payment_method', 'unit_cost'),
            ('loyalty_or_phone', 'supplier_code'),
            ('notes', 'tax_notes'),
        }

    def _is_invalid_combination(self, field1: str, field2: str) -> bool:
        field1_lower = field1.lower().strip()
        field2_lower = field2.lower().strip()
        return (field1_lower, field2_lower) in self._invalid_combinations or (field2_lower, field1_lower) in self._invalid_combinations

    def detect_relationships(self, jobs: List[Job], strategies: List[str]=None, min_confidence: float=0.6) -> List[RelationshipCandidate]:
        if strategies is None:
            strategies = ['canonical', 'similarity']
        min_confidence = max(0.6, min_confidence)
        logger.info('Starting relationship detection', job_count=len(jobs), strategies=strategies, min_confidence=min_confidence, effective_min_confidence=min_confidence)
        
        logger.info('Phase 1: Field profiling - Extracting comprehensive field metadata', job_count=len(jobs))
        ingestion_manager = IngestionManager()
        field_profiles = self.field_profiler.profile_fields_from_jobs(jobs, ingestion_manager)
        self.field_profiles_cache = field_profiles
        logger.info('Phase 1: Field profiling completed', jobs_profiled=len(field_profiles), total_fields=sum(len(profiles) for profiles in field_profiles.values()))
        
        logger.info('Phase 2: Embedding generation - Generating semantic embeddings for fields', jobs_count=len(field_profiles))
        field_embeddings = self.embedding_generator.generate_field_embeddings(field_profiles)
        self.field_embeddings_cache = field_embeddings
        logger.info('Phase 2: Embedding generation completed', jobs_embedded=len(field_embeddings), total_fields=sum(len(embeddings) for embeddings in field_embeddings.values()))
        
        logger.info('Phase 3: Comprehensive similarity calculation - Calculating multi-dimensional similarity scores', jobs_count=len(field_profiles))
        comprehensive_candidates = self.detect_comprehensive_relationships(jobs, field_profiles, field_embeddings, min_confidence)
        logger.info('Phase 3: Comprehensive similarity calculation completed', candidates_found=len(comprehensive_candidates))
        
        all_candidates = []
        all_candidates.extend(comprehensive_candidates)
        if 'canonical' in strategies:
            canonical_candidates = self.detect_canonical_relationships(jobs)
            all_candidates.extend(canonical_candidates)
            logger.info('Canonical detection completed', candidates_found=len(canonical_candidates))
        if 'similarity' in strategies:
            similarity_candidates = self.detect_similarity_relationships(jobs, min_confidence)
            all_candidates.extend(similarity_candidates)
            logger.info('Similarity detection completed', candidates_found=len(similarity_candidates))
        if 'data_overlap' in strategies:
            data_overlap_candidates = self.detect_data_overlap_relationships(jobs, min_confidence)
            all_candidates.extend(data_overlap_candidates)
            logger.info('Data overlap detection completed', candidates_found=len(data_overlap_candidates))
        if 'foreign_key' in strategies:
            foreign_key_candidates = self.detect_foreign_key_patterns(jobs)
            all_candidates.extend(foreign_key_candidates)
            logger.info('Foreign key pattern detection completed', candidates_found=len(foreign_key_candidates))
        unique_candidates = self._deduplicate_candidates(all_candidates)
        logger.info('Candidates deduplicated', before_dedup=len(all_candidates), after_dedup=len(unique_candidates))
        
        filtered_candidates = []
        for candidate in unique_candidates:
            if candidate.confidence < min_confidence:
                logger.debug('Candidate filtered: below min confidence', field1=candidate.source_field, field2=candidate.target_field, confidence=candidate.confidence, min_confidence=min_confidence)
                continue
            if self._is_invalid_combination(candidate.source_field, candidate.target_field):
                logger.debug('Candidate filtered: invalid combination', field1=candidate.source_field, field2=candidate.target_field)
                continue
            filtered_candidates.append(candidate)
        logger.info('Candidates filtered', before_filter=len(unique_candidates), after_filter=len(filtered_candidates), min_confidence=min_confidence)
        
        logger.info('Phase 4: Candidate aggregation - Aggregating and scoring consensus', candidates_count=len(filtered_candidates))
        aggregated_candidates = self.candidate_aggregator.aggregate_candidates(filtered_candidates)
        logger.info('Phase 4: Candidate aggregation completed', aggregated_count=len(aggregated_candidates))
        
        logger.info('Phase 5: Relationship validation - Validating and refining relationships', candidates_count=len(aggregated_candidates))
        validated_candidates = self.relationship_validator.validate_and_refine(aggregated_candidates)
        logger.info('Phase 5: Relationship validation completed', validated_count=len(validated_candidates))
        
        logger.info('Phase 6: Final ranking - Ranking and finalizing output', candidates_count=len(validated_candidates))
        final_candidates = self.relationship_ranker.rank_and_finalize(validated_candidates)
        logger.info('Phase 6: Final ranking completed', final_count=len(final_candidates))
        if strategies and 'llm_classification' in strategies:
            try:
                final_candidates = self._enhance_with_llm_classification(final_candidates, jobs)
                logger.info('LLM classification enhancement completed')
            except Exception as e:
                logger.warning('LLM classification failed, using original candidates', error=str(e))
        
        logger.info('=== RELATIONSHIP DETECTION SUMMARY ===', total_candidates=len(final_candidates), strategies_used=strategies, min_confidence=min_confidence)
        by_type = {}
        by_strategy = {}
        by_grade = {}
        for candidate in final_candidates:
            rel_type = candidate.relationship_type.value
            strategy = candidate.match_strategy.value
            evidence = candidate.evidence or {}
            grade = evidence.get('quality_grade', 'N/A')
            by_type[rel_type] = by_type.get(rel_type, 0) + 1
            by_strategy[strategy] = by_strategy.get(strategy, 0) + 1
            by_grade[grade] = by_grade.get(grade, 0) + 1
        logger.info('Relationship candidates by type', by_type=by_type)
        logger.info('Relationship candidates by strategy', by_strategy=by_strategy)
        logger.info('Relationship candidates by quality grade', by_grade=by_grade)
        for idx, candidate in enumerate(final_candidates[:20], 1):
            evidence = candidate.evidence or {}
            logger.info(f'[FINAL CANDIDATE #{idx}]', 
                       source_file_id=candidate.source_file_id, 
                       source_field=candidate.source_field, 
                       source_filename=candidate.source_filename, 
                       target_file_id=candidate.target_file_id, 
                       target_field=candidate.target_field, 
                       target_filename=candidate.target_filename, 
                       relationship_type=candidate.relationship_type.value, 
                       confidence=candidate.confidence,
                       final_score=evidence.get('final_score', candidate.confidence),
                       quality_grade=evidence.get('quality_grade', 'N/A'),
                       rank=evidence.get('rank', idx),
                       match_strategy=candidate.match_strategy.value, 
                       evidence_keys=list(candidate.evidence.keys()) if candidate.evidence else [])
        return final_candidates

    def detect_canonical_relationships(self, jobs: List[Job]) -> List[RelationshipCandidate]:
        logger.info('Detecting canonical field relationships', job_count=len(jobs))
        canonical_map: Dict[str, List[Tuple[int, str, str]]] = {}
        for job in jobs:
            schema = job.job_metadata.get('schema_detection', {})
            fields = schema.get('fields', [])
            for field in fields:
                canonical = field.get('canonical_field')
                source_field = field.get('source_field')
                confidence = field.get('confidence', 0.7)
                if canonical and source_field and confidence >= 0.8:
                    canonical_map.setdefault(canonical, []).append((job.id, source_field, job.filename, confidence))
        relationships = []
        for canonical, field_list in canonical_map.items():
            if len(field_list) > 1:
                for i, (file1_id, field1, filename1, conf1) in enumerate(field_list):
                    for file2_id, field2, filename2, conf2 in field_list[i + 1:]:
                        if file1_id == file2_id:
                            continue
                        if self._is_invalid_combination(field1, field2):
                            logger.debug('Canonical relationship rejected: invalid field combination', field1=field1, field2=field2, canonical=canonical)
                            continue
                        semantic_score = self._semantic_similarity(field1, field2)
                        if semantic_score is not None:
                            if semantic_score >= 0.65:
                                combined_confidence = min(0.9, (conf1 + conf2) / 2 * 0.6 + semantic_score * 0.4)
                                relationships.append(RelationshipCandidate(source_file_id=file1_id, source_field=field1, source_filename=filename1, target_file_id=file2_id, target_field=field2, target_filename=filename2, relationship_type=RelationshipType.EQUIVALENCE, confidence=combined_confidence, match_strategy=MatchStrategy.CANONICAL, evidence={'canonical_field': canonical, 'canonical_confidence_source': conf1, 'canonical_confidence_target': conf2, 'semantic_score': semantic_score, 'reason': 'Both fields map to the same canonical field with semantic validation'}, sample_matches=[]))
                                logger.debug('Canonical relationship validated with semantics', field1=field1, field2=field2, canonical=canonical, semantic_score=semantic_score, combined_confidence=combined_confidence)
                            else:
                                logger.debug('Canonical relationship rejected due to low semantic similarity', field1=field1, field2=field2, canonical=canonical, semantic_score=semantic_score, threshold=0.65)
                        else:
                            if conf1 >= 0.9 and conf2 >= 0.9:
                                combined_confidence = min(0.85, (conf1 + conf2) / 2)
                                relationships.append(RelationshipCandidate(source_file_id=file1_id, source_field=field1, source_filename=filename1, target_file_id=file2_id, target_field=field2, target_filename=filename2, relationship_type=RelationshipType.EQUIVALENCE, confidence=combined_confidence, match_strategy=MatchStrategy.CANONICAL, evidence={'canonical_field': canonical, 'canonical_confidence_source': conf1, 'canonical_confidence_target': conf2, 'reason': 'Both fields map to the same canonical field with high confidence (semantic validation unavailable)'}, sample_matches=[]))
                            else:
                                logger.debug('Canonical relationship rejected due to low confidence scores', field1=field1, field2=field2, canonical=canonical, conf1=conf1, conf2=conf2)
        logger.info('Canonical relationships detected', canonical_fields_with_matches=len([k for k, v in canonical_map.items() if len(v) > 1]), relationships_found=len(relationships))
        return relationships

    def detect_comprehensive_relationships(
        self,
        jobs: List[Job],
        field_profiles: Dict[int, Dict[str, Dict]],
        field_embeddings: Dict[int, Dict[str, Dict]],
        min_confidence: float = 0.6
    ) -> List[RelationshipCandidate]:
        logger.info('Comprehensive relationship detection: Starting multi-dimensional similarity analysis', job_count=len(jobs), min_confidence=min_confidence)
        relationships = []
        ingestion_manager = IngestionManager()
        
        job_ids = list(field_profiles.keys())
        file_data_cache = {}
        
        for i, job1_id in enumerate(job_ids):
            for job2_id in job_ids[i + 1:]:
                profiles1 = field_profiles.get(job1_id, {})
                profiles2 = field_profiles.get(job2_id, {})
                embeddings1 = field_embeddings.get(job1_id, {})
                embeddings2 = field_embeddings.get(job2_id, {})
                
                if not profiles1 or not profiles2:
                    continue
                
                job1 = next((j for j in jobs if j.id == job1_id), None)
                job2 = next((j for j in jobs if j.id == job2_id), None)
                
                if not job1 or not job2:
                    continue
                
                df1 = self._load_dataframe(job1, ingestion_manager, file_data_cache)
                df2 = self._load_dataframe(job2, ingestion_manager, file_data_cache)
                
                for field1_name, profile1 in profiles1.items():
                    for field2_name, profile2 in profiles2.items():
                        if self._is_invalid_combination(field1_name, field2_name):
                            continue
                        
                        embeddings1_field = embeddings1.get(field1_name, {})
                        embeddings2_field = embeddings2.get(field2_name, {})
                        
                        field1_data = df1[field1_name].dropna().tolist() if df1 is not None and field1_name in df1.columns else None
                        field2_data = df2[field2_name].dropna().tolist() if df2 is not None and field2_name in df2.columns else None
                        
                        similarity_scores = self.similarity_calculator.calculate_comprehensive_similarity(
                            field1_profile=profile1,
                            field1_embeddings=embeddings1_field,
                            field2_profile=profile2,
                            field2_embeddings=embeddings2_field,
                            field1_data=field1_data,
                            field2_data=field2_data
                        )
                        
                        ensemble_confidence = similarity_scores.get('ensemble_confidence', 0.0)
                        
                        if ensemble_confidence >= min_confidence:
                            relationship_type_str = similarity_scores.get('relationship_type', 'potential')
                            try:
                                relationship_type = RelationshipType(relationship_type_str)
                            except ValueError:
                                relationship_type = RelationshipType.EQUIVALENCE
                            
                            match_strategy = MatchStrategy.HYBRID
                            
                            evidence = {
                                'semantic_name_similarity': similarity_scores.get('semantic_name', 0.0),
                                'value_semantic_similarity': similarity_scores.get('value_semantic', 0.0),
                                'data_overlap': similarity_scores.get('data_overlap', {}),
                                'statistical_compatibility': similarity_scores.get('statistical_compatibility', 0.0),
                                'pattern_matching': similarity_scores.get('pattern_matching', 0.0),
                                'ensemble_confidence': ensemble_confidence
                            }
                            
                            candidate = RelationshipCandidate(
                                source_file_id=job1_id,
                                source_field=field1_name,
                                source_filename=job1.filename,
                                target_file_id=job2_id,
                                target_field=field2_name,
                                target_filename=job2.filename,
                                relationship_type=relationship_type,
                                confidence=ensemble_confidence,
                                match_strategy=match_strategy,
                                evidence=evidence,
                                sample_matches=[]
                            )
                            
                            relationships.append(candidate)
                            logger.debug('Comprehensive relationship candidate created', 
                                       source_field=field1_name, 
                                       target_field=field2_name,
                                       confidence=ensemble_confidence,
                                       relationship_type=relationship_type_str)
        
        logger.info('Comprehensive relationship detection completed', relationships_found=len(relationships), min_confidence=min_confidence)
        return relationships

    def _load_dataframe(self, job: Job, ingestion_manager: IngestionManager, cache: Dict[int, pd.DataFrame]) -> pd.DataFrame | None:
        if job.id in cache:
            return cache[job.id]
        
        try:
            file_path = settings.UPLOAD_DIR / job.filename
            if not file_path.exists():
                return None
            
            ingestion_result = ingestion_manager.ingest_file(file_path)
            df = ingestion_result.get('data')
            if df is not None and not df.empty:
                cache[job.id] = df
                return df
        except Exception as e:
            logger.warning('Failed to load dataframe for comprehensive detection', job_id=job.id, error=str(e))
        
        return None

    def detect_similarity_relationships(self, jobs: List[Job], min_confidence: float=0.6) -> List[RelationshipCandidate]:
        logger.info('Detecting similarity-based relationships', job_count=len(jobs), min_confidence=min_confidence)
        all_fields = []
        for job in jobs:
            schema = job.job_metadata.get('schema_detection', {})
            fields = schema.get('fields', [])
            for field in fields:
                source_field = field.get('source_field')
                if source_field:
                    all_fields.append({'job_id': job.id, 'field': source_field, 'filename': job.filename})
        logger.info('Fields collected for similarity comparison', total_fields=len(all_fields), fields=[f['field'] for f in all_fields[:10]])
        relationships = []
        total_comparisons = 0
        for i, field1 in enumerate(all_fields):
            for field2 in all_fields[i + 1:]:
                if field1['job_id'] == field2['job_id']:
                    continue
                total_comparisons += 1
                logger.debug('Comparing fields for similarity', field1=field1['field'], field1_file=field1['filename'], field2=field2['field'], field2_file=field2['filename'])
                fuzzy_score = self._fuzzy_match(field1['field'], field2['field'])
                logger.debug('Fuzzy match score calculated', field1=field1['field'], field2=field2['field'], fuzzy_score=fuzzy_score)
                semantic_score = self._semantic_similarity(field1['field'], field2['field'])
                if semantic_score is not None:
                    combined_score = fuzzy_score * 0.4 + semantic_score * 0.6
                    method = 'hybrid'
                else:
                    combined_score = fuzzy_score
                    method = 'fuzzy_only'
                logger.info('Field similarity comparison result', field1=field1['field'], field1_file=field1['filename'], field2=field2['field'], field2_file=field2['filename'], fuzzy_score=fuzzy_score, semantic_score=semantic_score, combined_score=combined_score, method=method, meets_threshold=combined_score >= min_confidence, min_confidence=min_confidence)
                if self._is_invalid_combination(field1['field'], field2['field']):
                    logger.debug('Relationship rejected: invalid field combination', field1=field1['field'], field2=field2['field'])
                elif combined_score >= min_confidence:
                    if semantic_score is not None:
                        if semantic_score >= 0.55:
                            candidate = RelationshipCandidate(source_file_id=field1['job_id'], source_field=field1['field'], source_filename=field1['filename'], target_file_id=field2['job_id'], target_field=field2['field'], target_filename=field2['filename'], relationship_type=RelationshipType.EQUIVALENCE, confidence=combined_score, match_strategy=MatchStrategy.HYBRID, evidence={'fuzzy_score': fuzzy_score, 'semantic_score': semantic_score, 'combined_score': combined_score, 'method': method}, sample_matches=[])
                            relationships.append(candidate)
                            logger.info('Relationship candidate created via similarity', source_field=field1['field'], target_field=field2['field'], confidence=combined_score, match_strategy='HYBRID', semantic_score=semantic_score)
                        else:
                            logger.debug('Relationship rejected: semantic score too low', field1=field1['field'], field2=field2['field'], semantic_score=semantic_score, threshold=0.55)
                    elif fuzzy_score >= 0.8:
                        candidate = RelationshipCandidate(source_file_id=field1['job_id'], source_field=field1['field'], source_filename=field1['filename'], target_file_id=field2['job_id'], target_field=field2['field'], target_filename=field2['filename'], relationship_type=RelationshipType.EQUIVALENCE, confidence=combined_score, match_strategy=MatchStrategy.FUZZY_ONLY, evidence={'fuzzy_score': fuzzy_score, 'semantic_score': 'unavailable', 'combined_score': combined_score, 'method': method}, sample_matches=[])
                        relationships.append(candidate)
                        logger.info('Relationship candidate created via fuzzy matching only', source_field=field1['field'], target_field=field2['field'], confidence=combined_score, match_strategy='FUZZY_ONLY', fuzzy_score=fuzzy_score)
                    else:
                        logger.debug('Relationship rejected: fuzzy score too low for fuzzy-only match', field1=field1['field'], field2=field2['field'], fuzzy_score=fuzzy_score, threshold=0.8)
        logger.info('Similarity relationships detected', relationships_found=len(relationships), total_comparisons=total_comparisons, min_confidence=min_confidence)
        for idx, rel in enumerate(relationships[:10], 1):
            logger.info(f'[RELATIONSHIP CANDIDATE #{idx}]', source_file_id=rel.source_file_id, source_field=rel.source_field, source_filename=rel.source_filename, target_file_id=rel.target_file_id, target_field=rel.target_field, target_filename=rel.target_filename, confidence=rel.confidence, match_strategy=rel.match_strategy.value, evidence=rel.evidence)
        return relationships

    def _fuzzy_match(self, str1: str, str2: str) -> float:
        s1 = str1.lower().strip()
        s2 = str2.lower().strip()
        similarity = SequenceMatcher(None, s1, s2).ratio()
        return similarity

    def _semantic_similarity(self, str1: str, str2: str) -> float | None:
        logger.debug('Calculating semantic similarity', field1=str1, field2=str2)
        if self.embedding_service is None:
            try:
                logger.info('Initializing embedding service for relationship detection')
                self.embedding_service = EmbeddingService()
                logger.info('Embedding service initialized successfully')
            except Exception as e:
                logger.warning('Failed to initialize embedding service, using fuzzy matching only', error=str(e))
                return None
        try:
            logger.debug('Generating embeddings for field comparison', field1=str1, field2=str2, embedding_model=settings.EMBEDDING_MODEL)
            embeddings = self.embedding_service.generate_embeddings([str1, str2])
            if len(embeddings) != 2:
                logger.warning('Unexpected embedding count', expected=2, actual=len(embeddings), field1=str1, field2=str2)
                return None
            import numpy as np
            vec1 = np.array(embeddings[0])
            vec2 = np.array(embeddings[1])
            logger.debug('Embeddings generated', field1=str1, field2=str2, vec1_shape=vec1.shape, vec2_shape=vec2.shape, vec1_norm=np.linalg.norm(vec1), vec2_norm=np.linalg.norm(vec2))
            dot_product = np.dot(vec1, vec2)
            norm_product = np.linalg.norm(vec1) * np.linalg.norm(vec2)
            similarity = dot_product / norm_product if norm_product > 0 else 0.0
            normalized = (similarity + 1) / 2
            final_score = max(0.0, min(1.0, normalized))
            logger.info('Semantic similarity calculated', field1=str1, field2=str2, raw_similarity=float(similarity), normalized_similarity=float(final_score), dot_product=float(dot_product), norm_product=float(norm_product))
            return final_score
        except Exception as e:
            logger.warning('Semantic similarity calculation failed', error=str(e), field1=str1, field2=str2, exc_info=True)
            return None

    def _deduplicate_candidates(self, candidates: List[RelationshipCandidate]) -> List[RelationshipCandidate]:
        unique_map: Dict[Tuple[int, str, int, str], RelationshipCandidate] = {}
        for candidate in candidates:
            key = (candidate.source_file_id, candidate.source_field, candidate.target_file_id, candidate.target_field)
            reverse_key = (candidate.target_file_id, candidate.target_field, candidate.source_file_id, candidate.source_field)
            if key in unique_map:
                if candidate.confidence > unique_map[key].confidence:
                    unique_map[key] = candidate
            elif reverse_key in unique_map:
                if candidate.confidence > unique_map[reverse_key].confidence:
                    unique_map[reverse_key] = candidate
            else:
                unique_map[key] = candidate
        return list(unique_map.values())

    def detect_data_overlap_relationships(self, jobs: List[Job], min_confidence: float=0.3) -> List[RelationshipCandidate]:
        logger.info('Detecting data overlap relationships', job_count=len(jobs), min_confidence=min_confidence)
        relationships = []
        file_data = {}
        ingestion_manager = IngestionManager()
        for job in jobs:
            try:
                file_path = settings.UPLOAD_DIR / job.filename
                if not file_path.exists():
                    logger.warning('File not found for data overlap detection', job_id=job.id, filename=job.filename, file_path=str(file_path))
                    continue
                ingestion_result = ingestion_manager.ingest_file(file_path)
                df = ingestion_result.get('data')
                if df is not None and (not df.empty):
                    file_data[job.id] = {'df': df, 'filename': job.filename}
                    logger.debug('File data loaded for overlap detection', job_id=job.id, rows=len(df), columns=list(df.columns))
                else:
                    logger.warning('No data loaded for job', job_id=job.id, filename=job.filename)
            except Exception as e:
                logger.warning('Failed to load file data for overlap detection', job_id=job.id, filename=job.filename, error=str(e))
                continue
        if len(file_data) < 2:
            logger.info('Not enough files with data for overlap detection', files_loaded=len(file_data))
            return relationships
        file_ids = list(file_data.keys())
        for i, job1_id in enumerate(file_ids):
            for job2_id in file_ids[i + 1:]:
                data1 = file_data[job1_id]
                data2 = file_data[job2_id]
                df1 = data1['df']
                df2 = data2['df']
                for col1 in df1.columns:
                    for col2 in df2.columns:
                        try:
                            values1 = set(df1[col1].dropna().astype(str).str.strip().unique())
                            values2 = set(df2[col2].dropna().astype(str).str.strip().unique())
                            if len(values1) == 0 or len(values2) == 0:
                                continue
                            overlap = len(values1 & values2)
                            total_unique = max(len(values1), len(values2))
                            overlap_ratio = overlap / total_unique if total_unique > 0 else 0.0
                            union = len(values1 | values2)
                            jaccard = overlap / union if union > 0 else 0.0
                            confidence = max(overlap_ratio, jaccard)
                            if confidence >= min_confidence:
                                rel_type = RelationshipType.EQUIVALENCE
                                if overlap_ratio > 0.8 and len(values1) > len(values2) * 1.5:
                                    rel_type = RelationshipType.FOREIGN_KEY
                                elif overlap_ratio > 0.8 and len(values2) > len(values1) * 1.5:
                                    rel_type = RelationshipType.FOREIGN_KEY
                                    job1_id, job2_id = (job2_id, job1_id)
                                    col1, col2 = (col2, col1)
                                    data1, data2 = (data2, data1)
                                sample_matches = list(values1 & values2)[:5]
                                relationships.append(RelationshipCandidate(source_file_id=job1_id, source_field=col1, source_filename=data1['filename'], target_file_id=job2_id, target_field=col2, target_filename=data2['filename'], relationship_type=rel_type, confidence=min(1.0, confidence), match_strategy=MatchStrategy.DATA_OVERLAP, evidence={'overlap_count': overlap, 'overlap_ratio': overlap_ratio, 'jaccard_similarity': jaccard, 'source_unique_count': len(values1), 'target_unique_count': len(values2), 'total_unique': total_unique}, sample_matches=[{'value': val} for val in sample_matches]))
                        except Exception as e:
                            logger.warning('Error comparing columns for overlap', job1_id=job1_id, job2_id=job2_id, col1=col1, col2=col2, error=str(e))
                            continue
        logger.info('Data overlap relationships detected', relationships_found=len(relationships))
        return relationships

    def detect_foreign_key_patterns(self, jobs: List[Job]) -> List[RelationshipCandidate]:
        logger.info('Detecting foreign key patterns', job_count=len(jobs))
        relationships = []
        file_fields = {}
        for job in jobs:
            schema = job.job_metadata.get('schema_detection', {})
            fields = schema.get('fields', [])
            field_names = []
            for field in fields:
                source_field = field.get('source_field')
                if source_field:
                    field_names.append(source_field)
            file_fields[job.id] = {'fields': field_names, 'filename': job.filename, 'filename_lower': job.filename.lower()}
        for job1_id, file1 in file_fields.items():
            for field1 in file1['fields']:
                if field1.endswith('_id') and field1 != 'id':
                    entity_name = field1[:-3]
                    for job2_id, file2 in file_fields.items():
                        if job1_id == job2_id:
                            continue
                        if 'id' in file2['fields']:
                            filename_lower = file2['filename_lower']
                            entity_plural = entity_name + 's'
                            entity_singular = entity_name
                            matches_pattern = entity_singular in filename_lower or entity_plural in filename_lower or filename_lower.startswith(entity_singular) or filename_lower.startswith(entity_plural)
                            if matches_pattern:
                                relationships.append(RelationshipCandidate(source_file_id=job1_id, source_field=field1, source_filename=file1['filename'], target_file_id=job2_id, target_field='id', target_filename=file2['filename'], relationship_type=RelationshipType.FOREIGN_KEY, confidence=0.75, match_strategy=MatchStrategy.EXACT, evidence={'pattern': f'{entity_name}_id → id', 'entity_name': entity_name, 'reason': f"Field '{field1}' matches pattern '{entity_name}_id' and target file '{file2['filename']}' contains 'id' field"}, sample_matches=[]))
        logger.info('Foreign key pattern relationships detected', relationships_found=len(relationships))
        return relationships

    def _enhance_with_llm_classification(self, candidates: List[RelationshipCandidate], jobs: List[Job]) -> List[RelationshipCandidate]:
        if not candidates:
            return candidates
        if self.llm_client is None:
            try:
                self.llm_client = GroqClient()
            except Exception as e:
                logger.warning('Failed to initialize LLM client for classification', error=str(e))
                return candidates
        job_context = {}
        for job in jobs:
            schema = job.job_metadata.get('schema_detection', {})
            fields = schema.get('fields', [])
            job_context[job.id] = {'filename': job.filename, 'fields': [f.get('source_field') for f in fields if f.get('source_field')]}
        enhanced_candidates = []
        batch_size = 5
        for i in range(0, len(candidates), batch_size):
            batch = candidates[i:i + batch_size]
            for candidate in batch:
                try:
                    source_context = job_context.get(candidate.source_file_id, {})
                    target_context = job_context.get(candidate.target_file_id, {})
                    safe_evidence = {}
                    for k, v in candidate.evidence.items():
                        if k == 'sample_matches':
                            continue
                        if isinstance(v, list) and any((isinstance(item, dict) and 'value' in item for item in v)):
                            continue
                        if isinstance(v, (int, float, bool)) or (isinstance(v, str) and len(v) < 100):
                            safe_evidence[k] = v
                    prompt = f'Analyze this relationship between two data fields:\n\nSource Field: "{candidate.source_field}" in file "{candidate.source_filename}"\nTarget Field: "{candidate.target_field}" in file "{candidate.target_filename}"\n\nCurrent Classification: {candidate.relationship_type.value}\nCurrent Confidence: {candidate.confidence:.2f}\nMatch Strategy: {candidate.match_strategy.value}\n\nEvidence: {safe_evidence}\n\nAvailable relationship types:\n- equivalence: Same entity/concept, different names (e.g., "customer_id" ↔ "client_id")\n- foreign_key: Reference relationship (e.g., "order_id" → "orders.id")\n- hierarchical: Parent-child relationship (e.g., "category" → "subcategory")\n- enrichment: Complementary data (e.g., "product_id" → "product_details")\n\nAnalyze this relationship and provide:\n1. Most appropriate relationship type\n2. Refined confidence score (0.0-1.0)\n3. Brief explanation (1-2 sentences)\n\nRespond in JSON format:\n{{\n    "relationship_type": "equivalence|foreign_key|hierarchical|enrichment",\n    "confidence": 0.85,\n    "explanation": "Brief explanation of why this relationship type is appropriate"\n}}'
                    response = self.llm_client.generate(prompt, temperature=0.3)
                    import json
                    import re
                    json_match = re.search('\\{[^}]+\\}', response, re.DOTALL)
                    if json_match:
                        llm_result = json.loads(json_match.group())
                        new_type = llm_result.get('relationship_type', candidate.relationship_type.value)
                        try:
                            candidate.relationship_type = RelationshipType(new_type)
                        except ValueError:
                            pass
                        llm_confidence = float(llm_result.get('confidence', candidate.confidence))
                        candidate.confidence = (candidate.confidence + llm_confidence) / 2
                        candidate.evidence['llm_explanation'] = llm_result.get('explanation', '')
                        candidate.evidence['llm_classified'] = True
                except Exception as e:
                    logger.warning('LLM classification failed for candidate', candidate_id=f'{candidate.source_file_id}_{candidate.source_field}', error=str(e))
                enhanced_candidates.append(candidate)
        return enhanced_candidates