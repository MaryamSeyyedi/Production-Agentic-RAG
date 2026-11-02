import logging
from typing import Optional
from pathlib import Path

from src2.exceptions import PDFParsingException, PDFValidationError
from src2.schemas.pdf_parser.models import PdfContent
from src2.services.pdf_parser.docling import DoclingParser

logger = logging.getLogger(__name__)


class PDFParserService:
    def __init__(self, max_pages: int = 20, max_file_size_mb: int = 20, do_ocr: bool = False, do_table_structure: bool = True) -> None:
        self.docling_parser = DoclingParser(
            max_pages=max_pages,
            max_file_size_mb=max_file_size_mb,
            do_ocr=do_ocr,
            do_table_structure=do_table_structure
        )
        
    async def parse_pdf(self, pdf_path: Path) -> Optional[PdfContent]:
        if not pdf_path.exists():
            logger.error(f"PDF file not found in {pdf_path}")
            raise PDFValidationError(f"PDF file not found in {pdf_path}")
        
        try:
            result = await self.docling_parser.parse_pdf(pdf_path)
            if result:
                logger.info(f"file {pdf_path} sucessfully parsed using Docling Parser")
                return result
            else:
                logger.error(f"Docling Parser returned no result for file {pdf_path}")
                raise PDFParsingException(f"Docling Parser returned no result for file {pdf_path}")
        
        except (PDFParsingException, PDFValidationError):
            raise
        except Exception as e:
            logger.error(f"Unknown error happend during Docling parsing for {pdf_path}: {e}")
            raise PDFParsingException(f"Unknown error happend during Docling parsing for {pdf_path}: {e}")