from functools import lru_cache

from src2.config import get_settings, Settings
from src2.services.ollama.client import OllamaClient


@lru_cache(maxsize=1)
def make_ollama_client() -> OllamaClient:
    
    settings = get_settings()
    return OllamaClient(settings=settings)