from pathlib import Path
from typing import Any, Dict
import pandas as pd
from app.core.exceptions import IngestionError
from app.core.logging import get_logger
from app.services.ingestion.base import BaseIngestionHandler
logger = get_logger(__name__)

class TextHandler(BaseIngestionHandler):

    def can_handle(self, file_path: Path) -> bool:
        return file_path.suffix.lower() in ['.txt', '.log'] or file_path.suffix == ''

    def ingest(self, file_path: Path) -> Dict[str, Any]:
        if not self.validate_file(file_path):
            raise IngestionError(f'Invalid file: {file_path}')
        try:
            encodings = ['utf-8', 'latin-1', 'iso-8859-1', 'cp1252']
            content = None
            encoding_used = None
            for encoding in encodings:
                try:
                    with open(file_path, 'r', encoding=encoding) as f:
                        content = f.read()
                    encoding_used = encoding
                    break
                except UnicodeDecodeError:
                    continue
            if content is None:
                raise IngestionError(f'Could not read text file with any encoding: {file_path}')
            lines = content.split('\n')
            parsed_lines = []
            for line_num, line in enumerate(lines, 1):
                line = line.strip()
                if not line:
                    continue
                if ' | ' in line:
                    parts = [p.strip() for p in line.split(' | ')]
                    parsed_lines.append({'line_number': line_num, 'timestamp': parts[0] if len(parts) > 0 else '', 'event_type': parts[1] if len(parts) > 1 else '', 'details': parts[2] if len(parts) > 2 else '', 'raw_line': line})
                else:
                    parsed_lines.append({'line_number': line_num, 'raw_line': line})
            data = pd.DataFrame(parsed_lines)
            metadata = self.get_metadata(file_path)
            metadata.update({'encoding': encoding_used, 'total_lines': len(lines), 'parsed_lines': len(parsed_lines), 'rows': len(data), 'columns': list(data.columns)})
            return {'data': data, 'metadata': metadata, 'raw_content': content}
        except Exception as e:
            logger.error('Text ingestion failed', error=str(e), file=str(file_path))
            raise IngestionError(f'Text ingestion failed: {str(e)}') from e