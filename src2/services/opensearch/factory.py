from functools import lru_cache
from typing import Optional

from src2.config import get_settings, Settings
from src2.services.opensearch.client import OpenSearchClient

@lru_cache(maxsize=1)
def make_opensearch_client(settings: Optional[Settings] = None) -> OpenSearchClient:
    
    settings = get_settings()
    return OpenSearchClient(host=settings.opensearch.host, settings=settings)
    
  

def make_opensearch_client_fresh(settings: Optional[Settings] = None, host: Optional[str] = None) -> OpenSearchClient:
    
    settings = get_settings()
    host = settings.opensearch.host or host
    return OpenSearchClient(host=host, settings=settings)