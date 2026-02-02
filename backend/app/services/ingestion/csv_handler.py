from pathlib import Path
from typing import Any, Dict
import pandas as pd
from app.core.exceptions import IngestionError
from app.core.logging import get_logger
from app.services.ingestion.base import BaseIngestionHandler
logger = get_logger(__name__)

class CSVHandler(BaseIngestionHandler):

    def can_handle(self, file_path: Path) -> bool:
        return file_path.suffix.lower() in ['.csv']

    def ingest(self, file_path: Path) -> Dict[str, Any]:
        logger.info('CSV ingestion started', file=str(file_path), file_size=file_path.stat().st_size if file_path.exists() else 0)
        if not self.validate_file(file_path):
            logger.error('CSV file validation failed', file=str(file_path))
            raise IngestionError(f'Invalid file: {file_path}')
        logger.info('CSV file validation passed', file=str(file_path))
        try:
            import csv
            delimiters = [',', ';', '|', '\t']
            detected_delimiter = ','
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    sample = f.read(2048)
                    try:
                        sniffer = csv.Sniffer()
                        detected_delimiter = sniffer.sniff(sample, delimiters=delimiters).delimiter
                        logger.info('CSV delimiter detected via Sniffer', delimiter=detected_delimiter, file=str(file_path))
                    except:
                        lines = sample.split('\n')[:5]
                        delimiter_counts = {}
                        for delim in delimiters:
                            count = sum((line.count(delim) for line in lines if line.strip()))
                            if count > 0:
                                delimiter_counts[delim] = count
                        if delimiter_counts:
                            detected_delimiter = max(delimiter_counts, key=delimiter_counts.get)
                            logger.info('CSV delimiter detected via counting', delimiter=detected_delimiter, counts=delimiter_counts, file=str(file_path))
                        else:
                            detected_delimiter = ','
                            logger.info('No delimiter found, using comma as default', file=str(file_path))
            except Exception as e:
                logger.warning('Delimiter detection failed, using comma as default', error=str(e), file=str(file_path))
                detected_delimiter = ','
            encodings = ['utf-8', 'latin-1', 'iso-8859-1', 'cp1252']
            data = None
            encoding_used = None
            logger.info('Attempting CSV read with multiple encodings', file=str(file_path), encodings=encodings, delimiter=detected_delimiter)
            for encoding in encodings:
                try:
                    logger.debug('Trying encoding', encoding=encoding, delimiter=detected_delimiter, file=str(file_path))
                    data = pd.read_csv(file_path, encoding=encoding, sep=detected_delimiter, low_memory=False, on_bad_lines='skip')
                    encoding_used = encoding
                    logger.info('CSV read successfully', encoding=encoding, delimiter=detected_delimiter, file=str(file_path), rows=len(data), columns=len(data.columns))
                    break
                except UnicodeDecodeError as e:
                    logger.debug('Encoding failed', encoding=encoding, error=str(e))
                    continue
                except Exception as e:
                    logger.warning('Unexpected error during CSV read', encoding=encoding, error=str(e))
                    if detected_delimiter != ',':
                        try:
                            logger.debug('Retrying with comma delimiter', encoding=encoding)
                            data = pd.read_csv(file_path, encoding=encoding, sep=',', low_memory=False, on_bad_lines='skip')
                            encoding_used = encoding
                            detected_delimiter = ','
                            logger.info('CSV read successfully with fallback delimiter', encoding=encoding, delimiter=',', file=str(file_path), rows=len(data), columns=len(data.columns))
                            break
                        except Exception as e2:
                            logger.debug('Fallback delimiter also failed', encoding=encoding, error=str(e2))
                            continue
                    else:
                        continue
            if data is None:
                logger.error('CSV read failed with all encodings', file=str(file_path), encodings_tried=encodings)
                raise IngestionError(f'Could not read CSV with any encoding: {file_path}')
            logger.info('CSV data loaded', rows=len(data), columns=list(data.columns), encoding=encoding_used)
            original_columns = list(data.columns)
            data.columns = data.columns.str.strip().str.replace(' ', '_').str.lower()
            logger.info('Column names cleaned', original=original_columns, cleaned=list(data.columns))
            if data.empty:
                logger.warning('CSV file is empty after reading', file=str(file_path))
            else:
                logger.info('CSV data summary', total_rows=len(data), total_columns=len(data.columns), null_counts=data.isnull().sum().to_dict(), memory_usage_mb=data.memory_usage(deep=True).sum() / 1024 / 1024)
            metadata = self.get_metadata(file_path)
            metadata.update({'encoding': encoding_used, 'delimiter': detected_delimiter, 'rows': len(data), 'columns': list(data.columns), 'dtypes': {col: str(dtype) for col, dtype in data.dtypes.items()}})
            logger.info('CSV ingestion completed successfully', file=str(file_path), rows=len(data), columns=len(data.columns), metadata_keys=list(metadata.keys()))
            return {'data': data, 'metadata': metadata, 'raw_content': None}
        except IngestionError:
            raise
        except Exception as e:
            logger.error('CSV ingestion failed', error=str(e), error_type=type(e).__name__, file=str(file_path), exc_info=True)
            raise IngestionError(f'CSV ingestion failed: {str(e)}') from e