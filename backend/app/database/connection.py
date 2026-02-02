from contextlib import contextmanager
from typing import Generator
import duckdb
from sqlmodel import SQLModel, Session, create_engine
from app.core.config import get_settings
from app.models.batch import Batch
settings = get_settings()
_duckdb_conn: duckdb.DuckDBPyConnection | None = None

def get_duckdb_connection() -> duckdb.DuckDBPyConnection:
    global _duckdb_conn
    if _duckdb_conn is None:
        db_path = settings.DATABASE_URL.replace('duckdb:///', '')
        _duckdb_conn = duckdb.connect(db_path)
    return _duckdb_conn
engine = create_engine('sqlite:///./data/jobs.db', connect_args={'check_same_thread': False})

def init_db() -> None:
    SQLModel.metadata.create_all(engine)

def get_session() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session