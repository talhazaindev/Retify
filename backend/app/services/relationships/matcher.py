from typing import Any, Dict, List, Tuple
import pandas as pd
from app.core.logging import get_logger
from app.models.job import Job
from app.models.relationship import Relationship, RelationshipType
from app.services.ingestion.manager import IngestionManager
from app.services.llm.embeddings import EmbeddingService
logger = get_logger(__name__)

class EntityMatcher:

    def __init__(self):
        self.ingestion_manager = IngestionManager()
        self.embedding_service = None

    def match_entities_across_files(self, jobs: List[Job], relationships: List[Relationship], entity_field: str=None) -> Dict[str, Any]:
        logger.info('Matching entities across files', job_count=len(jobs), relationship_count=len(relationships), entity_field=entity_field)
        job_data = {}
        for job in jobs:
            try:
                from app.core.config import get_settings
                settings = get_settings()
                file_path = settings.UPLOAD_DIR / job.filename
                if not file_path.exists():
                    continue
                result = self.ingestion_manager.ingest_file(file_path)
                df = result.get('data')
                if df is not None:
                    job_data[job.id] = {'df': df, 'job': job}
            except Exception as e:
                logger.warning('Failed to load data for entity matching', job_id=job.id, error=str(e))
                continue
        if len(job_data) < 2:
            logger.warning('Not enough files loaded for entity matching')
            return {'unified_entities': [], 'matches': []}
        equivalence_rels = [r for r in relationships if r.relationship_type == RelationshipType.EQUIVALENCE]
        foreign_key_rels = [r for r in relationships if r.relationship_type == RelationshipType.FOREIGN_KEY]
        unified_entities = []
        matches = []
        if equivalence_rels:
            unified_entities = self._match_via_equivalence(job_data, equivalence_rels, entity_field)
        if foreign_key_rels:
            fk_matches = self._match_via_foreign_keys(job_data, foreign_key_rels)
            matches.extend(fk_matches)
        logger.info('Entity matching completed', unified_entities_count=len(unified_entities), matches_count=len(matches))
        return {'unified_entities': unified_entities, 'matches': matches, 'job_data_keys': list(job_data.keys())}

    def _match_via_equivalence(self, job_data: Dict[int, Dict], relationships: List[Relationship], entity_field: str=None) -> List[Dict[str, Any]]:
        unified = []
        equivalence_groups = {}
        for rel in relationships:
            key = (rel.source_file_id, rel.source_field, rel.target_file_id, rel.target_field)
            if key not in equivalence_groups:
                equivalence_groups[key] = []
            equivalence_groups[key].append(rel)
        for rel in relationships:
            source_data = job_data.get(rel.source_file_id)
            target_data = job_data.get(rel.target_file_id)
            if not source_data or not target_data:
                continue
            source_df = source_data['df']
            target_df = target_data['df']
            if rel.source_field not in source_df.columns or rel.target_field not in target_df.columns:
                continue
            source_values = set(source_df[rel.source_field].dropna().astype(str).str.strip().unique())
            target_values = set(target_df[rel.target_field].dropna().astype(str).str.strip().unique())
            matches = source_values & target_values
            for match_value in matches:
                source_rows = source_df[source_df[rel.source_field].astype(str).str.strip() == match_value].to_dict('records')
                target_rows = target_df[target_df[rel.target_field].astype(str).str.strip() == match_value].to_dict('records')
                unified.append({'entity_value': match_value, 'source_file_id': rel.source_file_id, 'source_field': rel.source_field, 'source_rows': source_rows[:5], 'target_file_id': rel.target_file_id, 'target_field': rel.target_field, 'target_rows': target_rows[:5], 'match_count': len(source_rows) + len(target_rows)})
        return unified

    def _match_via_foreign_keys(self, job_data: Dict[int, Dict], relationships: List[Relationship]) -> List[Dict[str, Any]]:
        matches = []
        for rel in relationships:
            source_data = job_data.get(rel.source_file_id)
            target_data = job_data.get(rel.target_file_id)
            if not source_data or not target_data:
                continue
            source_df = source_data['df']
            target_df = target_data['df']
            if rel.source_field not in source_df.columns or rel.target_field not in target_df.columns:
                continue
            fk_values = set(source_df[rel.source_field].dropna().astype(str).str.strip().unique())
            target_values = set(target_df[rel.target_field].dropna().astype(str).str.strip().unique())
            matching_values = fk_values & target_values
            missing_values = fk_values - target_values
            matches.append({'relationship_id': rel.id, 'source_file_id': rel.source_file_id, 'target_file_id': rel.target_file_id, 'matching_count': len(matching_values), 'missing_count': len(missing_values), 'integrity_ratio': len(matching_values) / len(fk_values) if len(fk_values) > 0 else 0.0, 'matching_samples': list(matching_values)[:10], 'missing_samples': list(missing_values)[:10]})
        return matches

    def resolve_entity_variations(self, entities: List[str], threshold: float=0.85) -> Dict[str, List[str]]:
        logger.info('Resolving entity variations using embeddings', entity_count=len(entities), threshold=threshold)
        if not entities:
            return {}
        if self.embedding_service is None:
            try:
                logger.info('Initializing embedding service for entity resolution')
                self.embedding_service = EmbeddingService()
                logger.info('Embedding service initialized for entity resolution')
            except Exception as e:
                logger.warning('Failed to initialize embedding service for entity resolution', error=str(e))
                return {entity: [entity] for entity in entities}
        try:
            logger.info('Generating embeddings for entity resolution', entity_count=len(entities), embedding_model='sentence-transformers/all-mpnet-base-v2')
            embeddings = self.embedding_service.generate_embeddings(entities)
            logger.info('Embeddings generated for entity resolution', embedding_count=len(embeddings), expected_count=len(entities))
            groups = {}
            import numpy as np
            for i, entity in enumerate(entities):
                if i >= len(embeddings):
                    logger.warning('Entity index out of range for embeddings', entity=entity, index=i, embedding_count=len(embeddings))
                    continue
                best_match = None
                best_similarity = 0.0
                logger.debug('Finding best match for entity', entity=entity, index=i, existing_groups=len(groups))
                for canonical, group_entities in groups.items():
                    canonical_idx = entities.index(canonical)
                    if canonical_idx < len(embeddings):
                        dot_product = np.dot(embeddings[i], embeddings[canonical_idx])
                        norm_product = np.linalg.norm(embeddings[i]) * np.linalg.norm(embeddings[canonical_idx])
                        similarity = dot_product / norm_product if norm_product > 0 else 0.0
                        similarity = (similarity + 1) / 2
                        logger.debug('Entity similarity comparison', entity=entity, canonical=canonical, similarity=float(similarity), threshold=threshold, meets_threshold=similarity >= threshold)
                        if similarity > best_similarity and similarity >= threshold:
                            best_similarity = similarity
                            best_match = canonical
                if best_match:
                    groups[best_match].append(entity)
                    logger.info('Entity matched to existing group', entity=entity, canonical=best_match, similarity=best_similarity)
                else:
                    groups[entity] = [entity]
                    logger.debug('Entity created new group', entity=entity)
            logger.info('Entity variation resolution completed', total_groups=len(groups), total_entities=len(entities), groups={k: len(v) for k, v in groups.items()})
            return groups
        except Exception as e:
            logger.warning('Entity variation resolution failed, using exact matching', error=str(e), exc_info=True)
            return {entity: [entity] for entity in entities}