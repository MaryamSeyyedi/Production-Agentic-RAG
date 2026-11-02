from functools import lru_cache

from src2.config import get_settings
from src2.services.pdf_parser.parser import PDFParserService


@lru_cache(maxsize=1)
def make_pdf_parser_service() -> PDFParserService:
    """factory function to create a PDF parser service"""
    
    settings = get_settings()
    
    return PDFParserService(
        max_pages=settings.pdf_parser.max_pages,
        max_file_size_mb=settings.pdf_parser.max_file_size_mb,
        do_ocr=settings.pdf_parser.do_ocr,
        do_table_structure=settings.pdf_parser.do_table_structure
    )
    

def reset_pdf_parser() -> None:
    """reset the cache pdf parser using lru_cache"""
    make_pdf_parser_service.cache_clear()