import re
from typing import Any, Dict, List, Tuple
import pandas as pd
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from app.core.logging import get_logger
from app.services.llm.embeddings import EmbeddingService
from app.services.standardization.mapper import CANONICAL_FIELDS

logger = get_logger(__name__)


class EnhancedSchemaDetector:
    
    def __init__(self):
        try:
            self.embedding_service = EmbeddingService()
            self.embedding_service.preload_model()
            self.use_embeddings = True
            logger.info('Enhanced schema detector initialized with embeddings')
        except Exception as e:
            logger.warning('Embedding service not available, using fallback', error=str(e))
            self.embedding_service = None
            self.use_embeddings = False
    
    def detect_schema(self, df: pd.DataFrame, metadata: Dict[str, Any], domain_context: Dict[str, Any] = None) -> Dict[str, Any]:
        logger.info('Enhanced schema detection: Starting', columns=list(df.columns), rows=len(df), use_embeddings=self.use_embeddings, has_domain_context=domain_context is not None)
        
        if df.empty:
            return {'fields': [], 'overall_confidence': 0.0}
        
        fields = []
        column_embeddings = {}
        canonical_embeddings = {}
        
        if self.use_embeddings:
            try:
                column_embeddings, canonical_embeddings = self._generate_embeddings(df)
            except Exception as e:
                logger.warning('Embedding generation failed, using fallback', error=str(e))
                self.use_embeddings = False
        
        for col in df.columns:
            field_info = self._detect_field_schema_enhanced(
                col, 
                df[col], 
                column_embeddings.get(col) if self.use_embeddings else None,
                canonical_embeddings if self.use_embeddings else None,
                domain_context
            )
            fields.append(field_info)
        
        overall_confidence = sum(f.get('confidence', 0.7) for f in fields) / len(fields) if fields else 0.7
        
        schema_result = {
            'fields': fields, 
            'overall_confidence': overall_confidence,
            'detection_method': 'enhanced_with_embeddings' if self.use_embeddings else 'enhanced_fallback'
        }
        
        logger.info('Enhanced schema detection: Completed', 
                   fields_detected=len(fields), 
                   overall_confidence=overall_confidence,
                   method=schema_result['detection_method'])
        
        return schema_result
    
    def _generate_embeddings(self, df: pd.DataFrame) -> Tuple[Dict[str, np.ndarray], Dict[str, np.ndarray]]:
        column_embeddings = {}
        canonical_embeddings = {}
        
        sample_size = min(100, len(df))
        sample_df = df.head(sample_size)
        
        for col in df.columns:
            col_text = f"{col} "
            sample_values = sample_df[col].dropna().head(5).astype(str).tolist()
            col_text += " ".join(sample_values)
            
            try:
                embedding = self.embedding_service.generate_embedding(col_text)
                column_embeddings[col] = np.array(embedding)
            except Exception as e:
                logger.warning('Failed to generate embedding for column', column=col, error=str(e))
        
        for canonical, config in CANONICAL_FIELDS.items():
            canonical_text = f"{canonical} {' '.join(config.get('aliases', [])[:3])}"
            try:
                embedding = self.embedding_service.generate_embedding(canonical_text)
                canonical_embeddings[canonical] = np.array(embedding)
            except Exception as e:
                logger.warning('Failed to generate embedding for canonical field', canonical=canonical, error=str(e))
        
        logger.info('Embeddings generated', 
                   column_embeddings=len(column_embeddings),
                   canonical_embeddings=len(canonical_embeddings))
        
        return column_embeddings, canonical_embeddings
    
    def _detect_field_schema_enhanced(
        self, 
        column_name: str, 
        series: pd.Series,
        column_embedding: np.ndarray = None,
        canonical_embeddings: Dict[str, np.ndarray] = None,
        domain_context: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        col_lower = column_name.lower().strip()
        col_normalized = re.sub(r'[_\\s-]+', '_', col_lower)
        
        data_type = self._detect_data_type_enhanced(series)
        
        if domain_context and domain_context.get('column_mappings'):
            column_mappings = domain_context['column_mappings']
            if column_name in column_mappings:
                mapping = column_mappings[column_name]
                master_field = mapping.get('master_field')
                if master_field:
                    confidence = mapping.get('confidence', 0.9)
                    unit = self._extract_unit_from_domain(mapping)
                    logger.debug('Using domain context for canonical mapping', column=column_name, canonical=master_field, confidence=confidence)
                    description = self._generate_description(column_name, master_field, data_type, unit)
                    return {
                        'source_field': column_name,
                        'canonical_field': master_field,
                        'data_type': data_type,
                        'confidence': confidence,
                        'unit': unit,
                        'description': description
                    }
        
        if self.use_embeddings and column_embedding is not None and canonical_embeddings:
            canonical_field, confidence, unit = self._find_canonical_with_embeddings(
                column_name, col_normalized, data_type, column_embedding, canonical_embeddings
            )
        else:
            canonical_field, confidence, unit = self._find_canonical_mapping_fallback(
                column_name, col_normalized, data_type
            )
        
        description = self._generate_description(column_name, canonical_field, data_type, unit)
        
        return {
            'source_field': column_name,
            'canonical_field': canonical_field or column_name,
            'data_type': data_type,
            'confidence': confidence,
            'unit': unit,
            'description': description
        }
    
    def _detect_data_type_enhanced(self, series: pd.Series) -> str:
        dtype = str(series.dtype).lower()
        
        if 'int' in dtype:
            return 'integer'
        elif 'float' in dtype:
            return 'float'
        elif 'bool' in dtype:
            return 'boolean'
        elif 'datetime' in dtype or 'date' in dtype:
            return 'datetime'
        
        sample = series.dropna().head(20)
        if len(sample) == 0:
            return 'string'
        
        try:
            pd.to_datetime(sample.head(10), errors='raise')
            return 'datetime'
        except:
            pass
        
        numeric_count = 0
        for val in sample.head(20):
            val_str = str(val).strip()
            val_clean = re.sub(r'[^\\d.-]', '', val_str)
            if val_clean and val_clean.replace('.', '').replace('-', '').isdigit():
                numeric_count += 1
        
        if numeric_count >= len(sample) * 0.75:
            has_decimal = any('.' in str(v) for v in sample.head(10))
            return 'float' if has_decimal else 'integer'
        
        bool_like = set(str(v).lower().strip() for v in sample.head(10))
        if bool_like.issubset({'true', 'false', '1', '0', 'yes', 'no', 'y', 'n'}):
            return 'boolean'
        
        return 'string'
    
    def _find_canonical_with_embeddings(
        self,
        column_name: str,
        normalized_name: str,
        data_type: str,
        column_embedding: np.ndarray,
        canonical_embeddings: Dict[str, np.ndarray]
    ) -> Tuple[str, float, str]:
        best_match = None
        best_confidence = 0.5
        unit = None
        
        similarities = {}
        for canonical, canonical_emb in canonical_embeddings.items():
            try:
                if column_embedding.shape != canonical_emb.shape:
                    continue
                similarity = cosine_similarity(
                    column_embedding.reshape(1, -1),
                    canonical_emb.reshape(1, -1)
                )[0][0]
                similarities[canonical] = float(similarity)
            except Exception as e:
                logger.debug('Failed to calculate similarity', canonical=canonical, error=str(e))
                continue
        
        if similarities:
            best_canonical = max(similarities.items(), key=lambda x: x[1])
            if best_canonical[1] > 0.7:
                best_match = best_canonical[0]
                best_confidence = min(0.95, best_canonical[1])
                logger.debug('Canonical match found via embeddings', 
                           column=column_name, 
                           canonical=best_match, 
                           similarity=best_canonical[1])
        
        if not best_match:
            best_match, best_confidence, unit = self._find_canonical_mapping_fallback(
                column_name, normalized_name, data_type
            )
        else:
            unit = self._infer_unit(best_match, normalized_name, data_type)
        
        return (best_match, best_confidence, unit)
    
    def _find_canonical_mapping_fallback(
        self, 
        column_name: str, 
        normalized_name: str, 
        data_type: str
    ) -> Tuple[str, float, str]:
        best_match = None
        best_confidence = 0.5
        unit = None
        
        for canonical, config in CANONICAL_FIELDS.items():
            aliases = config.get('aliases', [])
            for alias in aliases:
                alias_normalized = re.sub(r'[_\\s-]+', '_', alias.lower())
                if normalized_name == alias_normalized:
                    best_match = canonical
                    best_confidence = 0.95
                    break
                if alias_normalized in normalized_name or normalized_name in alias_normalized:
                    if best_confidence < 0.85:
                        best_match = canonical
                        best_confidence = 0.85
                if best_match:
                    break
            if best_match:
                break
        
        if not best_match:
            if any(keyword in normalized_name for keyword in ['price', 'cost', 'value', 'gross', 'unit_price']):
                best_match = 'price'
                best_confidence = 0.8
                unit = 'currency'
            elif any(keyword in normalized_name for keyword in ['stock', 'inventory', 'current_stock']):
                best_match = 'stock'
                best_confidence = 0.9
                unit = 'count'
            elif any(keyword in normalized_name for keyword in ['qty', 'quantity', 'count']):
                best_match = 'quantity'
                best_confidence = 0.8
                unit = 'count'
            elif any(keyword in normalized_name for keyword in ['date', 'timestamp', 'created', 'updated']):
                best_match = 'date'
                best_confidence = 0.8
            elif any(keyword in normalized_name for keyword in ['id', 'code', 'key', 'uuid', 'identifier']):
                best_match = column_name
                best_confidence = 0.75
            elif any(keyword in normalized_name for keyword in ['name', 'title', 'label']):
                best_match = column_name
                best_confidence = 0.75
        
        if not unit:
            unit = self._infer_unit(best_match, normalized_name, data_type)
        
        return (best_match, best_confidence, unit)
    
    def _infer_unit(self, canonical_field: str, normalized_name: str, data_type: str) -> str:
        if canonical_field == 'price' or 'price' in normalized_name or 'cost' in normalized_name or 'amount' in normalized_name:
            return 'currency'
        elif canonical_field == 'quantity' or 'qty' in normalized_name:
            return 'count'
        elif data_type == 'datetime':
            return None
        return None
    
    def _generate_description(self, column_name: str, canonical_field: str, data_type: str, unit: str = None) -> str:
        if canonical_field and canonical_field != column_name:
            base_desc = canonical_field.replace('_', ' ').title()
        else:
            base_desc = column_name.replace('_', ' ').title()
        
        type_desc = data_type
        if unit:
            if unit == 'currency':
                type_desc = f'{data_type} (currency)'
            elif unit == 'count':
                type_desc = f'{data_type} (count)'
        
        if canonical_field and canonical_field != column_name:
            return f"{base_desc} - {type_desc} (mapped from '{column_name}')"
        else:
            return f'{base_desc} - {type_desc}'
    
    def _extract_unit_from_domain(self, mapping: Dict[str, Any]) -> str:
        normalization = mapping.get('normalization', {})
        if normalization:
            target_unit = normalization.get('target_unit')
            if target_unit:
                return target_unit
        return None

