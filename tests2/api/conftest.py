import pytest
from asgi_lifespan import LifespanManager
from httpx import ASGITransport, AsyncClient
from unittest.mock import MagicMock, patch, AsyncMock

from src2.main import app




@pytest.fixture(scope="session")
def anyio_backend() -> str:
    return "asyncio"

@pytest.fixture
async def client():
    # """Http client for API testing"""
    # async with LifespanManager(app) as manager:
    #     async with AsyncClient(transport=ASGITransport(app=manager.app), base_url="http://test") as client:
    #         yield client
    
    with (
        patch("src2.services.opensearch.factory.make_opensearch_client") as mock_opensearch,
        patch("src2.services.pdf_parser.factory.make_pdf_parser_service") as mock_parser,
        patch("src2.services.arxiv.factory.make_arxiv_client") as mock_arxiv,
        patch("src2.services.ollama.client.OllamaClient") as mock_ollama,
        patch("src2.repositories.paper.PaperRepository.get_by_arxiv_id") as mock_get_by_id,
        patch("src.db.interfaces.postgresql.PostgreSQLDatabase.startup") as mock_startup,
        patch("src.db.interfaces.postgresql.PostgreSQLDatabase.get_session") as mock_get_session,             
    ):
        mock_startup.return_value = None
        
        mock_session = MagicMock()
        mock_get_session.return_value.__enter__.return_value = mock_session
        mock_get_session.return_value.__exit__.return_value = None
        
        mock_get_by_id.return_value = None
        
        mock_opensearch.return_value = AsyncMock()
        mock_ollama.return_value = AsyncMock()
        mock_parser.return_value = AsyncMock()
        mock_arxiv.return_value = AsyncMock()
        
        async with LifespanManager(app) as manager:
            async with AsyncClient(transport=ASGITransport(app=manager.app), base_url="http://test") as client:
                yield client