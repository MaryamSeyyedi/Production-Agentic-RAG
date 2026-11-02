import logging
from pathlib import Path 
from typing import Optional

import pypdfium2 as pdfium

from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption


from src2.exceptions import PDFParsingException, PDFValidationError
from src2.schemas.pdf_parser.models import PaperFigure, PaperTable, PaperSection, ParserType, PdfContent


logger = logging.getLogger(__name__)


class DoclingParser:
    """Docling PDF parser class"""
    
    def __init__(self, max_pages: int = 20, max_file_size_mb: int = 20, do_ocr: bool = False, do_table_structure: bool = True):
        """initialize Docling Document Converter using pipeline options

        Args:
            max_pages (int, optional): max number of pages to process. Defaults to 20.
            max_file_size_mb (int, optional): max file size. Defaults to 20.
            do_ocr (bool, optional): whether to do OCR on scanned PDFs or not. Defaults to False.
            do_table_structure (bool, optional): extract table structures. Defaults to True.
        """
        
        pipeline_options = PdfPipelineOptions(
            do_ocr=do_ocr,
            do_table_structure=do_table_structure
        )
        
        self._converter = DocumentConverter(
            format_options={
                InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)
            }
        )
        self._warmed_up = False
        self.max_pages = max_pages
        self.max_file_size_bytes = max_file_size_mb * 1024 * 1024
        
    def _warm_up_models(self):
        """warm up models with a small document. This happens only once per Docling instance"""
        
        if not self._warmed_up:
            self._warmed_up = True
            
    def _validate_pdf(self, pdf_path: Path) -> bool:
        """validate the PDF including size and page limits

        Args:
            pdf_path (Path): path to the specified PDF file

        Returns:
            bool: whether the file is valid or not
        """
            
        try:
            # check file exists and is not empty
            if pdf_path.stat().st_size == 0:
                logger.error(f"PDF file is empty: {pdf_path}")
                raise PDFValidationError(f"PDF file is empty: {pdf_path}")
            
            # check size limit
            file_size = pdf_path.stat().st_size
            if file_size > self.max_file_size_bytes:
                logger.warning(f"PDF file size {file_size/(1024*1024):.1f} Mb exceeded the file size limit")
                raise PDFValidationError(f"PDF file size {file_size/(1024*1024):.1f} Mb exceeded the file size limit")
            
            # check page number limit
            pdf_doc = pdfium.PdfDocument(str(pdf_path))
            num_pages = len(pdf_doc)
            pdf_doc.close()
            
            if num_pages > self.max_pages:
                logger.warning(f"PDF with {num_pages} page exceeds the max number of pages limit: {self.max_pages}")
                raise PDFValidationError(f"PDF with {num_pages} page exceeds the max number of pages limit: {self.max_pages}")
            
            # check if file starts with PDF header
            with open (pdf_path, "rb") as file:
                header = file.read(8)
                if not header.startswith(b"%PDF-"):
                    logger.warning(f"file does not have PDF header: {pdf_path}")
                    raise PDFValidationError(f"file does not have PDF header: {pdf_path}")
                
            return True
        
        except PDFValidationError as e:
            raise
        except Exception as e:
            logger.error(f"Error validating pdf in {pdf_path}: {str(e)}")
            raise PDFValidationError
    
    
    async def parse_pdf(self, pdf_path) -> Optional[PdfContent]:
        """parse the PDF file using Docling parser

        Args:
            pdf_path (Path): path to the specified PDF file

        Returns:
            PdfContent: parsed PdfContent object or None
        """  
                                
        try:
            self._warm_up_models()
            self._validate_pdf(pdf_path)
            
            result = self._converter.convert(
                source=pdf_path,
                max_num_pages=self.max_pages,
                max_file_size=self.max_file_size_bytes
            )
            document = result.document
            
            sections = []
            current_section = {"title": "Content", "content":""}
            
            for element in document.texts:
                if hasattr(element, "label") and element.label in ["title", "section_header"]:
                    if current_section["content"].strip():
                        sections.append(PaperSection(title=current_section["title"], content=current_section["content"].strip()))
                    current_section = {"title": element.text.strip(), "content": ""}
                else:
                    if hasattr(element, "text") and element.text:
                        current_section["content"] += element.text + "\n"
            
            if current_section["content"].strip():
                sections.append(PaperSection(title=current_section["title"], content=current_section["content"].strip()))
                
            return PdfContent(
                sections=sections,
                figures=[],
                tables=[],
                raw_text = document.export_to_text(),
                refrences=[],
                parser_used=ParserType.DOCLING,
                metadata={
                    "source": "docling",
                    "note": "content extracted from PDF, metadata extracted from arxiv API"
                }
            )
        
        except PDFValidationError as e:
            error = str(e).lower()
            if "too large" in error or "too many" in error:
                logger.info(f"skipping PDF processing because of size/page limits: {e}")
                return None
            else:
                raise
        except Exception as e:
            logger.error(f"failed to parse PDF with Docling: {e}")
            logger.error(f"PDF path: {pdf_path}")
            logger.error(f"PDF size: {pdf_path.stat().st_size} bytes")
            logger.error(f"error type: {type(e).__name__}")

            error = str(e).lower()

            if "not valid" in error:
                logger.error("PDF seems to be corrupted or not a valid PDF file")
                raise PDFParsingException(f"PDF appears to be corrupted or invalid: {pdf_path}")
            elif "timeout" in error:
                logger.error("PDF processing timed out - file may be too complex")
                raise PDFParsingException(f"PDF processing timed out: {pdf_path}")
            elif "memory" in error or "ram" in error:
                logger.error("out of memory - PDF may be too large or complex")
                raise PDFParsingException(f"Out of memory processing PDF: {pdf_path}")
            elif "max_num_pages" in error or "page" in error:
                logger.error(f"PDF with exceeds the max number of pages limit: {self.max_pages}: {e}")
                raise PDFParsingException(
                    f"PDF with exceeds the max number of pages limit: {self.max_pages}: {e}"
                )
            else:
                raise PDFParsingException(f"Failed to parse PDF with Docling: {e}")
