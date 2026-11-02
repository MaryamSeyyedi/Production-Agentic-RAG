import pytest

from src2.config import get_settings
from src2.services.arxiv.factory import make_arxiv_client
from src2.services.opensearch.factory import make_opensearch_client


async def test_arxiv_client():
    
    client = make_arxiv_client()
    papers = client.fetch_papers_with_query("cat:cs.AI", max_results=1)
    
    assert isinstance(papers, list)
    
async def test_opensearch_health():
    
    client = make_opensearch_client()
    health = client.health_check()
    
    assert isinstance(health, bool)
    
def test_settings_loading():
    
    settings = get_settings()
    
    assert hasattr(settings, "app_version")
    assert hasattr(settings, "service_name")
    assert hasattr(settings, "environment")