from typing import Any, Dict, List, Optional
import pandas as pd
from app.core.logging import get_logger
from app.database.connection import get_duckdb_connection
logger = get_logger(__name__)

class DuckDBWarehouse:

    def __init__(self):
        self.conn = get_duckdb_connection()

    def create_table_from_dataframe(self, table_name: str, df: pd.DataFrame, primary_key: str | None=None) -> None:
        try:
            logger.info('Creating table from dataframe', table=table_name, columns=list(df.columns), rows=len(df))
            columns = []
            for col in df.columns:
                dtype = df[col].dtype
                if pd.api.types.is_integer_dtype(dtype):
                    sql_type = 'INTEGER'
                elif pd.api.types.is_float_dtype(dtype):
                    sql_type = 'DOUBLE'
                elif pd.api.types.is_datetime64_any_dtype(dtype):
                    sql_type = 'TIMESTAMP'
                elif pd.api.types.is_bool_dtype(dtype):
                    sql_type = 'BOOLEAN'
                else:
                    sql_type = 'VARCHAR'
                col_def = f'"{col}" {sql_type}'
                if primary_key and col == primary_key:
                    col_def += ' PRIMARY KEY'
                columns.append(col_def)
            create_sql = f"\n                CREATE TABLE IF NOT EXISTS {table_name} (\n                    {', '.join(columns)}\n                )\n            "
            self.conn.execute(create_sql)
            logger.info('Table created successfully', table=table_name, columns=len(df.columns), column_names=list(df.columns))
        except Exception as e:
            logger.error('Table creation failed', table=table_name, error=str(e), columns=list(df.columns) if not df.empty else [], exc_info=True)
            raise

    def create_tables(self) -> None:
        logger.warning('create_tables() called - consider using create_table_from_dataframe() for dynamic schema')

    def insert_dataframe(self, table_name: str, df: pd.DataFrame, if_exists: str='append', primary_key: str | None=None) -> None:
        try:
            if df.empty:
                logger.warning('Empty dataframe, skipping insert', table=table_name)
                return
            if primary_key and primary_key in df.columns:
                duplicates = df[df.duplicated(subset=[primary_key], keep=False)]
                if len(duplicates) > 0:
                    logger.warning('Duplicate primary key values detected, will not use primary key constraint', table=table_name, primary_key=primary_key, duplicate_count=len(duplicates), duplicate_values=list(duplicates[primary_key].unique())[:5])
                    primary_key = None
            table_exists = self._table_exists(table_name)
            if table_exists:
                try:
                    existing_columns = self.conn.execute(f"SELECT column_name FROM information_schema.columns WHERE table_name = '{table_name}' ORDER BY ordinal_position").fetchdf()['column_name'].tolist()
                    df_columns = list(df.columns)
                    if set(existing_columns) != set(df_columns):
                        logger.warning('Column mismatch detected - dropping and recreating table', table=table_name, existing=existing_columns, dataframe=df_columns)
                        self.conn.execute(f'DROP TABLE IF EXISTS {table_name}')
                        table_exists = False
                    elif if_exists == 'replace':
                        self.conn.execute(f'DELETE FROM {table_name}')
                except Exception as e:
                    logger.warning('Could not check table schema, dropping and recreating', error=str(e), table=table_name)
                    self.conn.execute(f'DROP TABLE IF EXISTS {table_name}')
                    table_exists = False
            if not table_exists:
                self.create_table_from_dataframe(table_name, df, primary_key)
            try:
                self.conn.register('temp_df', df)
                self.conn.execute(f'INSERT INTO {table_name} SELECT * FROM temp_df')
                self.conn.unregister('temp_df')
            except Exception as insert_error:
                error_str = str(insert_error)
                logger.warning('Insert failed, attempting to fix', table=table_name, error=error_str, df_columns=list(df.columns))
                try:
                    self.conn.unregister('temp_df')
                except:
                    pass
                if any((keyword in error_str for keyword in ['PRIMARY KEY', 'UNIQUE constraint', 'Constraint Error', 'Binder Error', 'has', 'columns but', 'values were supplied'])):
                    logger.info('Recreating table to fix constraint or schema mismatch', table=table_name)
                    self.conn.execute(f'DROP TABLE IF EXISTS {table_name}')
                    self.create_table_from_dataframe(table_name, df, primary_key=None)
                    self.conn.register('temp_df', df)
                    self.conn.execute(f'INSERT INTO {table_name} SELECT * FROM temp_df')
                    self.conn.unregister('temp_df')
                else:
                    raise
            logger.info('Data inserted successfully', table=table_name, rows=len(df))
        except Exception as e:
            logger.error('Insert failed', table=table_name, error=str(e), df_columns=list(df.columns) if not df.empty else [], exc_info=True)
            raise

    def _table_exists(self, table_name: str) -> bool:
        try:
            result = self.conn.execute(f"SELECT COUNT(*) FROM information_schema.tables WHERE table_name = '{table_name}'").fetchone()
            return result[0] > 0 if result else False
        except:
            try:
                self.conn.execute(f'SELECT 1 FROM {table_name} LIMIT 1')
                return True
            except:
                return False

    def query(self, sql: str) -> List[Dict[str, Any]]:
        try:
            result = self.conn.execute(sql).fetchdf()
            return result.to_dict('records')
        except Exception as e:
            logger.error('Query failed', sql=sql[:100], error=str(e))
            raise

    def get_schema_info(self) -> Dict[str, Any]:
        tables = self.conn.execute('SHOW TABLES').fetchdf()
        schema_info = {}
        for table in tables['name']:
            columns = self.conn.execute(f'DESCRIBE {table}').fetchdf()
            schema_info[table] = {'columns': columns.to_dict('records')}
        return schema_info