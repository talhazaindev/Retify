import hashlib
from typing import Any, Dict, List, Optional
import numpy as np
from app.core.logging import get_logger
from app.services.llm.embeddings import EmbeddingService

logger = get_logger(__name__)


class EmbeddingGenerator:

    def __init__(self):
        self.embedding_service = None
        self.embedding_cache = {}
        self.batch_size = 32

    def _get_embedding_service(self) -> EmbeddingService:
        if self.embedding_service is None:
            try:
                self.embedding_service = EmbeddingService()
                self.embedding_service.preload_model()
                logger.info('Embedding service initialized for relationship detection')
            except Exception as e:
                logger.warning('Failed to initialize embedding service', error=str(e))
                raise
        return self.embedding_service

    def generate_field_embeddings(self, field_profiles: Dict[int, Dict[str, Dict[str, Any]]]) -> Dict[int, Dict[str, Dict[str, Any]]]:
        logger.info('Embedding generation: Starting field embedding generation', jobs_count=len(field_profiles))
        
        try:
            embedding_service = self._get_embedding_service()
        except Exception as e:
            logger.error('Embedding generation: Failed to initialize embedding service', error=str(e))
            return {}
        
        embedded_profiles = {}
        
        for job_id, fields in field_profiles.items():
            try:
                job_embeddings = {}
                for field_name, profile in fields.items():
                    try:
                        field_embeddings = self._generate_field_embeddings(field_name, profile, embedding_service)
                        job_embeddings[field_name] = field_embeddings
                    except Exception as e:
                        logger.warning('Embedding generation: Failed to generate embeddings for field', job_id=job_id, field=field_name, error=str(e))
                        continue
                
                embedded_profiles[job_id] = job_embeddings
                logger.info('Embedding generation: Completed for job', job_id=job_id, fields_embedded=len(job_embeddings))
            except Exception as e:
                logger.warning('Embedding generation: Failed to process job', job_id=job_id, error=str(e))
                continue
        
        logger.info('Embedding generation: Completed for all jobs', jobs_embedded=len(embedded_profiles), total_fields=sum(len(fields) for fields in embedded_profiles.values()))
        return embedded_profiles

    def _generate_field_embeddings(self, field_name: str, profile: Dict[str, Any], embedding_service: EmbeddingService) -> Dict[str, Any]:
        embeddings = {
            'field_name_embedding': None,
            'value_sample_embedding': None,
            'context_embedding': None,
            'combined_embedding': None
        }
        
        field_name_emb = self._generate_field_name_embedding(field_name, embedding_service)
        embeddings['field_name_embedding'] = field_name_emb
        
        sample_values = profile.get('sample_values', [])
        if sample_values:
            value_emb = self._generate_value_sample_embedding(sample_values, embedding_service)
            embeddings['value_sample_embedding'] = value_emb
        
        context = profile.get('context', {})
        if context:
            context_emb = self._generate_context_embedding(field_name, context, embedding_service)
            embeddings['context_embedding'] = context_emb
        
        combined_emb = self._generate_combined_embedding(embeddings)
        embeddings['combined_embedding'] = combined_emb
        
        return embeddings

    def _generate_field_name_embedding(self, field_name: str, embedding_service: EmbeddingService) -> Optional[List[float]]:
        cache_key = f"field_name:{field_name.lower().strip()}"
        
        if cache_key in self.embedding_cache:
            return self.embedding_cache[cache_key]
        
        try:
            normalized_name = self._normalize_field_name(field_name)
            embedding = embedding_service.generate_embedding(normalized_name)
            self.embedding_cache[cache_key] = embedding
            return embedding
        except Exception as e:
            logger.warning('Embedding generation: Failed to generate field name embedding', field=field_name, error=str(e))
            return None

    def _generate_value_sample_embedding(self, sample_values: List[str], embedding_service: EmbeddingService) -> Optional[List[float]]:
        if not sample_values:
            return None
        
        cache_key = self._generate_value_cache_key(sample_values)
        
        if cache_key in self.embedding_cache:
            return self.embedding_cache[cache_key]
        
        try:
            sample_text = self._prepare_value_sample_text(sample_values)
            embedding = embedding_service.generate_embedding(sample_text)
            self.embedding_cache[cache_key] = embedding
            return embedding
        except Exception as e:
            logger.warning('Embedding generation: Failed to generate value sample embedding', sample_count=len(sample_values), error=str(e))
            return None

    def _generate_context_embedding(self, field_name: str, context: Dict[str, Any], embedding_service: EmbeddingService) -> Optional[List[float]]:
        surrounding_columns = context.get('surrounding_columns', [])
        if not surrounding_columns:
            return None
        
        cache_key = self._generate_context_cache_key(field_name, surrounding_columns)
        
        if cache_key in self.embedding_cache:
            return self.embedding_cache[cache_key]
        
        try:
            context_text = self._prepare_context_text(field_name, context)
            embedding = embedding_service.generate_embedding(context_text)
            self.embedding_cache[cache_key] = embedding
            return embedding
        except Exception as e:
            logger.warning('Embedding generation: Failed to generate context embedding', field=field_name, error=str(e))
            return None

    def _generate_combined_embedding(self, embeddings: Dict[str, Optional[List[float]]]) -> Optional[List[float]]:
        available_embeddings = [emb for emb in [embeddings.get('field_name_embedding'), embeddings.get('value_sample_embedding'), embeddings.get('context_embedding')] if emb is not None]
        
        if not available_embeddings:
            return None
        
        if len(available_embeddings) == 1:
            return available_embeddings[0]
        
        try:
            embeddings_array = np.array(available_embeddings)
            combined = np.mean(embeddings_array, axis=0)
            combined_normalized = combined / (np.linalg.norm(combined) + 1e-10)
            return combined_normalized.tolist()
        except Exception as e:
            logger.warning('Embedding generation: Failed to combine embeddings', error=str(e))
            return available_embeddings[0]

    def _normalize_field_name(self, field_name: str) -> str:
        normalized = field_name.lower().strip()
        normalized = normalized.replace('_', ' ').replace('-', ' ').replace('|', ' ')
        normalized = ' '.join(normalized.split())
        return normalized

    def _prepare_value_sample_text(self, sample_values: List[str]) -> str:
        unique_samples = list(set(sample_values))[:50]
        sample_text = ' '.join(str(val) for val in unique_samples)
        if len(sample_text) > 500:
            sample_text = sample_text[:500]
        return sample_text

    def _prepare_context_text(self, field_name: str, context: Dict[str, Any]) -> str:
        surrounding_columns = context.get('surrounding_columns', [])
        naming_patterns = context.get('naming_patterns', {})
        
        context_parts = [f"field: {field_name}"]
        
        if surrounding_columns:
            context_parts.append(f"surrounding fields: {', '.join(surrounding_columns[:5])}")
        
        pattern_descriptions = []
        if naming_patterns.get('has_id_suffix'):
            pattern_descriptions.append('identifier field')
        if naming_patterns.get('has_date_suffix'):
            pattern_descriptions.append('temporal field')
        if naming_patterns.get('has_amount_suffix'):
            pattern_descriptions.append('monetary field')
        if naming_patterns.get('has_quantity_suffix'):
            pattern_descriptions.append('quantity field')
        
        if pattern_descriptions:
            context_parts.append(f"type: {', '.join(pattern_descriptions)}")
        
        return ' '.join(context_parts)

    def _generate_value_cache_key(self, sample_values: List[str]) -> str:
        sorted_values = sorted(set(sample_values))[:20]
        values_str = '|'.join(str(v) for v in sorted_values)
        cache_hash = hashlib.md5(values_str.encode()).hexdigest()
        return f"value_sample:{cache_hash}"

    def _generate_context_cache_key(self, field_name: str, surrounding_columns: List[str]) -> str:
        context_str = f"{field_name}:{':'.join(sorted(surrounding_columns))}"
        cache_hash = hashlib.md5(context_str.encode()).hexdigest()
        return f"context:{cache_hash}"

    def generate_batch_embeddings(self, texts: List[str], embedding_service: EmbeddingService) -> List[Optional[List[float]]]:
        if not texts:
            return []
        
        embeddings = []
        for i in range(0, len(texts), self.batch_size):
            batch = texts[i:i + self.batch_size]
            try:
                batch_embeddings = embedding_service.generate_embeddings(batch)
                embeddings.extend(batch_embeddings)
            except Exception as e:
                logger.warning('Embedding generation: Batch embedding failed', batch_start=i, batch_size=len(batch), error=str(e))
                embeddings.extend([None] * len(batch))
        
        return embeddings

    def clear_cache(self) -> None:
        self.embedding_cache.clear()
        logger.info('Embedding cache cleared')

    def get_cache_stats(self) -> Dict[str, Any]:
        return {
            'cache_size': len(self.embedding_cache),
            'cache_keys': list(self.embedding_cache.keys())[:10]
        }

