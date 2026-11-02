from unittest.mock import MagicMock, patch, mock_open
from pathlib import Path

import pytest

from src2.services.pdf_parser.docling import DoclingParser
from src2.services.pdf_parser.factory import make_pdf_parser_service
from src2.services.pdf_parser.parser import PDFParserService
from src2.schemas.pdf_parser.models import PdfContent, ParserType, PaperSection
from src2.exceptions import PDFParsingException, PDFValidationError


class TestDoclingParser:
    
    @pytest.fixture
    def docling_parser(self):
        return DoclingParser(max_pages=10, max_file_size_mb=10, do_ocr=False)
    
    @pytest.fixture
    def valid_pdf_path(self, path):
        pdf_file = path / "test.pdf"
        pdf_file.write_bytes(b"%PDF-1.4\ntest content")
        return pdf_file
    
    @pytest.fixture
    def empty_pdf_path(self, path):
        pdf_file = path / "empty.pdf"
        pdf_file.write_bytes(b"")
        return pdf_file
    
    @pytest.fixture
    def invalid_pdf_path(self, path):
        pdf_file = path / "invalid.pdf"
        pdf_file.write_bytes(b"Not a PDF file")
        return pdf_file
    
    def test_docling_parser_initialization(self, docling_parser):
        
        assert docling_parser.max_file_size_bytes == 10
        assert docling_parser.max_pages == 10
        assert docling_parser._warm_up_models == False
        
    def test_validate_pdf_valid_file(self, docling_parser, valid_pdf_path):
        
        pass
    
    def test_validate_pdf_empty_file(self, docling_parser, empty_pdf_path):
        
        # response = docling_parser._validate_pdf(empty_pdf_path)
        # assert "PDF file is empty:" in str(response)
        
        with pytest.raises(PDFValidationError) as e:
            docling_parser._validate_pdf(empty_pdf_path)
            
        assert "PDF file is empty:" in str(e.value)
        
    def test_validate_pdf_invalid_header(self, docling_parser, invalid_pdf_path):
        
        with pytest.raises(PDFValidationError) as e:
            docling_parser._validate_pdf(invalid_pdf_path)
            
        assert "file does not have PDF header:" in str(e.value)
        
    def test_validate_pdf_nonexisting_file(self, docling_parser):
        
        nonexisting_path = "/nonexisting/file.pdf"
        
        with pytest.raises(PDFValidationError) as e:
            docling_parser._validate_pdf(nonexisting_path) 
        
        assert "Error validating pdf in"  in str(e.value) 
        
        

class TestPDFParserService:
    
    @pytest.fixture
    def pdf_parser_service(self):
        return PDFParserService(max_file_size_mb=10, max_pages=10)
    
    @pytest.fixture
    def valid_pdf_path(self, path):
        pdf_file = path / "valid.pdf"
        pdf_file.write_bytes(b"%PDF-1.4\ntest content")
        return pdf_file
    
    def test_pdf_parser_service_initialization(self, pdf_parser_service):
        
        assert isinstance(pdf_parser_service.docling_parser, DoclingParser)
        assert pdf_parser_service.docling_parser.max_pages == 10
        assert pdf_parser_service.docling_parser.max_file_size_bytes == 10
        
    @pytest.mark.asyncio
    async def test_parse_pdf_file_not_found(self, pdf_parser_service):
        
        nonexisting_path = "/nonexisting/file.pdf"
        
        with pytest.raises(PDFParsingException) as e:
            pdf_parser_service.parse_pdf(nonexisting_path)
            
        assert "PDF file not found in" in str(e.value)
        

    @pytest.mark.asyncio
    @patch("src2.services.pdf_parser.parser.DoclingParser.parse_pdf")
    async def test_parse_pdf_success(self, mock_parse, pdf_parser_service, valid_pdf_path):
        
        mock_content = PdfContent(
            parser_used=ParserType.DOCLING,
            sections=[],
            figures=[],
            tables=[],
            refrences=[],
            raw_text="test content"
        )
        mock_parse.return_value = mock_content
        
        result = await pdf_parser_service.parse_pdf(valid_pdf_path)
        assert result == mock_content
        mock_parse.assert_called_once_with(valid_pdf_path)
        
    
    @pytest.mark.asyncio
    @patch("src2.services.pdf_parser.parser.DoclingParser.parse_pdf")
    async def test_parse_pdf_no_result(self, mock_parse, pdf_parser_service, valid_pdf_path):
        
        mock_parse.return_value = None
        
        with pytest.raises(PDFParsingException) as e:
            await pdf_parser_service.parse_pdf(valid_pdf_path)
            
        assert "Docling Parser returned no result" in str(e.value)
        
        
    @pytest.mark.asyncio 
    @patch("src2.services.pdf_parser.parser.DoclingParser.parse_pdf")
    async def test_parse_pdf_docling_error(self, mock_parse, pdf_parser_service, valid_pdf_path):
        
        mock_parse.side_effect = Exception("unknown error")
        
        with pytest.raises(PDFParsingException) as e:
            await pdf_parser_service.parse_pdf(valid_pdf_path)
            
        assert "Unknown error" in str(e.value)


    def test_factory_creates_service(self):
        
        service = make_pdf_parser_service()
        
        assert isinstance(service, PDFParserService)
        assert isinstance(service.docling_parser, DoclingParser)
        
    def test_factory_caching(self):
        
        service1 = make_pdf_parser_service()
        service2 = make_pdf_parser_service()
        
        assert service1 is service2