from src2.services.arxiv.client import ArxivClient
from src2.config import get_settings


def make_arxiv_client() -> ArxivClient:
    
    settings = get_settings()
    client = ArxivClient(settings=settings.arxiv)
    
    return client