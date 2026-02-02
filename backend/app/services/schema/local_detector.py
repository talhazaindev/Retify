import re
from typing import Any, Dict, List
import pandas as pd
from app.core.logging import get_logger
from app.services.standardization.mapper import CANONICAL_FIELDS
logger = get_logger(__name__)

class LocalSchemaDetector:

    def detect_schema(self, df: pd.DataFrame, metadata: Dict[str, Any], domain_context: Dict[str, Any] = None) -> Dict[str, Any]:
        logger.info('Local schema detection: Starting', columns=list(df.columns), rows=len(df), has_domain_context=domain_context is not None)
        fields = []
        for col in df.columns:
            field_info = self._detect_field_schema(col, df[col], domain_context)
            fields.append(field_info)
        overall_confidence = sum((f.get('confidence', 0.7) for f in fields)) / len(fields) if fields else 0.7
        schema_result = {'fields': fields, 'overall_confidence': overall_confidence}
        logger.info('Local schema detection: Completed', fields_detected=len(fields), overall_confidence=overall_confidence)
        return schema_result

    def _detect_field_schema(self, column_name: str, series: pd.Series, domain_context: Dict[str, Any] = None) -> Dict[str, Any]:
        col_lower = column_name.lower().strip()
        col_normalized = re.sub('[_\\s-]+', '_', col_lower)
        data_type = self._detect_data_type(series)
        canonical_field, confidence, unit = self._find_canonical_mapping(column_name, col_normalized, data_type, domain_context)
        description = self._generate_description(column_name, canonical_field, data_type, unit)
        return {'source_field': column_name, 'canonical_field': canonical_field or column_name, 'data_type': data_type, 'confidence': confidence, 'unit': unit, 'description': description}

    def _detect_data_type(self, series: pd.Series) -> str:
        dtype = str(series.dtype).lower()
        if 'int' in dtype:
            return 'integer'
        elif 'float' in dtype:
            return 'float'
        elif 'bool' in dtype:
            return 'boolean'
        elif 'datetime' in dtype or 'date' in dtype:
            return 'datetime'
        sample = series.dropna().head(10)
        if len(sample) == 0:
            return 'string'
        try:
            pd.to_datetime(sample.head(5), errors='raise')
            return 'datetime'
        except:
            pass
        try:
            numeric_count = 0
            for val in sample.head(10):
                val_str = str(val).strip()
                val_clean = re.sub('[^\\d.-]', '', val_str)
                if val_clean and val_clean.replace('.', '').replace('-', '').isdigit():
                    numeric_count += 1
            if numeric_count >= len(sample) * 0.8:
                has_decimal = any(('.' in str(v) for v in sample.head(10)))
                return 'float' if has_decimal else 'integer'
        except:
            pass
        bool_like = set((str(v).lower().strip() for v in sample.head(10)))
        if bool_like.issubset({'true', 'false', '1', '0', 'yes', 'no', 'y', 'n'}):
            return 'boolean'
        return 'string'

    def _find_canonical_mapping(self, column_name: str, normalized_name: str, data_type: str, domain_context: Dict[str, Any] = None) -> tuple:
        if domain_context and domain_context.get('column_mappings'):
            column_mappings = domain_context['column_mappings']
            if column_name in column_mappings:
                mapping = column_mappings[column_name]
                master_field = mapping.get('master_field')
                if master_field:
                    confidence = mapping.get('confidence', 0.9)
                    unit = self._extract_unit_from_domain(mapping)
                    logger.debug('Using domain context for canonical mapping', column=column_name, canonical=master_field, confidence=confidence)
                    return (master_field, confidence, unit)
        
        best_match = None
        best_confidence = 0.5
        unit = None
        if 'supplier' in normalized_name and 'code' in normalized_name:
            best_match = 'supplier_code'
            best_confidence = 0.95
        elif 'vendor' in normalized_name and 'code' in normalized_name:
            best_match = 'supplier_code'
            best_confidence = 0.95
        if not best_match:
            for canonical, config in CANONICAL_FIELDS.items():
                aliases = config.get('aliases', [])
                for alias in aliases:
                    alias_normalized = re.sub('[_\\s-]+', '_', alias.lower())
                    if normalized_name == alias_normalized:
                        best_match = canonical
                        best_confidence = 0.95
                        break
                    if alias_normalized in normalized_name or normalized_name in alias_normalized:
                        if best_confidence < 0.85:
                            best_match = canonical
                            best_confidence = 0.85
        if not best_match:
            if any((keyword in normalized_name for keyword in ['price', 'cost', 'value', 'gross', 'unit_price'])):
                if 'gross' in normalized_name or 'amount' in normalized_name:
                    if 'qty' not in normalized_name and 'quantity' not in normalized_name:
                        best_match = 'price'
                        best_confidence = 0.8
                        unit = 'currency'
                    else:
                        best_match = 'quantity'
                        best_confidence = 0.8
                        unit = 'count'
                else:
                    best_match = 'price'
                    best_confidence = 0.8
                    unit = 'currency'
            elif any((keyword in normalized_name for keyword in ['stock', 'inventory', 'current_stock', 'stock_level', 'inventory_level'])):
                best_match = 'stock'
                best_confidence = 0.9
                unit = 'count'
            elif any((keyword in normalized_name for keyword in ['qty', 'quantity', 'count'])):
                best_match = 'quantity'
                best_confidence = 0.8
                unit = 'count'
            elif 'lead_time' in normalized_name or 'lead_days' in normalized_name or 'delivery_days' in normalized_name:
                best_match = 'lead_time'
                best_confidence = 0.9
            elif any((keyword in normalized_name for keyword in ['date', 'timestamp', 'created', 'updated', 'valid_from', 'effective_date'])):
                if 'time' in normalized_name and 'lead' not in normalized_name:
                    best_match = 'date'
                    best_confidence = 0.8
                elif 'time' not in normalized_name:
                    best_match = 'date'
                    best_confidence = 0.8
            elif any((keyword in normalized_name for keyword in ['id', 'code', 'key', 'uuid', 'identifier'])):
                if 'customer' in normalized_name or 'client' in normalized_name:
                    best_match = 'customer_id'
                elif 'store' in normalized_name or 'location' in normalized_name:
                    best_match = 'store_id'
                elif normalized_name == 'sku' or (normalized_name.startswith('sku') and normalized_name != 'sku_name'):
                    best_match = 'sku'
                elif 'product' in normalized_name or 'item' in normalized_name:
                    best_match = 'sku'
                else:
                    best_match = column_name
                best_confidence = 0.75
            elif any((keyword in normalized_name for keyword in ['name', 'title', 'label'])):
                if normalized_name == 'sku_name' or (normalized_name.endswith('_name') and 'sku' in normalized_name):
                    best_match = 'product_name'
                    best_confidence = 0.9
                elif 'product' in normalized_name or 'item' in normalized_name:
                    best_match = 'product_name'
                elif 'store' in normalized_name and 'location' not in normalized_name:
                    best_match = 'store_name'
                elif 'location' in normalized_name:
                    best_match = 'location'
                    best_confidence = 0.9
                elif 'customer' in normalized_name or 'client' in normalized_name:
                    best_match = column_name
                else:
                    best_match = column_name
                best_confidence = 0.75
            elif any((keyword in normalized_name for keyword in ['supplier', 'vendor', 'manufacturer'])):
                best_match = 'vendor'
                best_confidence = 0.8
        if not unit:
            if best_match == 'price' or 'price' in normalized_name or 'cost' in normalized_name or ('amount' in normalized_name):
                unit = 'currency'
            elif best_match == 'quantity' or 'qty' in normalized_name:
                unit = 'count'
            elif data_type == 'datetime':
                unit = None
            else:
                unit = None
        return (best_match, best_confidence, unit)
    
    def _extract_unit_from_domain(self, mapping: Dict[str, Any]) -> str:
        normalization = mapping.get('normalization', {})
        if normalization:
            target_unit = normalization.get('target_unit')
            if target_unit:
                return target_unit
        return None

    def _generate_description(self, column_name: str, canonical_field: str, data_type: str, unit: str=None) -> str:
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