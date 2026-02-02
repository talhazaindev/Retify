import pickle
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import faiss
import numpy as np
from app.core.config import get_settings
from app.core.logging import get_logger
from app.services.llm.embeddings import EmbeddingService
settings = get_settings()
logger = get_logger(__name__)

class FAISSMatcher:

    def __init__(self, entity_type: str):
        self.entity_type = entity_type
        self.index_path = settings.FAISS_INDEX_PATH / f'{entity_type}_index.faiss'
        self.metadata_path = settings.FAISS_INDEX_PATH / f'{entity_type}_metadata.pkl'
        self.embedding_service = EmbeddingService()
        self.index: Optional[faiss.Index] = None
        self.metadata: List[Dict] = []
        self.threshold = settings.SIMILARITY_THRESHOLD

    def build_index(self, entities: List[Dict[str, any]]) -> None:
        if not entities:
            logger.warning('No entities to index', entity_type=self.entity_type)
            return
        texts = []
        for entity in entities:
            text_parts = []
            for key, value in entity.items():
                if value and isinstance(value, (str, int, float)):
                    text_parts.append(str(value))
            texts.append(' '.join(text_parts))
        if not texts or all((not t or not t.strip() for t in texts)):
            logger.warning('No valid texts for embedding generation', entity_type=self.entity_type)
            return
        logger.info('Generating embeddings', count=len(texts), entity_type=self.entity_type)
        try:
            embeddings = self.embedding_service.generate_embeddings(texts)
        except Exception as e:
            logger.error('Embedding generation failed', error=str(e), entity_type=self.entity_type, exc_info=True)
            raise
        dimension = len(embeddings[0])
        self.index = faiss.IndexFlatL2(dimension)
        embeddings_array = np.array(embeddings).astype('float32')
        self.index.add(embeddings_array)
        self.metadata = entities
        self._save_index()
        logger.info('Index built', entity_type=self.entity_type, size=len(entities))

    def find_matches(self, query_entity: Dict[str, any], top_k: int=5) -> List[Tuple[Dict, float]]:
        if self.index is None:
            self._load_index()
        if self.index is None or len(self.metadata) == 0:
            return []
        text_parts = []
        for key, value in query_entity.items():
            if value and isinstance(value, (str, int, float)):
                text_parts.append(str(value))
        query_text = ' '.join(text_parts)
        query_embedding = self.embedding_service.generate_embedding(query_text)
        query_array = np.array([query_embedding]).astype('float32')
        distances, indices = self.index.search(query_array, top_k)
        matches = []
        for i, (distance, idx) in enumerate(zip(distances[0], indices[0])):
            if idx < len(self.metadata):
                similarity = 1.0 / (1.0 + distance)
                if similarity >= self.threshold:
                    matches.append((self.metadata[idx], similarity))
        return matches

    def create_golden_record(self, entities: List[Dict[str, any]]) -> Dict[str, any]:
        if not entities:
            return {}
        golden = entities[0].copy()
        for entity in entities[1:]:
            for key, value in entity.items():
                if value and (not golden.get(key) or golden.get(key) in [None, '', 'NULL']):
                    golden[key] = value
        return golden

    def _save_index(self) -> None:
        if self.index is None:
            return
        try:
            faiss.write_index(self.index, str(self.index_path))
            with open(self.metadata_path, 'wb') as f:
                pickle.dump(self.metadata, f)
            logger.info('Index saved', path=str(self.index_path))
        except Exception as e:
            logger.error('Failed to save index', error=str(e))

    def _load_index(self) -> None:
        if not self.index_path.exists():
            logger.warning('Index not found', path=str(self.index_path))
            return
        try:
            self.index = faiss.read_index(str(self.index_path))
            with open(self.metadata_path, 'rb') as f:
                self.metadata = pickle.load(f)
            logger.info('Index loaded', path=str(self.index_path), size=len(self.metadata))
        except Exception as e:
            logger.error('Failed to load index', error=str(e))