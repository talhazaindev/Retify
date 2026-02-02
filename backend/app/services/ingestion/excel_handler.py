from pathlib import Path
from typing import Any, Dict, List
import pandas as pd
from app.core.exceptions import IngestionError
from app.core.logging import get_logger
from app.services.ingestion.base import BaseIngestionHandler
logger = get_logger(__name__)

class ExcelHandler(BaseIngestionHandler):

    def can_handle(self, file_path: Path) -> bool:
        return file_path.suffix.lower() in ['.xls', '.xlsx', '.xlsm']

    def ingest(self, file_path: Path) -> Dict[str, Any]:
        if not self.validate_file(file_path):
            raise IngestionError(f'Invalid file: {file_path}')
        try:
            excel_file = pd.ExcelFile(file_path)
            sheets_data: Dict[str, pd.DataFrame] = {}
            for sheet_name in excel_file.sheet_names:
                try:
                    df = pd.read_excel(excel_file, sheet_name=sheet_name, engine='openpyxl')
                    df.columns = df.columns.str.strip().str.replace(' ', '_').str.lower()
                    sheets_data[sheet_name] = df
                    logger.info('Excel sheet read', sheet=sheet_name, rows=len(df))
                except Exception as e:
                    logger.warning('Failed to read sheet', sheet=sheet_name, error=str(e))
                    continue
            if not sheets_data:
                raise IngestionError(f'No sheets could be read from: {file_path}')
            primary_data = sheets_data[list(sheets_data.keys())[0]]
            if len(sheets_data) > 1:
                logger.info('Multiple sheets found', count=len(sheets_data))
            metadata = self.get_metadata(file_path)
            metadata.update({'sheets': list(sheets_data.keys()), 'rows': len(primary_data), 'columns': list(primary_data.columns), 'dtypes': {col: str(dtype) for col, dtype in primary_data.dtypes.items()}, 'all_sheets': {name: {'rows': len(df), 'columns': list(df.columns)} for name, df in sheets_data.items()}})
            return {'data': primary_data, 'metadata': metadata, 'raw_content': {'all_sheets': sheets_data}}
        except Exception as e:
            logger.error('Excel ingestion failed', error=str(e), file=str(file_path))
            raise IngestionError(f'Excel ingestion failed: {str(e)}') from e