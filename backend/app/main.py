from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.database.connection import init_db
from app.api.routes import chat, download, evaluation, fix_review, insights, jobs, preview, relationships, schema, semantic
settings = get_settings()
setup_logging(settings.LOG_LEVEL)

@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.core.logging import get_logger
    logger = get_logger(__name__)
    
    init_db()
    
    try:
        from app.services.llm.embeddings import EmbeddingService
        logger.info('Preloading embedding model at startup')
        embedding_service = EmbeddingService()
        embedding_service.preload_model()
        logger.info('Embedding model preloaded successfully')
    except Exception as e:
        logger.warning('Failed to preload embedding model at startup, will load on first use', error=str(e))
    
    yield
    
    pass
app = FastAPI(title=settings.APP_NAME, version=settings.APP_VERSION, description='Retail Data Unification Platform - Full-stack retail data ingestion, cleaning, and insights system', lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.ALLOWED_ORIGINS, allow_credentials=True, allow_methods=['*'], allow_headers=['*'])
app.include_router(jobs.router)
app.include_router(insights.router)
app.include_router(schema.router)
app.include_router(fix_review.router)
app.include_router(preview.router)
app.include_router(relationships.router)
app.include_router(chat.router)
app.include_router(download.router)
app.include_router(download.downloads_router)
app.include_router(semantic.router)
app.include_router(evaluation.router)

@app.get('/')
def root():
    return {'name': settings.APP_NAME, 'version': settings.APP_VERSION, 'status': 'running'}

@app.get('/health')
def health():
    return {'status': 'healthy'}