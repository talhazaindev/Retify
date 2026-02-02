import json
import re
from datetime import datetime
from typing import Any, Dict, List, Optional
import pandas as pd
from app.core.logging import get_logger
from app.models.schema import FieldMapping
logger = get_logger(__name__)
CANONICAL_FIELDS = {'sku': {'aliases': ['sku', 'product_id', 'item_code', 'product_code'], 'type': 'string'}, 'product_name': {'aliases': ['product_name', 'product', 'item_name', 'description', 'name', 'sku_desc', 'sku_name'], 'type': 'string'}, 'brand': {'aliases': ['brand', 'manufacturer', 'maker'], 'type': 'string'}, 'size': {'aliases': ['size', 'weight', 'volume', 'quantity_per_unit'], 'type': 'string'}, 'quantity': {'aliases': ['quantity', 'qty', 'count'], 'type': 'float'}, 'stock': {'aliases': ['stock', 'current_stock', 'inventory', 'inventory_level', 'stock_level'], 'type': 'float'}, 'price': {'aliases': ['price', 'unit_price', 'cost', 'value', 'unit_cost', 'gross_amount'], 'type': 'float'}, 'currency': {'aliases': ['currency', 'curr', 'currency_code', 'unit_currency', 'price_currency'], 'type': 'string'}, 'supplier_code': {'aliases': ['supplier_code', 'vendor_code', 'supplier_id', 'vendor_id'], 'type': 'string'}, 'moq': {'aliases': ['moq', 'minimum_order_quantity', 'min_order_qty', 'min_qty'], 'type': 'string'}, 'lead_time': {'aliases': ['lead_time', 'lead_days', 'delivery_days', 'days'], 'type': 'integer'}, 'valid_from': {'aliases': ['valid_from', 'effective_date', 'start_date', 'from_date'], 'type': 'datetime'}, 'tax_notes': {'aliases': ['tax_notes', 'tax_info', 'tax_details'], 'type': 'string'}, 'notes': {'aliases': ['notes', 'commentary', 'comment'], 'type': 'string'}, 'store_id': {'aliases': ['store_id', 'store_code', 'location_id', 'outlet'], 'type': 'string'}, 'store_name': {'aliases': ['store_name', 'store', 'outlet_name'], 'type': 'string'}, 'location': {'aliases': ['location', 'location_name', 'warehouse_location'], 'type': 'string'}, 'city': {'aliases': ['city', 'location_city'], 'type': 'string'}, 'region': {'aliases': ['region', 'state', 'province', 'area'], 'type': 'string'}, 'date': {'aliases': ['date', 'timestamp', 'txn_ts', 'created_at'], 'type': 'datetime'}, 'customer_id': {'aliases': ['customer_id', 'client_id'], 'type': 'string'}, 'customer_name': {'aliases': ['customer', 'client', 'customer_name'], 'type': 'string'}, 'phone': {'aliases': ['phone', 'loyalty_or_phone', 'phone_number', 'contact_phone'], 'type': 'string'}, 'payment_method': {'aliases': ['payment_method', 'payment', 'pay_method', 'payment_type'], 'type': 'string'}, 'category': {'aliases': ['category', 'product_category', 'type'], 'type': 'string'}, 'vendor': {'aliases': ['vendor', 'supplier', 'manufacturer'], 'type': 'string'}}

