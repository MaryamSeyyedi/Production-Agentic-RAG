from pathlib import Path
import httpx
import time

import pytest
from unittest.mock import AsyncMock, MagicMock, mock_open, patch

from src2.exceptions import ArxivAPIException, ArxivAPITimeoutError, ArxivParseError, PDFDownloadException, PDFDownloadTimeoutError
from src2.schemas.arxiv.paper import ArxivPaper
from src2.services.arxiv.client import ArxivClient
from src2.services.arxiv.factory import make_arxiv_client
from src2.config import ArxivSettings

class TestArxivClient:
    
    @pytest.fixture
    def arxiv_client(self):
        
        settings = ArxivSettings(
            base_url="https://export.arxiv.org/api/query",
            search_category="cs.AI",
            max_results=10,
            rate_limit_delay=0.1,
            timeout_seconds=5,
            pdf_cache_dir="/tmp/test_arxiv_cache"
        )
        return ArxivClient(settings)
    
    @pytest.fixture
    def mock_arxiv_response(self):
        
        return """<?xml version="1.0" encoding="UTF-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <entry>
            <id>http://arxiv.org/abs/2024.0001v1</id>
            <updated>2024-01-01T00:00:00Z</updated>
            <published>2024-01-01T00:00:00Z</published>
            <title>Test Paper Title</title>
            <summary>Test abstract content</summary>
            <author><name>Test Author</name></author>
            <arxiv:primary_category xmlns:arxiv="http://arxiv.org/schemas/atom" term="cs.AI" scheme="http://arxiv.org/schemas/atom"/>
            <category term="cs.AI" scheme="http://arxiv.org/schemas/atom"/>
            <link title="pdf" href="http://arxiv.org/pdf/2024.0001v1" rel="alternate" type="application/pdf"/>
          </entry>
        </feed>""" 
        
    def test_factory_creates_client(self):
        
        arxiv_client = make_arxiv_client()
        
        assert isinstance(arxiv_client, ArxivClient)
        assert arxiv_client.search_category == "cs.AI"
        assert arxiv_client.max_results == 100
        
    @pytest.mark.asyncio 
    async def test_fetch_papers_sucess(self, arxiv_client, mock_arxiv_response):
        
        with patch("httpx.AsyncClient") as mock_client:
            mock_response = MagicMock()
            mock_response.text = mock_arxiv_response
            mock_response.raise_for_status.return_value = None
            
            mock_client.return_value.__aenter__.return_value.get = AsyncMock(return_value=mock_response)
            
            papers = await arxiv_client.fetch_papers(max_results=1)
            
            assert len(papers) == 1
            assert papers[0].arxiv_id == "2024.0001v1"
            assert papers[0].abstract == "Test abstract content"
            assert papers[0].title == "Test Paper Title"
            assert papers[0].categories == ["cs.AI"]
            assert papers[0].authors == ["Test Author"]
            
            
    @pytest.mark.asyncio 
    async def test_fetch_papers_with_data_filters(self, arxiv_client, mock_arxiv_response):
        
        with patch("httpx.AsyncClient") as mock_client:
            mock_response = MagicMock()
            mock_response.text = mock_arxiv_response
            mock_response.raise_for_status.return_value = None
            
            mock_client.return_value.__aenter__.return_value.get = AsyncMock(return_value=mock_response)
            
            papers = await arxiv_client.fetch_papers(max_results=1, from_date="20240101", to_date="20240131")
            
            assert len(papers) == 1
            
            call_args = mock_client.return_value.__aenter__.return_value.get.call_args[0][0]
            assert "submittedDate:[202401010000+TO+202401312359]" in call_args
            
    @pytest.mark.asyncio 
    async def test_fetch_papers_http_timeout(self, arxiv_client):
        
        with patch("httpx.AsyncClient") as mock_client:
            
            mock_client.return_value.__aenter__.return_value.get = AsyncMock(
                side_effect = httpx.TimeoutException("timeout")
            )
            
            with pytest.raises(ArxivAPITimeoutError) as e:
                await arxiv_client.fetch_papers(max_results=1)
                
            assert "timeout" in str(e.value)
            
    @pytest.mark.asyncio 
    async def test_fetch_papers_http_error(self, arxiv_client):
        
        with patch("httpx.AsyncClient") as mock_client:
            mock_response = MagicMock()
            mock_response.status_code = 500
            
            mock_client.return_value.__aenter__.return_value.get = AsyncMock(
                side_effect=httpx.HTTPStatusError("server error", request=MagicMock(), response=mock_response)
            )
            
            with pytest.raises(ArxivAPIException) as e:
                await arxiv_client.fetch_papers(max_results=1)
                
            assert "error 500" in str(e.value)
    
    @pytest.mark.asyncio
    async def test_fetch_paper_by_id_success(self, arxiv_client, mock_arxiv_response):
        
        with patch("httpx.AsyncClient") as mock_client:
            mock_response = MagicMock()
            mock_response.text = mock_arxiv_response
            mock_response.raise_for_status.return_value = None
            
            mock_client.return_value.__aenter__.return_value.get = AsyncMock(
                return_value = mock_response
            )
            
            paper = arxiv_client.fetch_paper_by_id("2024.0001v1")
            
            assert paper is not None
            assert paper.arxiv_id == "2024.0001v1"
            assert paper.title == "Test Paper Title"
            
    @pytest.mark.asyncio 
    async def test_fetch_paper_by_id_not_found(self, arxiv_client):
        
        empty_response = """<?xml version="1.0" encoding="UTF-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
        </feed>"""
        
        with patch("httpx.AsyncClient") as mock_client:
            mock_response = MagicMock()
            mock_response.text = empty_response
            mock_response.raise_for_status.return_value = None
            
            mock_client.return_value.__aenter__.return_value.get = AsyncMock(return_value=mock_response)
            
            paper = await arxiv_client.fetch_paper_by_id("nonexisting")
            
            assert paper is None
            
    def test_parse_response_invalid_xml(self, arxiv_client):
        
        invalid_xml = "invalid XMl"
        
        with pytest.raises(ArxivParseError) as e:
            arxiv_client._parse_response(invalid_xml)
            
        assert "parsing arxiv XML response failed" in str(e.value) 
        
        
    @pytest.mark.asyncio 
    async def test_download_pdf_cached(self, arxiv_client):
        
        paper = ArxivPaper(
            arxiv_id="2024.0001v1",
            title="Test Paper",
            authors=["Test Author"],
            abstract="Test abstract",
            categories=["cs.AI"],
            published_date="2024-01-01T00:00:00Z",
            pdf_url="http://arxiv.org/pdf/2024.0001v1",
        )
        
        with patch("pathlib.Path.exists", return_value=True):
            pdf_path = await arxiv_client.download_pdf(paper)
            
            assert pdf_path is not None
            assert pdf_path.name == "2024.0001v1.pdf"
            
    def test_rate_limiting(self, arxiv_client):
        
        arxiv_client._last_request_time = time.time() - 1
        
        assert arxiv_client._last_request_time is not None
        assert arxiv_client.rate_limit_delay == 0.1