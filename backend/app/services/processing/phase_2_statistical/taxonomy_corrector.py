from typing import Dict, List, Any, Set, Optional
import pandas as pd
import numpy as np
from app.core.logging import get_logger
from app.services.llm.embeddings import EmbeddingService

logger = get_logger(__name__)


class TaxonomyCorrector:
    
    def __init__(self):
        self.embedding_service = None
        self.fixes_applied = []
        self.embedding_cache = {}
    
    def correct_taxonomy_issues(
        self,
        job_data: Dict[int, Dict[str, Any]]
    ) -> Dict[int, pd.DataFrame]:
        
        logger.info('Phase 2.2: Starting embedding-based taxonomy correction')
        
        self._initialize_embedding_service()
        
        processed_dfs = {}
        for job_id, data in job_data.items():
            processed_dfs[job_id] = data['dataframe'].copy()
        
        total_corrections = 0
        
        for job_id, df in processed_dfs.items():
            job_metadata = job_data[job_id].get('metadata', {})
            corrections = self._correct_dataframe_taxonomy(df, job_id, job_metadata)
            total_corrections += corrections
        
        logger.info('Taxonomy correction completed',
                   total_corrections=total_corrections,
                   fixes_applied=len(self.fixes_applied))
        
        return processed_dfs
    
    def _initialize_embedding_service(self):
        
        if self.embedding_service is None:
            try:
                self.embedding_service = EmbeddingService()
                self.embedding_service.preload_model()
                logger.info('Embedding service initialized for taxonomy correction',
                           model='sentence-transformers/all-MiniLM-L6-v2')
            except Exception as e:
                logger.error('Failed to initialize embedding service',
                            error=str(e),
                            error_type=type(e).__name__)
                raise
    
    def _correct_dataframe_taxonomy(
        self,
        df: pd.DataFrame,
        job_id: int,
        job_metadata: Dict[str, Any]
    ) -> int:
        
        total_corrections = 0
        
        categorical_columns = self._identify_categorical_columns(df, job_metadata)
        
        logger.info('Categorical columns identified for taxonomy correction',
                   job_id=job_id,
                   categorical_count=len(categorical_columns),
                   columns=categorical_columns)
        
        for column in categorical_columns:
            valid_taxonomy = self._get_valid_taxonomy(column, df, job_metadata)
            
            if not valid_taxonomy or len(valid_taxonomy) == 0:
                logger.info('No valid taxonomy found for column, skipping',
                           column=column)
                continue
            
            invalid_values = self._find_invalid_values(df[column], valid_taxonomy)
            
            if len(invalid_values) == 0:
                logger.info('No invalid values found in column',
                           column=column)
                continue
            
            logger.info('Invalid taxonomy values detected',
                       job_id=job_id,
                       column=column,
                       invalid_count=len(invalid_values),
                       sample_invalid=list(invalid_values)[:5])
            
            corrections = self._correct_invalid_values(
                df, column, job_id, invalid_values, valid_taxonomy
            )
            total_corrections += corrections
        
        return total_corrections
    
    def _identify_categorical_columns(
        self,
        df: pd.DataFrame,
        job_metadata: Dict[str, Any]
    ) -> List[str]:
        
        categorical_columns = []
        
        schema_detection = job_metadata.get('schema_detection', {})
        fields = schema_detection.get('fields', [])
        
        for field in fields:
            field_name = field.get('source_field')
            data_type = field.get('data_type', '')
            
            if 'categorical' in data_type.lower() or 'enum' in data_type.lower():
                if field_name in df.columns:
                    categorical_columns.append(field_name)
        
        for col in df.columns:
            if col in categorical_columns:
                continue
            
            non_null = df[col].dropna()
            
            if len(non_null) == 0:
                continue
            
            if pd.api.types.is_numeric_dtype(df[col]):
                continue
            
            unique_ratio = len(non_null.unique()) / len(non_null)
            
            if unique_ratio < 0.1 and len(non_null.unique()) < 50:
                categorical_columns.append(col)
        
        return categorical_columns
    
    def _get_valid_taxonomy(
        self,
        column: str,
        df: pd.DataFrame,
        job_metadata: Dict[str, Any]
    ) -> Set[str]:
        
        schema_detection = job_metadata.get('schema_detection', {})
        fields = schema_detection.get('fields', [])
        
        for field in fields:
            if field.get('source_field') == column:
                valid_values = field.get('valid_values', [])
                if valid_values:
                    return set(valid_values)
                
                domain = field.get('domain', {})
                if domain and 'allowed_values' in domain:
                    return set(domain['allowed_values'])
        
        value_counts = df[column].value_counts()
        
        threshold = len(df) * 0.01
        
        valid_values = set(value_counts[value_counts >= threshold].index.tolist())
        
        return valid_values
    
    def _find_invalid_values(
        self,
        series: pd.Series,
        valid_taxonomy: Set[str]
    ) -> Set[str]:
        
        unique_values = set(series.dropna().unique())
        
        invalid_values = unique_values - valid_taxonomy
        
        return invalid_values
    
    def _correct_invalid_values(
        self,
        df: pd.DataFrame,
        column: str,
        job_id: int,
        invalid_values: Set[str],
        valid_taxonomy: Set[str]
    ) -> int:
        
        if not self.embedding_service:
            logger.warning('Embedding service not available, skipping taxonomy correction')
            return 0
        
        valid_taxonomy_list = list(valid_taxonomy)
        
        cache_key = f"{column}_{','.join(sorted(valid_taxonomy_list))}"
        
        if cache_key not in self.embedding_cache:
            try:
                valid_embeddings = self.embedding_service.generate_embeddings(valid_taxonomy_list)
                self.embedding_cache[cache_key] = {
                    'values': valid_taxonomy_list,
                    'embeddings': valid_embeddings
                }
                logger.info('Valid taxonomy embeddings generated and cached',
                           column=column,
                           taxonomy_size=len(valid_taxonomy_list))
            except Exception as e:
                logger.error('Failed to generate embeddings for valid taxonomy',
                            column=column,
                            error=str(e))
                return 0
        
        cached_data = self.embedding_cache[cache_key]
        valid_embeddings = cached_data['embeddings']
        
        corrections_count = 0
        
        for invalid_value in invalid_values:
            try:
                invalid_embedding = self.embedding_service.generate_embedding(str(invalid_value))
                
                similarities = self._calculate_cosine_similarities(
                    invalid_embedding,
                    valid_embeddings
                )
                
                best_match_idx = np.argmax(similarities)
                best_similarity = similarities[best_match_idx]
                best_match = valid_taxonomy_list[best_match_idx]
                
                similarity_threshold = 0.75
                
                if best_similarity >= similarity_threshold:
                    mask = df[column] == invalid_value
                    affected_rows = mask.sum()
                    
                    df.loc[mask, column] = best_match
                    corrections_count += affected_rows
                    
                    for idx in df[mask].index:
                        self.fixes_applied.append({
                            'type': 'taxonomy_correction',
                            'method': 'embedding_similarity',
                            'field': column,
                            'file_id': job_id,
                            'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                            'original_value': str(invalid_value),
                            'corrected_value': str(best_match),
                            'similarity_score': float(best_similarity)
                        })
                    
                    logger.info('Taxonomy correction applied via embedding',
                               column=column,
                               invalid_value=str(invalid_value),
                               corrected_to=str(best_match),
                               similarity=f"{best_similarity*100:.1f}%",
                               affected_rows=int(affected_rows))
                else:
                    logger.info('No confident match found for invalid value',
                               column=column,
                               invalid_value=str(invalid_value),
                               best_match=str(best_match),
                               similarity=f"{best_similarity*100:.1f}%",
                               threshold=f"{similarity_threshold*100:.1f}%")
            
            except Exception as e:
                logger.warning('Failed to correct invalid value',
                              column=column,
                              invalid_value=str(invalid_value),
                              error=str(e))
                continue
        
        return corrections_count
    
    def _calculate_cosine_similarities(
        self,
        query_embedding: List[float],
        target_embeddings: List[List[float]]
    ) -> np.ndarray:
        
        query_array = np.array(query_embedding)
        target_array = np.array(target_embeddings)
        
        query_norm = np.linalg.norm(query_array)
        target_norms = np.linalg.norm(target_array, axis=1)
        
        dot_products = np.dot(target_array, query_array)
        
        similarities = dot_products / (query_norm * target_norms)
        
        similarities = (similarities + 1) / 2
        
        return similarities
    
    def get_statistics(self) -> Dict[str, Any]:
        
        corrections_by_field = {}
        for fix in self.fixes_applied:
            field = fix['field']
            corrections_by_field[field] = corrections_by_field.get(field, 0) + 1
        
        avg_similarity = np.mean([
            fix['similarity_score']
            for fix in self.fixes_applied
            if 'similarity_score' in fix
        ]) if self.fixes_applied else 0.0
        
        unique_corrections = set()
        for fix in self.fixes_applied:
            unique_corrections.add((fix['original_value'], fix['corrected_value']))
        
        return {
            'total_corrections': len(self.fixes_applied),
            'corrections_by_field': corrections_by_field,
            'fields_corrected': len(set(f['field'] for f in self.fixes_applied)),
            'unique_value_corrections': len(unique_corrections),
            'average_similarity': float(avg_similarity),
            'embedding_model': 'sentence-transformers/all-MiniLM-L6-v2'
        }

