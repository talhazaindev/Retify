from pathlib import Path
from typing import Any, Dict
import easyocr
import pandas as pd
from PIL import Image
from app.core.exceptions import IngestionError
from app.core.logging import get_logger
from app.services.ingestion.base import BaseIngestionHandler
logger = get_logger(__name__)

class ImageHandler(BaseIngestionHandler):

    def __init__(self):
        super().__init__()
        self._reader = None

    @property
    def reader(self):
        if self._reader is None:
            logger.info('Initializing EasyOCR reader')
            self._reader = easyocr.Reader(['en'], gpu=False)
        return self._reader

    def can_handle(self, file_path: Path) -> bool:
        return file_path.suffix.lower() in ['.png', '.jpg', '.jpeg', '.gif', '.bmp', '.tiff']

    def ingest(self, file_path: Path) -> Dict[str, Any]:
        if not self.validate_file(file_path):
            raise IngestionError(f'Invalid file: {file_path}')
        try:
            image = Image.open(file_path)
            logger.info('Performing OCR', file=str(file_path))
            results = self.reader.readtext(str(file_path))
            ocr_data = []
            full_text = []
            for detection in results:
                bbox, text, confidence = detection
                ocr_data.append({'text': text, 'confidence': float(confidence), 'bbox': str(bbox)})
                full_text.append(text)
            data = pd.DataFrame(ocr_data) if ocr_data else pd.DataFrame({'text': ['']})
            combined_text = ' '.join(full_text)
            metadata = self.get_metadata(file_path)
            metadata.update({'image_size': image.size, 'image_mode': image.mode, 'ocr_detections': len(results), 'combined_text': combined_text, 'rows': len(data), 'columns': list(data.columns)})
            return {'data': data, 'metadata': metadata, 'raw_content': {'ocr_results': results, 'combined_text': combined_text}}
        except Exception as e:
            logger.error('Image OCR failed', error=str(e), file=str(file_path))
            raise IngestionError(f'Image OCR failed: {str(e)}') from e