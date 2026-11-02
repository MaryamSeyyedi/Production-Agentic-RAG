import asyncio
import time
from pathlib import Path
import pytest

from unittest.mock import AsyncMock, MagicMock, patch

from src2.exceptions import MetadataFetchingException, PipelineException
from src2.schemas.arxiv.paper import ArxivPaper
from src2.schemas.pdf_parser.models import ParserType, PdfContent
from src2.services.arxiv.client import ArxivClient
from src2.services.metadata_fetcher import MetadataFetcher, make_metadata_fetcher
from src2.services.pdf_parser.parser import PDFParserService


class TestMetadataFetcher:
    
    @pytest.fixture
    def mock_arxiv_client(self):
        arxiv_client = MagicMock(spec=ArxivClient)
        return arxiv_client
        
    @pytest.fixture
    def mock_pdf_parser(self):
        pdf_parser = MagicMock(spec=PDFParserService)
        return pdf_parser
    
    @pytest.fixture
    def metadata_fetcher(self, mock_arxiv_client, mock_pdf_parser, path):
        metadata_fetcher = MetadataFetcher(
            arxiv_client=mock_arxiv_client,
            pdf_parser=mock_pdf_parser,
            pdf_cache_dir=path,
            max_concurrent_downloads=2,
            max_concurrent_parsing=1
        )
        return metadata_fetcher
        
    @pytest.fixture
    def mock_arxiv_papers(self):
        
        return [
            ArxivPaper(
                arxiv_id="2024.0001v1",
                title="Test Paper 1",
                authors=["Author 1"],
                abstract="Abstract 1",
                categories=["cs.AI"],
                published_date="2024-01-01T00:00:00Z",
                pdf_url="http://arxiv.org/pdf/2024.0001v1",
            ),
            ArxivPaper(
                arxiv_id="2024.0002v1",
                title="Test Paper 2",
                authors=["Author 2"],
                abstract="Abstract 2",
                categories=["cs.AI"],
                published_date="2024-01-02T00:00:00Z",
                pdf_url="http://arxiv.org/pdf/2024.0002v1",
            ),
        ]
        
    @pytest.fixture
    def mock_pdf_content(self):
        return PdfContent(
            raw_text="Sample PDF content", sections=[], tables=[], figures=[], parser_used=ParserType.DOCLING, metadata={}
        )
        
        
    def test_metedata_fetcher_initialization(self, metadata_fetcher, path):
        
        assert metadata_fetcher.max_concurrent_downloads == 2
        assert metadata_fetcher.max_concurrent_parsing == 1
        assert metadata_fetcher.pdf_cache_dir == path
        
    @pytest.mark.asyncio 
    async def test_empty_papers_list(self, metadata_fetcher):
        
        result = await metadata_fetcher.fetch_and_process_papers(max_results=0, process_pdfs=False, store_to_db=False)
        
        assert result["papers_fetched"] == 0
        assert result["pdfs_downloaded"] == 0
        assert result["pdfs_parsed"] == 0
        assert len(result["errors"]) == 0
        
    # @pytest.mark.asyncio
    # async def test_rate_limiting(self, metadata_fetcher):
        
    #     metadata_fetcher.arxiv_client.fetch_papers = AsyncMock(return_value=[])
            
    #     start_time = time.time()
    #     await metadata_fetcher.fetch_and_process_papers(max_results=1)
    #     end_time = time.time()
        
    #     assert end_time - start_time < 1.0
    