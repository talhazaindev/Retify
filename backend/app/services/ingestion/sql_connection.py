from typing import Any, Dict
import pandas as pd
import sqlalchemy
from app.core.exceptions import IngestionError
from app.core.logging import get_logger
from app.database.connection import get_session
from app.models.job import Job, JobStatus
from app.services.processing.pipeline import ProcessingPipeline
logger = get_logger(__name__)

class SQLConnectionHandler:

    def connect_and_ingest(self, config: Dict[str, Any], job_id: int) -> None:
        try:
            db_type = config.get('db_type', 'postgresql')
            host = config.get('host')
            port = config.get('port', '5432')
            database = config.get('database')
            username = config.get('username')
            password = config.get('password')
            if not all([host, database, username, password]):
                raise IngestionError('Missing required SQL connection parameters')
            if db_type == 'postgresql':
                conn_str = f'postgresql://{username}:{password}@{host}:{port}/{database}'
            elif db_type == 'mysql':
                conn_str = f'mysql+pymysql://{username}:{password}@{host}:{port}/{database}'
            elif db_type == 'sqlserver':
                conn_str = f'mssql+pyodbc://{username}:{password}@{host}:{port}/{database}?driver=ODBC+Driver+17+for+SQL+Server'
            elif db_type == 'oracle':
                conn_str = f'oracle+cx_oracle://{username}:{password}@{host}:{port}/{database}'
            elif db_type == 'sqlite':
                conn_str = f'sqlite:///{database}'
            else:
                raise IngestionError(f'Unsupported database type: {db_type}')
            logger.info('Connecting to SQL database', db_type=db_type, host=host)
            engine = sqlalchemy.create_engine(conn_str)
            inspector = sqlalchemy.inspect(engine)
            tables = inspector.get_table_names()
            if not tables:
                raise IngestionError('No tables found in database')
            table_name = tables[0]
            logger.info('Fetching data from table', table=table_name)
            df = pd.read_sql_table(table_name, engine)
            pipeline = ProcessingPipeline()
            from pathlib import Path
            temp_path = Path(f'/tmp/sql_import_{job_id}.csv')
            df.to_csv(temp_path, index=False)
            session_gen = get_session()
            session = next(session_gen)
            try:
                job = session.get(Job, job_id)
                if job:
                    if job.job_metadata is None:
                        job.job_metadata = {}
                    job.job_metadata.update({'table_name': table_name, 'tables_available': tables})
                    session.add(job)
                    session.commit()
            finally:
                try:
                    session.close()
                except:
                    pass
            pipeline.process_job(job_id, temp_path)
            logger.info('SQL data ingested successfully', rows=len(df))
        except Exception as e:
            logger.error('SQL connection failed', error=str(e))
            raise IngestionError(f'SQL connection failed: {str(e)}') from e