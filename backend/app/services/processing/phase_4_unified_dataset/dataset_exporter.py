from typing import Dict, List, Any, Optional
import pandas as pd
from pathlib import Path
from datetime import datetime
from app.core.logging import get_logger

logger = get_logger(__name__)


class DatasetExporter:
    
    def __init__(self):
        self.export_dir = Path('data/exports')
        self.export_dir.mkdir(parents=True, exist_ok=True)
        self.exported_files = []
    
    def export_unified_dataset(
        self,
        unified_df: pd.DataFrame,
        job_ids: List[int],
        export_formats: List[str] = None
    ) -> Dict[str, Any]:
        
        if export_formats is None:
            export_formats = ['csv', 'excel']
        
        logger.info('Phase 4.4: Exporting unified dataset',
                   rows=len(unified_df),
                   columns=len(unified_df.columns),
                   formats=export_formats)
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        job_ids_str = '_'.join(map(str, job_ids))
        base_filename = f"unified_dataset_jobs_{job_ids_str}_{timestamp}"
        
        export_results = {}
        
        if 'csv' in export_formats:
            csv_result = self._export_to_csv(unified_df, base_filename)
            export_results['csv'] = csv_result
        
        if 'excel' in export_formats:
            excel_result = self._export_to_excel(unified_df, base_filename)
            export_results['excel'] = excel_result
        
        if 'json' in export_formats:
            json_result = self._export_to_json(unified_df, base_filename)
            export_results['json'] = json_result
        
        if 'parquet' in export_formats:
            parquet_result = self._export_to_parquet(unified_df, base_filename)
            export_results['parquet'] = parquet_result
        
        logger.info('Dataset export completed',
                   formats_exported=len(export_results),
                   files_created=len(self.exported_files))
        
        return {
            'export_results': export_results,
            'exported_files': self.exported_files,
            'base_filename': base_filename
        }
    
    def _export_to_csv(
        self,
        df: pd.DataFrame,
        base_filename: str
    ) -> Dict[str, Any]:
        
        filename = f"{base_filename}.csv"
        filepath = self.export_dir / filename
        
        try:
            df.to_csv(filepath, index=False)
            
            file_size = filepath.stat().st_size
            
            self.exported_files.append({
                'format': 'csv',
                'filename': filename,
                'filepath': str(filepath),
                'size_bytes': file_size,
                'size_mb': round(file_size / (1024 * 1024), 2)
            })
            
            logger.info('CSV export completed',
                       filename=filename,
                       size_mb=f"{file_size / (1024 * 1024):.2f}")
            
            return {
                'success': True,
                'filename': filename,
                'filepath': str(filepath),
                'size_mb': round(file_size / (1024 * 1024), 2)
            }
        
        except Exception as e:
            logger.error('CSV export failed',
                        filename=filename,
                        error=str(e))
            return {
                'success': False,
                'error': str(e)
            }
    
    def _export_to_excel(
        self,
        df: pd.DataFrame,
        base_filename: str
    ) -> Dict[str, Any]:
        
        filename = f"{base_filename}.xlsx"
        filepath = self.export_dir / filename
        
        try:
            with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
                df.to_excel(writer, sheet_name='Unified Dataset', index=False)
                
                worksheet = writer.sheets['Unified Dataset']
                
                for column in worksheet.columns:
                    max_length = 0
                    column_letter = column[0].column_letter
                    
                    for cell in column:
                        try:
                            if len(str(cell.value)) > max_length:
                                max_length = len(str(cell.value))
                        except:
                            pass
                    
                    adjusted_width = min(max_length + 2, 50)
                    worksheet.column_dimensions[column_letter].width = adjusted_width
            
            file_size = filepath.stat().st_size
            
            self.exported_files.append({
                'format': 'excel',
                'filename': filename,
                'filepath': str(filepath),
                'size_bytes': file_size,
                'size_mb': round(file_size / (1024 * 1024), 2)
            })
            
            logger.info('Excel export completed',
                       filename=filename,
                       size_mb=f"{file_size / (1024 * 1024):.2f}")
            
            return {
                'success': True,
                'filename': filename,
                'filepath': str(filepath),
                'size_mb': round(file_size / (1024 * 1024), 2)
            }
        
        except Exception as e:
            logger.error('Excel export failed',
                        filename=filename,
                        error=str(e))
            return {
                'success': False,
                'error': str(e)
            }
    
    def _export_to_json(
        self,
        df: pd.DataFrame,
        base_filename: str
    ) -> Dict[str, Any]:
        
        filename = f"{base_filename}.json"
        filepath = self.export_dir / filename
        
        try:
            df.to_json(filepath, orient='records', indent=2)
            
            file_size = filepath.stat().st_size
            
            self.exported_files.append({
                'format': 'json',
                'filename': filename,
                'filepath': str(filepath),
                'size_bytes': file_size,
                'size_mb': round(file_size / (1024 * 1024), 2)
            })
            
            logger.info('JSON export completed',
                       filename=filename,
                       size_mb=f"{file_size / (1024 * 1024):.2f}")
            
            return {
                'success': True,
                'filename': filename,
                'filepath': str(filepath),
                'size_mb': round(file_size / (1024 * 1024), 2)
            }
        
        except Exception as e:
            logger.error('JSON export failed',
                        filename=filename,
                        error=str(e))
            return {
                'success': False,
                'error': str(e)
            }
    
    def _export_to_parquet(
        self,
        df: pd.DataFrame,
        base_filename: str
    ) -> Dict[str, Any]:
        
        filename = f"{base_filename}.parquet"
        filepath = self.export_dir / filename
        
        try:
            df.to_parquet(filepath, index=False, compression='snappy')
            
            file_size = filepath.stat().st_size
            
            self.exported_files.append({
                'format': 'parquet',
                'filename': filename,
                'filepath': str(filepath),
                'size_bytes': file_size,
                'size_mb': round(file_size / (1024 * 1024), 2)
            })
            
            logger.info('Parquet export completed',
                       filename=filename,
                       size_mb=f"{file_size / (1024 * 1024):.2f}")
            
            return {
                'success': True,
                'filename': filename,
                'filepath': str(filepath),
                'size_mb': round(file_size / (1024 * 1024), 2)
            }
        
        except Exception as e:
            logger.error('Parquet export failed',
                        filename=filename,
                        error=str(e))
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_statistics(self) -> Dict[str, Any]:
        
        total_size_bytes = sum(f['size_bytes'] for f in self.exported_files)
        
        formats_exported = {}
        for f in self.exported_files:
            fmt = f['format']
            formats_exported[fmt] = formats_exported.get(fmt, 0) + 1
        
        return {
            'total_files_exported': len(self.exported_files),
            'formats_exported': formats_exported,
            'total_size_mb': round(total_size_bytes / (1024 * 1024), 2),
            'export_directory': str(self.export_dir)
        }

