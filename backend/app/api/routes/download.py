import io
from pathlib import Path
from typing import Optional
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse, Response
from sqlmodel import Session
from app.core.config import get_settings
from app.core.logging import get_logger
from app.database.connection import get_session
from app.models.job import Job
from app.services.warehouse.duckdb_store import DuckDBWarehouse
settings = get_settings()
logger = get_logger(__name__)
router = APIRouter(prefix='/api/download', tags=['download'])
downloads_router = APIRouter(prefix='/api/downloads', tags=['downloads'])

@router.get('/{job_id}')
def download_processed_data(job_id: int, format: str=Query('csv', description='Download format (csv, excel, json) - currently only csv supported'), session: Session=Depends(get_session)):
    logger.info('Download request received', job_id=job_id, format=format)
    job = session.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f'Job {job_id} not found')
    if not job.job_metadata or not job.job_metadata.get('processing_completed'):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Processing not completed. Please wait for processing to finish.')
    table_name = job.job_metadata.get('table_name')
    if not table_name:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Processed data not found. Table name not available.')
    try:
        warehouse = DuckDBWarehouse()
        logger.info('Querying warehouse for download', table_name=table_name, job_id=job_id)
        df = warehouse.conn.execute(f'SELECT * FROM {table_name}').fetchdf()
        if df.empty:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='No data found in warehouse table.')
        logger.info('Data retrieved from warehouse', rows=len(df), columns=list(df.columns), job_id=job_id)
        df_export = df.copy()
        df_export.columns = [str(col).replace('\n', ' ').replace('\r', ' ').replace('"', "'").replace('\t', ' ').strip() for col in df_export.columns]
        for col in df_export.select_dtypes(include=['datetime64']).columns:
            df_export[col] = pd.to_datetime(df_export[col], errors='coerce')
            df_export[col] = df_export[col].dt.strftime('%Y-%m-%d %H:%M:%S')
            df_export[col] = df_export[col].astype(str)
            df_export[col] = df_export[col].replace('NaT', '').replace('nan', '')
        for col in df_export.select_dtypes(include=['int64', 'int32', 'Int32', 'Int64']).columns:
            df_export[col] = df_export[col].astype('Int64')
            df_export[col] = df_export[col].astype(str)
            df_export[col] = df_export[col].replace('<NA>', '').replace('nan', '').replace('None', '')
        for col in df_export.select_dtypes(include=['float64', 'float32']).columns:
            df_export[col] = df_export[col].replace([float('inf'), float('-inf')], pd.NA)
            df_export[col] = df_export[col].astype(str)
            df_export[col] = df_export[col].replace('nan', '').replace('<NA>', '').replace('None', '')
        for col in df_export.select_dtypes(include=['bool']).columns:
            df_export[col] = df_export[col].astype(str)
            df_export[col] = df_export[col].replace('nan', '').replace('None', '')
        for col in df_export.select_dtypes(include=['object']).columns:
            df_export[col] = df_export[col].astype(str)
            df_export[col] = df_export[col].replace('nan', '').replace('None', '<NA>')
            df_export[col] = df_export[col].apply(lambda x: ''.join((char for char in str(x) if ord(char) >= 32 or char in '\n\r\t')) if pd.notna(x) and x != 'nan' and (x != '<NA>') and (x != 'None') else '')
        df_export = df_export.replace(['nan', 'None', '<NA>', 'NaT'], '')
        logger.info('DataFrame cleaned for export', rows=len(df_export), columns=list(df_export.columns), job_id=job_id)
        original_filename = job.filename or 'data'
        filename_base = Path(original_filename).stem
        filename_base = ''.join((c if c.isalnum() or c in '._-' else '_' for c in filename_base))
        filename = f'{filename_base}_cleaned.csv'
        csv_buffer = io.StringIO()
        df_export.to_csv(csv_buffer, index=False, sep=',', quotechar='"', quoting=1, escapechar=None, doublequote=True, lineterminator='\n', na_rep='', date_format='%Y-%m-%d %H:%M:%S', errors='replace')
        csv_content = csv_buffer.getvalue()
        csv_buffer.close()
        try:
            import csv as csv_module
            csv_reader = csv_module.reader(io.StringIO(csv_content))
            list(csv_reader)
            logger.info('CSV validation passed', job_id=job_id)
        except Exception as validation_error:
            logger.warning('CSV validation warning (continuing anyway)', error=str(validation_error), job_id=job_id)
        csv_bytes = csv_content.encode('utf-8-sig', errors='replace')
        logger.info('CSV generated successfully', filename=filename, size_bytes=len(csv_bytes), rows=len(df), columns=len(df.columns), job_id=job_id)
        return Response(content=csv_bytes, media_type='text/csv; charset=utf-8', headers={'Content-Disposition': f'attachment; filename="{filename}"', 'Content-Type': 'text/csv; charset=utf-8'})
    except HTTPException:
        raise
    except Exception as e:
        logger.error('Download failed', job_id=job_id, error=str(e), exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f'Download failed: {str(e)}')

@downloads_router.get('/{filename:path}')
def download_file(filename: str):
    logger.info('File download request received', filename=filename)
    
    exports_dir = Path('data/exports')
    reports_dir = Path('data/reports')
    
    file_path = None
    media_type = 'application/octet-stream'
    
    if (exports_dir / filename).exists():
        file_path = exports_dir / filename
        logger.info('File found in exports directory', filename=filename)
    elif (reports_dir / filename).exists():
        file_path = reports_dir / filename
        logger.info('File found in reports directory', filename=filename)
    else:
        logger.warning('File not found', filename=filename, exports_dir=str(exports_dir), reports_dir=str(reports_dir))
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f'File not found: {filename}'
        )
    
    if not file_path or not file_path.is_file():
        logger.error('File path is invalid or not a file', filename=filename, file_path=str(file_path))
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f'File not found: {filename}'
        )
    
    file_extension = file_path.suffix.lower()
    
    media_types = {
        '.csv': 'text/csv; charset=utf-8',
        '.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        '.xls': 'application/vnd.ms-excel',
        '.json': 'application/json; charset=utf-8',
        '.txt': 'text/plain; charset=utf-8',
        '.pdf': 'application/pdf',
        '.zip': 'application/zip'
    }
    
    media_type = media_types.get(file_extension, 'application/octet-stream')
    
    logger.info('Serving file download', filename=filename, file_path=str(file_path), media_type=media_type, size_bytes=file_path.stat().st_size)
    
    return FileResponse(
        path=str(file_path),
        filename=filename,
        media_type=media_type,
        headers={
            'Content-Disposition': f'attachment; filename="{filename}"'
        }
    )