class StandardizationMapper:

    def __init__(self, field_mappings: List[FieldMapping], llm_client=None):
        self.field_mappings = {m.source_field: m for m in field_mappings}
        self.canonical_map = {}
        self.llm_client = llm_client

    def standardize_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        standardized = pd.DataFrame()
        df_columns_lower = {col.lower(): col for col in df.columns}
        mapped_source_fields = set()
        extracted_currency_series = None
        sku_mapped = False
        product_name_mapped = False
        logger.info('Standardization: Starting field mapping', df_columns=list(df.columns), mappings_count=len(self.field_mappings))
        for mapping in self.field_mappings.values():
            source_field = mapping.source_field
            canonical_field = mapping.canonical_field
            actual_source_field = None
            if source_field in df.columns:
                actual_source_field = source_field
            else:
                source_lower = source_field.lower()
                if source_lower in df_columns_lower:
                    actual_source_field = df_columns_lower[source_lower]
                    logger.debug('Field matched case-insensitively', requested=source_field, found=actual_source_field)
                else:
                    for df_col in df.columns:
                        df_col_lower = df_col.lower()
                        source_lower = source_field.lower()
                        if (source_lower in df_col_lower or df_col_lower in source_lower) and abs(len(source_lower) - len(df_col_lower)) <= 3:
                            actual_source_field = df_col
                            logger.debug('Field matched via fuzzy matching', requested=source_field, found=actual_source_field)
                            break
            if actual_source_field is None:
                logger.warning('Source field not found', field=source_field, available_columns=list(df.columns))
                continue
            if canonical_field:
                canonical_lower = canonical_field.lower()
                source_lower = actual_source_field.lower()
                if canonical_lower == 'sku':
                    if sku_mapped:
                        logger.debug('SKU already mapped, skipping duplicate', source=actual_source_field)
                        continue
                    if 'name' in source_lower and 'sku' in source_lower:
                        logger.debug('Skipping sku_name mapped to sku, should be product_name', source=actual_source_field)
                        continue
                    sku_mapped = True
                elif canonical_lower == 'product_name':
                    if product_name_mapped:
                        logger.debug('Product name already mapped, skipping duplicate', source=actual_source_field)
                        continue
                    if source_lower == 'sku' or (source_lower.startswith('sku') and 'name' not in source_lower):
                        logger.debug('Skipping SKU mapped to product_name, should be sku', source=actual_source_field)
                        continue
                    product_name_mapped = True
                standardized[canonical_field] = df[actual_source_field].copy()
                standardized[canonical_field], currency_series = self._apply_transformations(standardized[canonical_field], mapping, df, actual_source_field)
                if currency_series is not None:
                    extracted_currency_series = currency_series
                mapped_source_fields.add(actual_source_field)
                logger.debug('Field standardized', source=actual_source_field, canonical=canonical_field, rows=len(standardized[canonical_field]))
        if extracted_currency_series is not None:
            if 'currency' in standardized.columns:
                existing_currency = standardized['currency'].fillna('')
                standardized['currency'] = extracted_currency_series.fillna(existing_currency)
            else:
                standardized['currency'] = extracted_currency_series
                if 'currency' in df.columns:
                    existing_currency = df['currency'].fillna('')
                    standardized['currency'] = standardized['currency'].fillna(existing_currency)
        unmapped_columns = [col for col in df.columns if col not in mapped_source_fields]
        if unmapped_columns:
            for col in unmapped_columns:
                standardized[col] = df[col].copy()
                logger.debug('Preserved unmapped column', column=col)
        if standardized.empty and (not df.empty):
            logger.warning('No fields could be mapped, returning original dataframe with cleaned names')
            standardized = df.copy()
            standardized.columns = standardized.columns.str.strip().str.replace(' ', '_').str.lower()
        logger.info('Standardization: Mapping completed', input_columns=len(df.columns), output_columns=len(standardized.columns), mapped_fields=list(standardized.columns), preserved_unmapped=len(unmapped_columns))
        return standardized

    def _apply_transformations(self, series: pd.Series, mapping: FieldMapping, df: pd.DataFrame = None, source_field: str = None) -> tuple:
        result = series.copy()
        currency_series = None
        canonical_lower = mapping.canonical_field.lower() if mapping.canonical_field else ''
        if canonical_lower == 'moq':
            result = result.astype(str).str.strip()
            result = result.replace('nan', '').replace('None', '').replace('<NA>', '')
            return (result, currency_series)
        if any((keyword in canonical_lower for keyword in ['date', 'valid_from', 'effective_date', 'start_date', 'from_date', 'timestamp', 'created_at', 'updated_at'])):
            result = self._normalize_datetime(result)
        elif mapping.data_type == 'integer':
            result = pd.to_numeric(result, errors='coerce').astype('Int64')
        elif mapping.data_type == 'float':
            result = pd.to_numeric(result, errors='coerce')
        elif mapping.data_type == 'datetime':
            result = self._normalize_datetime(result)
        elif mapping.data_type == 'boolean':
            result = result.astype(str).str.lower().isin(['true', '1', 'yes', 'y'])
        if mapping.unit and 'currency' in mapping.unit.lower():
            result, currency_series = self._normalize_currency(result, df, source_field)
        if any((keyword in canonical_lower for keyword in ['size', 'weight', 'volume', 'quantity', 'qty', 'amount', 'count'])):
            result = self._parse_size_weight(result)
        if mapping.data_type == 'string':
            canonical_lower = mapping.canonical_field.lower() if mapping.canonical_field else ''
            if any((keyword in canonical_lower for keyword in ['product', 'name', 'description', 'title', 'brand'])):
                result = self._clean_text_with_llm(result, mapping.canonical_field)
            else:
                result = result.astype(str).str.strip().str.replace('\\s+', ' ', regex=True)
        return (result, currency_series)

    def _clean_text_with_llm(self, series: pd.Series, field_name: str) -> pd.Series:
        if not self.llm_client:
            return series.astype(str).str.strip().str.replace('\\s+', ' ', regex=True)
        try:
            sample_values = series.dropna().head(30).tolist()
            if not sample_values:
                return series
            logger.info('Cleaning text values with LLM', field=field_name, sample_count=len(sample_values))
            system_prompt = 'You are a data cleaning expert. Clean and normalize product names, descriptions, and text fields.\n\nRules:\n- Remove extra spaces, special characters at start/end\n- Normalize capitalization (Title Case for product names)\n- Fix common typos and abbreviations\n- Remove noise text but preserve meaningful content\n- Keep brand names consistent (e.g., "CocaCola" → "Coca-Cola")\n\nExamples:\n- "CocaCola Zero 330 ML Bottle" → "Coca-Cola Zero 330ml Bottle"\n- "  product name  " → "Product Name"\n- "TEA-MASALA" → "Tea Masala"\n\nReturn JSON:\n{\n  "cleaned_values": ["value1", "value2", ...],\n  "pattern": "description of cleaning applied"\n}'
            user_prompt = f'Clean these {field_name} values:\n\nValues to clean:\n{json.dumps(sample_values, indent=2, ensure_ascii=False)}\n\nReturn cleaned values in the same order.'
            response = self.llm_client.generate(user_prompt, system_prompt=system_prompt, temperature=0.1)
            from app.services.llm.json_parser import parse_llm_json_response, extract_list_from_json
            result = parse_llm_json_response(response, expected_keys=['cleaned_values'])
            if result:
                cleaned_values = extract_list_from_json(result, 'cleaned_values', 'values')
                if cleaned_values and len(cleaned_values) == len(sample_values):
                    value_map = dict(zip(sample_values, cleaned_values))
                    cleaned_series = series.apply(lambda x: value_map.get(x, x) if pd.notna(x) and x in value_map else x)
                    cleaned_series = cleaned_series.astype(str).str.strip().str.replace('\\s+', ' ', regex=True)
                    logger.info('LLM text cleaning completed', field=field_name, values_cleaned=len(sample_values))
                    return cleaned_series
                else:
                    logger.warning('LLM response length mismatch, using fallback', field=field_name)
            else:
                logger.warning('LLM response format invalid, using fallback', field=field_name)
        except Exception as e:
            logger.warning('LLM text cleaning failed, using rule-based fallback', field=field_name, error=str(e))
        return series.astype(str).str.strip().str.replace('\\s+', ' ', regex=True)

    def _normalize_currency(self, series: pd.Series, df: pd.DataFrame = None, source_field: str = None) -> tuple:
        currency_codes = ['USD', 'PKR', 'EUR', 'AED', 'GBP', 'INR', 'CAD', 'AUD', 'MXN', 'SGD', 'JPY', 'CNY', 'CHF', 'NZD', 'ZAR', 'BRL', 'KRW', 'THB', 'VND']
        currency_pattern = re.compile(r'\b(' + '|'.join(currency_codes) + r')\b', re.IGNORECASE)
        extracted_currencies = []
        
        def extract_amount_and_currency(value):
            if pd.isna(value):
                extracted_currencies.append(None)
                return None
            value_str = str(value).strip()
            if not value_str or value_str == '':
                extracted_currencies.append(None)
                return None
            currency_match = currency_pattern.search(value_str)
            detected_currency = currency_match.group(1).upper() if currency_match else None
            extracted_currencies.append(detected_currency)
            if currency_match:
                before_currency = value_str[:currency_match.start()].strip()
                after_currency = value_str[currency_match.end():].strip()
                amount_str = (before_currency + ' ' + after_currency).strip()
            else:
                amount_str = value_str
            amount_str = re.sub(r'[^\d.,-]', '', amount_str)
            if not amount_str or amount_str == '':
                return None
            if ',' in amount_str and '.' in amount_str:
                comma_pos = amount_str.rindex(',')
                dot_pos = amount_str.rindex('.')
                if comma_pos > dot_pos:
                    amount_str = amount_str.replace('.', '').replace(',', '.')
                else:
                    amount_str = amount_str.replace(',', '')
            else:
                amount_str = amount_str.replace(',', '')
            if amount_str == '' or amount_str == '-':
                return None
            try:
                amount = float(amount_str)
                if pd.isna(amount) or amount == float('inf') or amount == float('-inf'):
                    return None
                return amount
            except (ValueError, TypeError):
                return None
        
        normalized_series = series.apply(extract_amount_and_currency)
        
        currency_series = None
        if any(c is not None for c in extracted_currencies):
            currency_series = pd.Series(extracted_currencies, index=series.index)
        
        return (normalized_series, currency_series)

    def _normalize_datetime(self, series: pd.Series) -> pd.Series:
        def parse_date(value):
            if pd.isna(value):
                return pd.NaT
            value_str = str(value).strip()
            if not value_str or value_str in ['', 'nan', 'None', '<NA>']:
                return pd.NaT
            formats = [
                '%Y-%m-%d',
                '%Y/%m/%d',
                '%d-%m-%Y',
                '%d/%m/%Y',
                '%m-%d-%Y',
                '%m/%d/%Y',
                '%Y-%m-%d %H:%M:%S',
                '%Y/%m/%d %H:%M:%S',
                '%d-%m-%Y %H:%M:%S',
                '%d/%m/%Y %H:%M:%S',
                '%Y-%d-%m',
                '%Y/%d/%m',
            ]
            for fmt in formats:
                try:
                    return pd.to_datetime(value_str, format=fmt, errors='raise')
                except:
                    continue
            try:
                return pd.to_datetime(value_str, errors='coerce')
            except:
                return pd.NaT
        return series.apply(parse_date)

    def _parse_size_weight(self, series: pd.Series) -> pd.Series:

        def parse_value(value):
            if pd.isna(value):
                return None
            value_str = str(value).lower()
            match = re.search('(\\d+\\.?\\d*)', value_str)
            if match:
                return float(match.group(1))
            return None
        return series.apply(parse_value)