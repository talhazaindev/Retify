from typing import Any, Dict
import pandas as pd
from app.core.exceptions import IngestionError
from app.core.logging import get_logger
from app.services.processing.pipeline import ProcessingPipeline
logger = get_logger(__name__)

class ERPHandler:

    def connect_and_ingest(self, config: Dict[str, Any], job_id: int) -> None:
        try:
            system = config.get('system', 'custom')
            connection_string = config.get('connection_string')
            username = config.get('username')
            password = config.get('password')
            if not connection_string:
                raise IngestionError('ERP connection string is required')
            logger.info('Connecting to ERP system', system=system)
            if system == 'sap':
                df = self._connect_sap(connection_string, username, password)
            elif system == 'salesforce':
                df = self._connect_salesforce(connection_string, username, password)
            elif system == 'oracle':
                df = self._connect_oracle_erp(connection_string, username, password)
            else:
                df = self._connect_generic(connection_string, username, password)
            pipeline = ProcessingPipeline()
            from pathlib import Path
            temp_path = Path(f'/tmp/erp_import_{job_id}.csv')
            df.to_csv(temp_path, index=False)
            pipeline.process_job(job_id, temp_path)
            logger.info('ERP data ingested successfully', rows=len(df), system=system)
        except Exception as e:
            logger.error('ERP connection failed', error=str(e))
            raise IngestionError(f'ERP connection failed: {str(e)}') from e

    def _connect_sap(self, connection_string: str, username: str, password: str) -> pd.DataFrame:
        logger.warning('SAP connection not fully implemented - using generic method')
        return self._connect_generic(connection_string, username, password)

    def _connect_salesforce(self, connection_string: str, username: str, password: str) -> pd.DataFrame:
        logger.warning('Salesforce connection not fully implemented - using generic method')
        return self._connect_generic(connection_string, username, password)

    def _connect_oracle_erp(self, connection_string: str, username: str, password: str) -> pd.DataFrame:
        logger.warning('Oracle ERP connection not fully implemented - using generic method')
        return self._connect_generic(connection_string, username, password)

    def _connect_generic(self, connection_string: str, username: str, password: str) -> pd.DataFrame:
        import httpx
        try:
            if connection_string.startswith(('http://', 'https://')):
                response = httpx.get(connection_string, auth=(username, password) if username and password else None, timeout=30.0)
                response.raise_for_status()
                data = response.json()
                if isinstance(data, list):
                    return pd.DataFrame(data)
                elif isinstance(data, dict):
                    return pd.json_normalize(data)
                else:
                    raise IngestionError('Unsupported response format')
            else:
                raise IngestionError('Generic ERP connection requires HTTP endpoint or specific SDK')
        except Exception as e:
            raise IngestionError(f'Generic connection failed: {str(e)}') from e