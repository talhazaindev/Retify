from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict
import pandas as pd
from app.core.logging import get_logger
logger = get_logger(__name__)

class BaseIngestionHandler(ABC):

    @abstractmethod
    def can_handle(self, file_path: Path) -> bool:
        pass

    @abstractmethod
    def ingest(self, file_path: Path) -> Dict[str, Any]:
        pass

    def validate_file(self, file_path: Path) -> bool:
        if not file_path.exists():
            logger.error('File not found', file_path=str(file_path))
            return False
        if not file_path.is_file():
            logger.error('Path is not a file', file_path=str(file_path))
            return False
        return True

    def get_metadata(self, file_path: Path) -> Dict[str, Any]:
        stat = file_path.stat()
        return {'filename': file_path.name, 'size': stat.st_size, 'extension': file_path.suffix.lower(), 'modified': stat.st_mtime}