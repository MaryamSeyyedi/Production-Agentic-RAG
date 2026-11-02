from typing import Optional

from src2.config import Settings, get_settings
from src2.services.embeddings.jina_client import JinaEmbeddingClient


def make_embedding_service(settings: Optional[Settings] = None) -> JinaEmbeddingClient:
    
    if settings is None:
        settings = get_settings()
        
    return JinaEmbeddingClient(api_key=settings.jina_api_key)


def make_embedding_client(settings: Optional[Settings] = None) -> JinaEmbeddingClient:
    
    if settings is None:
        settings = get_settings()
        
    return JinaEmbeddingClient(api_key=settings.jina_api_key)
