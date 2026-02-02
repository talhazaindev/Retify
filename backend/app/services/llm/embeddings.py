import os
from pathlib import Path
from typing import List
os.environ['TOKENIZERS_PARALLELISM'] = 'false'
os.environ['OMP_NUM_THREADS'] = '1'
from sentence_transformers import SentenceTransformer
from app.core.config import get_settings
from app.core.logging import get_logger
settings = get_settings()
logger = get_logger(__name__)

class EmbeddingService:
    _instance = None
    _model = None
    _loading = False

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        pass

    def _get_model_cache_path(self) -> Path:
        model_name = settings.EMBEDDING_MODEL.replace('/', '_')
        cache_path = settings.MODEL_CACHE_DIR / model_name
        return cache_path

    def preload_model(self) -> None:
        if EmbeddingService._model is not None:
            return
        if EmbeddingService._loading:
            return
        EmbeddingService._loading = True
        try:
            self._load_model()
        finally:
            EmbeddingService._loading = False

    def _load_model(self) -> None:
        try:
            os.environ['SENTENCE_TRANSFORMERS_HOME'] = str(settings.MODEL_CACHE_DIR)
            os.environ['HF_HOME'] = str(settings.MODEL_CACHE_DIR)
            os.environ['TRANSFORMERS_CACHE'] = str(settings.MODEL_CACHE_DIR)
            cache_path = self._get_model_cache_path()
            model_files_exist = cache_path.exists() and any(((cache_path / f).exists() for f in ['config.json', 'modules.json', '1_Pooling', '2_Dense'] if (cache_path / f).exists() or any((cache_path / 'modules').glob('*') if (cache_path / 'modules').exists() else False)))
            has_model_file = any(((cache_path / f).exists() for f in ['model.safetensors', 'pytorch_model.bin', 'model.bin']))
            if cache_path.exists() and (model_files_exist or has_model_file):
                logger.info('Loading model from cache', cache_path=str(cache_path), model=settings.EMBEDDING_MODEL)
                try:
                    EmbeddingService._model = SentenceTransformer(str(cache_path), device='cpu')
                    logger.info('Model loaded from cache successfully', cache_path=str(cache_path))
                    return
                except Exception as e:
                    logger.warning('Failed to load from cache, will download', error=str(e), cache_path=str(cache_path))
            logger.info('Downloading embedding model at startup', model=settings.EMBEDDING_MODEL)
            EmbeddingService._model = SentenceTransformer(settings.EMBEDDING_MODEL, cache_folder=str(settings.MODEL_CACHE_DIR), device='cpu')
            cache_path.mkdir(parents=True, exist_ok=True)
            try:
                EmbeddingService._model.save(str(cache_path))
                logger.info('Model downloaded and cached', cache_path=str(cache_path))
            except Exception as e:
                logger.warning("Could not save model to custom cache location, but it's cached by sentence-transformers", error=str(e), cache_path=str(cache_path))
        except Exception as e:
            logger.error('Failed to load embedding model', error=str(e), exc_info=True)
            raise

    @property
    def model(self) -> SentenceTransformer:
        if EmbeddingService._model is None:
            logger.warning('Model not preloaded, loading now (this should not happen during normal flow)')
            self.preload_model()
            if EmbeddingService._model is None:
                raise RuntimeError('Failed to load embedding model')
        return EmbeddingService._model

    def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        try:
            valid_texts = [str(t) if t is not None else '' for t in texts]
            embeddings = self.model.encode(valid_texts, show_progress_bar=False, convert_to_numpy=True, normalize_embeddings=True, batch_size=32, device='cpu')
            return embeddings.tolist()
        except Exception as e:
            logger.error('Embedding generation failed', error=str(e), text_count=len(texts), exc_info=True)
            raise

    def generate_embedding(self, text: str) -> List[float]:
        return self.generate_embeddings([text])[0]