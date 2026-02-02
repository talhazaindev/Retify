from pathlib import Path
from typing import Any, Dict
import pandas as pd
from app.core.exceptions import IngestionError
from app.core.logging import get_logger
from app.services.ingestion.base import BaseIngestionHandler
logger = get_logger(__name__)

class SQLHandler(BaseIngestionHandler):

    def can_handle(self, file_path: Path) -> bool:
        return file_path.suffix.lower() == '.sql'

    def ingest(self, file_path: Path) -> Dict[str, Any]:
        if not self.validate_file(file_path):
            raise IngestionError(f'Invalid file: {file_path}')
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                sql_content = f.read()
            lines = sql_content.split('\n')
            insert_statements = []
            table_name = None
            for line in lines:
                line = line.strip()
                if line.upper().startswith('INSERT INTO'):
                    insert_statements.append(line)
                    if table_name is None:
                        parts = line.split()
                        if len(parts) > 2:
                            table_name = parts[2].strip('`"\'')
            data = pd.DataFrame({'sql_line': lines, 'is_insert': [line.strip().upper().startswith('INSERT') for line in lines]})
            metadata = self.get_metadata(file_path)
            metadata.update({'sql_lines': len(lines), 'insert_statements': len(insert_statements), 'detected_table': table_name, 'rows': len(data)})
            return {'data': data, 'metadata': metadata, 'raw_content': {'sql_content': sql_content, 'insert_statements': insert_statements}}
        except Exception as e:
            logger.error('SQL ingestion failed', error=str(e), file=str(file_path))
            raise IngestionError(f'SQL ingestion failed: {str(e)}') from e