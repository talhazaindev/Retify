from pathlib import Path
from typing import Any, Dict, List
from app.core.exceptions import IngestionError
from app.core.logging import get_logger
from app.services.ingestion.base import BaseIngestionHandler
from app.services.ingestion.csv_handler import CSVHandler
from app.services.ingestion.excel_handler import ExcelHandler
from app.services.ingestion.image_handler import ImageHandler
from app.services.ingestion.json_handler import JSONHandler
from app.services.ingestion.pdf_handler import PDFHandler
from app.services.ingestion.sql_handler import SQLHandler
from app.services.ingestion.text_handler import TextHandler
logger = get_logger(__name__)

class IngestionManager:

    def __init__(self):
        self.handlers: List[BaseIngestionHandler] = [CSVHandler(), ExcelHandler(), JSONHandler(), PDFHandler(), ImageHandler(), SQLHandler(), TextHandler()]

    def ingest_file(self, file_path: Path) -> Dict[str, Any]:
        logger.info('Starting file ingestion', file=str(file_path))
        handler = None
        for h in self.handlers:
            if h.can_handle(file_path):
                handler = h
                logger.info('Handler selected', handler=handler.__class__.__name__, file=str(file_path))
                break
        if handler is None:
            raise IngestionError(f'No handler found for file type: {file_path.suffix}')
        try:
            result = handler.ingest(file_path)
            logger.info('File ingested successfully', file=str(file_path), rows=result['metadata'].get('rows', 0))
            return result
        except Exception as e:
            logger.error('Ingestion failed', error=str(e), file=str(file_path))
            raise IngestionError(f'Ingestion failed: {str(e)}') from e

    def get_supported_formats(self) -> List[str]:
        formats = set()
        for handler in self.handlers:
            if hasattr(handler, 'can_handle'):
                pass
        return ['.csv', '.xls', '.xlsx', '.json', '.pdf', '.png', '.jpg', '.jpeg', '.sql', '.txt', '.log']