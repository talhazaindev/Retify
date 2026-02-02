from pathlib import Path
from typing import Any, Dict
import fitz
import pandas as pd
import tabula
from app.core.exceptions import IngestionError
from app.core.logging import get_logger
from app.services.ingestion.base import BaseIngestionHandler
logger = get_logger(__name__)

class PDFHandler(BaseIngestionHandler):

    def can_handle(self, file_path: Path) -> bool:
        return file_path.suffix.lower() == '.pdf'

    def ingest(self, file_path: Path) -> Dict[str, Any]:
        if not self.validate_file(file_path):
            raise IngestionError(f'Invalid file: {file_path}')
        try:
            data = None
            extraction_method = None
            try:
                tables = tabula.read_pdf(str(file_path), pages='all', multiple_tables=True)
                if tables:
                    data = pd.concat(tables, ignore_index=True)
                    extraction_method = 'tabula'
                    logger.info('PDF extracted with tabula', tables=len(tables))
            except Exception as e:
                logger.warning('Tabula extraction failed', error=str(e))
            if data is None or len(data) == 0:
                try:
                    doc = fitz.open(file_path)
                    text_content = []
                    for page_num, page in enumerate(doc):
                        text = page.get_text()
                        text_content.append({'page': page_num + 1, 'text': text})
                    data = pd.DataFrame(text_content)
                    extraction_method = 'pymupdf_text'
                    logger.info('PDF extracted with PyMuPDF', pages=len(doc))
                    doc.close()
                except Exception as e:
                    logger.error('PyMuPDF extraction failed', error=str(e))
                    raise IngestionError(f'PDF extraction failed: {str(e)}') from e
            if hasattr(data, 'columns'):
                data.columns = data.columns.str.strip().str.replace(' ', '_').str.lower()
            metadata = self.get_metadata(file_path)
            metadata.update({'extraction_method': extraction_method, 'rows': len(data), 'columns': list(data.columns) if hasattr(data, 'columns') else []})
            return {'data': data, 'metadata': metadata, 'raw_content': None}
        except Exception as e:
            logger.error('PDF ingestion failed', error=str(e), file=str(file_path))
            raise IngestionError(f'PDF ingestion failed: {str(e)}') from e