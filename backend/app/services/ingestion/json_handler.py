import json
from pathlib import Path
from typing import Any, Dict, List
import pandas as pd
from app.core.exceptions import IngestionError
from app.core.logging import get_logger
from app.services.ingestion.base import BaseIngestionHandler
logger = get_logger(__name__)

class JSONHandler(BaseIngestionHandler):

    def can_handle(self, file_path: Path) -> bool:
        return file_path.suffix.lower() == '.json'

    def ingest(self, file_path: Path) -> Dict[str, Any]:
        if not self.validate_file(file_path):
            raise IngestionError(f'Invalid file: {file_path}')
        try:
            logger.info('JSON ingestion: Starting', file=str(file_path))
            with open(file_path, 'r', encoding='utf-8') as f:
                raw_content = json.load(f)
            structure_type = type(raw_content).__name__
            total_records = len(raw_content) if isinstance(raw_content, list) else 1
            logger.info('JSON structure analysis', file=str(file_path), total_records=total_records, structure_type=structure_type)
            if isinstance(raw_content, list):
                processed_records = []
                for record in raw_content:
                    processed = self._normalize_record(record)
                    processed_records.append(processed)
                if processed_records:
                    first_record = processed_records[0]
                    array_fields_to_explode = ['items', 'products', 'line_items', 'order_items']
                    should_explode = False
                    explode_field = None
                    for field in array_fields_to_explode:
                        if field in first_record and isinstance(first_record[field], list) and (len(first_record[field]) > 0):
                            if isinstance(first_record[field][0], dict):
                                should_explode = True
                                explode_field = field
                                break
                    if should_explode:
                        logger.info('JSON ingestion: Exploding array field', field=explode_field, total_records=len(processed_records))
                        exploded_records = []
                        for record in processed_records:
                            base_record = {k: v for k, v in record.items() if k != explode_field}
                            items = record.get(explode_field, [])
                            if not items:
                                exploded_records.append(base_record)
                            else:
                                for item in items:
                                    item_record = base_record.copy()
                                    for key, value in item.items():
                                        item_record[f'{explode_field}_{key}'] = value
                                    exploded_records.append(item_record)
                        processed_records = exploded_records
                data = pd.json_normalize(processed_records)
            elif isinstance(raw_content, dict):
                arrays = {k: v for k, v in raw_content.items() if isinstance(v, list)}
                if arrays:
                    first_key = list(arrays.keys())[0]
                    array_data = arrays[first_key]
                    processed_records = [self._normalize_record(record) for record in array_data]
                    data = pd.json_normalize(processed_records)
                else:
                    processed = self._normalize_record(raw_content)
                    data = pd.json_normalize([processed])
            else:
                raise IngestionError(f'Unsupported JSON structure: {type(raw_content)}')
            for col in data.columns:
                if data[col].dtype == 'object':
                    sample = data[col].dropna().head(10)
                    if len(sample) > 0:
                        first_val = sample.iloc[0]
                        if isinstance(first_val, (list, dict)):
                            logger.info('JSON ingestion: Converting complex type to string', column=col, type=type(first_val).__name__)
                            data[col] = data[col].apply(lambda x: json.dumps(x) if isinstance(x, (list, dict)) else x)
            data.columns = data.columns.str.replace('.', '_').str.replace(' ', '_').str.lower()
            logger.info('JSON ingestion: Completed', file=str(file_path), rows=len(data), columns=len(data.columns), column_names=list(data.columns)[:10])
            metadata = self.get_metadata(file_path)
            metadata.update({'rows': len(data), 'columns': list(data.columns), 'dtypes': {col: str(dtype) for col, dtype in data.dtypes.items()}, 'json_structure': 'list' if isinstance(raw_content, list) else 'dict'})
            return {'data': data, 'metadata': metadata, 'raw_content': raw_content}
        except json.JSONDecodeError as e:
            logger.error('Invalid JSON', error=str(e), file=str(file_path))
            raise IngestionError(f'Invalid JSON: {str(e)}') from e
        except Exception as e:
            logger.error('JSON ingestion failed', error=str(e), file=str(file_path), exc_info=True)
            raise IngestionError(f'JSON ingestion failed: {str(e)}') from e

    def _normalize_record(self, record: Dict[str, Any]) -> Dict[str, Any]:
        normalized = {}
        for key, value in record.items():
            if value is None:
                normalized[key] = None
            elif isinstance(value, list):
                if len(value) == 0:
                    normalized[key] = None
                elif len(value) == 1:
                    normalized[key] = value[0]
                elif all((isinstance(v, (str, int, float, bool)) for v in value)):
                    normalized[key] = ', '.join((str(v) for v in value))
                else:
                    normalized[key] = value
            elif isinstance(value, dict):
                normalized[key] = value
            elif isinstance(value, str) and value.lower() in ['missing', 'not provided', 'null', 'none', '']:
                normalized[key] = None
            else:
                normalized[key] = value
        return normalized