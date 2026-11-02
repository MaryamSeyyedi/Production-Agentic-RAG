from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from enum import Enum

class ParserType(str, Enum):
    """PDF parser types"""
    
    DOCLING = "docling"
    GROBID = "grobid"
    
class PaperSection(BaseModel):
    """represent a section of the paper"""
    
    title: str = Field(..., description="title of the section")
    content: str = Field(..., description="content of the section")
    level: int = Field(default=1, description="section hierarchy level")
    

class PaperFigure(BaseModel):
    """represent a figure in the paper"""
    
    id: str = Field(..., description="figure id")
    caption: str = Field(..., description="figure caption")
    

class PaperTable(BaseModel):
    """represent a table in the paper"""
    
    id: str = Field(..., description="table id")
    caption: str = Field(..., description="table caption")
    
    
class PdfContent(BaseModel):
    """PDF content extracted by parser"""
    
    parser_used: ParserType = Field(..., description="parser used for extraction")
    sections: List[PaperSection] = Field(default_factory=list, description="sections of the paper")
    figures: List[PaperFigure] = Field(default_factory=list, description="figures of the paper")
    tables: List[PaperTable] = Field(default_factory=list, description="tables of the table")
    refrences: List[str] = Field(default_factory=list, description="refrences of the paper")
    raw_text: str = Field(..., description="full extracted text")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="parser metadata")
    
    
class ArxivMetadata(BaseModel):
    """paper metadata from arxiv API"""
    
    title: str = Field(..., description="paper title from arxiv")
    authors: List[str] = Field(..., description="authors from arxiv")
    abstract: str = Field(..., description="abstract from arxiv")
    arxiv_id: str = Field(..., description="arxiv id")
    categories: List[str] = Field(..., description="arxiv categories")
    pdf_url: str = Field(..., description="paper pdf download url")
    published_date: str = Field(..., description="publication date")
    

class ParsedPaper(BaseModel):
    """paper data = pdf content + arxiv metadata"""
    
    pdf_content: PdfContent = Field(..., description="content extracted from pdf")
    arxiv_metadata: ArxivMetadata = Field(..., description="metadata from arxiv api")