from typing import Any, Dict
import httpx
import pandas as pd
from app.core.exceptions import IngestionError
from app.core.logging import get_logger
from app.services.processing.pipeline import ProcessingPipeline
logger = get_logger(__name__)

class APIHandler:

    def fetch_and_ingest(self, config: Dict[str, Any], job_id: int) -> None:
        try:
            url = config.get('url', '').strip()
            method = config.get('method', 'GET')
            auth_type = config.get('auth_type', 'none')
            if not url:
                raise IngestionError('API URL is required')
            if len(url) < 4:
                raise IngestionError('API URL is too short. Please provide a valid URL.')
            try:
                from urllib.parse import urlparse
                parsed = urlparse(url)
                if not parsed.scheme or parsed.scheme not in ['http', 'https']:
                    raise IngestionError('API URL must start with http:// or https://')
                if not parsed.netloc:
                    raise IngestionError('API URL must include a valid domain or hostname')
            except Exception as e:
                if isinstance(e, IngestionError):
                    raise
                raise IngestionError(f'Invalid URL format: {str(e)}')
            headers = {}
            if auth_type == 'api_key':
                headers['X-API-Key'] = config.get('api_key', '')
            elif auth_type == 'bearer':
                headers['Authorization'] = f"Bearer {config.get('bearer_token', '')}"
            elif auth_type == 'basic':
                pass
            logger.info('Fetching data from API', url=url, method=method)
            with httpx.Client() as client:
                if method == 'GET':
                    response = client.get(url, headers=headers, timeout=30.0)
                elif method == 'POST':
                    response = client.post(url, headers=headers, timeout=30.0)
                else:
                    response = client.request(method, url, headers=headers, timeout=30.0)
                response.raise_for_status()
                data = response.json()
            if isinstance(data, list):
                df = pd.DataFrame(data)
            elif isinstance(data, dict):
                arrays = {k: v for k, v in data.items() if isinstance(v, list)}
                if arrays:
                    df = pd.json_normalize(arrays[list(arrays.keys())[0]])
                else:
                    df = pd.json_normalize([data])
            else:
                raise IngestionError(f'Unsupported API response format: {type(data)}')
            pipeline = ProcessingPipeline()
            from pathlib import Path
            temp_path = Path(f'/tmp/api_import_{job_id}.json')
            df.to_json(temp_path, orient='records', indent=2)
            pipeline.process_job(job_id, temp_path)
            logger.info('API data ingested successfully', rows=len(df))
        except Exception as e:
            logger.error('API connection failed', error=str(e))
            raise IngestionError(f'API connection failed: {str(e)}') from e