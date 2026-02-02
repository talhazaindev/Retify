import os
from functools import lru_cache
from pathlib import Path
from typing import List, Union
from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

load_dotenv()

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8', case_sensitive=False, extra='ignore')
    
    APP_NAME: str = os.getenv('APP_NAME', 'Retify')
    APP_VERSION: str = os.getenv('APP_VERSION', '1.0.0')
    DEBUG: bool = os.getenv('DEBUG', 'False').lower() in ('true', '1', 'yes')
    LOG_LEVEL: str = os.getenv('LOG_LEVEL', 'INFO')
    SECRET_KEY: str = os.getenv('SECRET_KEY', 'change-me-in-production')
    GROQ_API_KEY: str = os.getenv('GROQ_API_KEY', '')
    DATABASE_URL: str = os.getenv('DATABASE_URL', 'duckdb:///./data/warehouse.db')
    POSTGRES_URL: str = os.getenv('POSTGRES_URL', '')
    REDIS_URL: str = os.getenv('REDIS_URL', 'redis://localhost:6379/0')
    MAX_UPLOAD_SIZE: int = int(os.getenv('MAX_UPLOAD_SIZE', '104857600'))
    UPLOAD_DIR: Path = Path(os.getenv('UPLOAD_DIR', './data/uploads'))
    PROCESSED_DIR: Path = Path(os.getenv('PROCESSED_DIR', './data/processed'))
    OUTPUT_DIR: Path = Path(os.getenv('OUTPUT_DIR', './data/output'))
    CLEANED_RESULTS_DIR: Path = Path(os.getenv('CLEANED_RESULTS_DIR', './data/cleaned_results_files'))
    GROQ_MODEL: str = os.getenv('GROQ_MODEL', 'llama-3.1-70b-versatile')
    EMBEDDING_MODEL: str = os.getenv('EMBEDDING_MODEL', 'sentence-transformers/all-mpnet-base-v2')
    MODEL_CACHE_DIR: Path = Path(os.getenv('MODEL_CACHE_DIR', './data/models'))
    FAISS_INDEX_PATH: Path = Path(os.getenv('FAISS_INDEX_PATH', './data/faiss_indexes'))
    EMBEDDING_DIM: int = int(os.getenv('EMBEDDING_DIM', '768'))
    SIMILARITY_THRESHOLD: float = float(os.getenv('SIMILARITY_THRESHOLD', '0.85'))
    ALLOWED_ORIGINS: Union[str, List[str]] = os.getenv('ALLOWED_ORIGINS', 'http://localhost:3000,http://localhost:5173')
    HOST: str = os.getenv('HOST', '0.0.0.0')
    PORT: int = int(os.getenv('PORT', '8000'))

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if isinstance(self.ALLOWED_ORIGINS, str):
            self.ALLOWED_ORIGINS = [origin.strip() for origin in self.ALLOWED_ORIGINS.split(',') if origin.strip()]
        if not isinstance(self.ALLOWED_ORIGINS, list):
            self.ALLOWED_ORIGINS = [str(self.ALLOWED_ORIGINS)]
        self.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        self.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
        self.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        self.CLEANED_RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        self.FAISS_INDEX_PATH.mkdir(parents=True, exist_ok=True)
        self.MODEL_CACHE_DIR.mkdir(parents=True, exist_ok=True)

@lru_cache()
def get_settings() -> Settings:
    return Settings()