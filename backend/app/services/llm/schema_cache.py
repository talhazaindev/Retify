import hashlib
import json
import pickle
from pathlib import Path
from typing import Any, Dict, List, Optional
from app.core.config import get_settings
from app.core.logging import get_logger
settings = get_settings()
logger = get_logger(__name__)
CACHE_DIR = settings.MODEL_CACHE_DIR / 'schema_cache'
CACHE_DIR.mkdir(parents=True, exist_ok=True)

class SchemaCache:

    @staticmethod
    def _generate_cache_key(sample_data: List[Dict[str, Any]], file_type: str) -> str:
        cache_data = {'file_type': file_type, 'columns': list(sample_data[0].keys()) if sample_data else [], 'sample_values': [{k: str(v)[:50] for k, v in row.items()} for row in sample_data[:5]]}
        cache_str = json.dumps(cache_data, sort_keys=True)
        cache_key = hashlib.md5(cache_str.encode()).hexdigest()
        return cache_key

    @staticmethod
    def get(sample_data: List[Dict[str, Any]], file_type: str) -> Optional[Dict[str, Any]]:
        try:
            cache_key = SchemaCache._generate_cache_key(sample_data, file_type)
            cache_file = CACHE_DIR / f'{cache_key}.pkl'
            if cache_file.exists():
                logger.info('Schema cache hit', cache_key=cache_key[:8])
                with open(cache_file, 'rb') as f:
                    return pickle.load(f)
            logger.debug('Schema cache miss', cache_key=cache_key[:8])
            return None
        except Exception as e:
            logger.warning('Schema cache read failed', error=str(e))
            return None

    @staticmethod
    def set(sample_data: List[Dict[str, Any]], file_type: str, schema_result: Dict[str, Any]) -> None:
        try:
            cache_key = SchemaCache._generate_cache_key(sample_data, file_type)
            cache_file = CACHE_DIR / f'{cache_key}.pkl'
            with open(cache_file, 'wb') as f:
                pickle.dump(schema_result, f)
            logger.info('Schema cached', cache_key=cache_key[:8])
        except Exception as e:
            logger.warning('Schema cache write failed', error=str(e))

    @staticmethod
    def clear() -> None:
        try:
            for cache_file in CACHE_DIR.glob('*.pkl'):
                cache_file.unlink()
            logger.info('Schema cache cleared')
        except Exception as e:
            logger.warning('Schema cache clear failed', error=str(e))