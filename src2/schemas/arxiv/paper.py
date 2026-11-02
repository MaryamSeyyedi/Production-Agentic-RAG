from pydantic import Field, BaseModel
from datetime import datetime
from uuid import UUID
from typing import Any, List, Optional, Dict


class PaperBase(BaseModel):
    arxiv_id: str = Field(..., description="arxiv paper id")
    title: str = Field(..., description="paper title")
    authors: List[str] = Field(..., description="list of authors")
    abstract: str = Field(..., description="paper abstract")
    categories: List[str] = Field(..., description="paper categories")
    published_date: datetime = Field(..., description="paper publication date")
    pdf_url: str = Field(..., description="paper PDF URL")


class ArxivPaper(BaseModel):
    arxiv_id: str = Field(..., description="arxiv paper id")
    title: str = Field(..., description="paper title")
    authors: List[str] = Field(..., description="list of authors")
    abstract: str = Field(..., description="paper abstract")
    categories: List[str] = Field(..., description="paper categories")
    published_date: str = Field(..., description="paper publication date")
    pdf_url: str = Field(..., description="paper PDF URL")
    
        
class PaperCreate(PaperBase):
    """schema for creating a paper with optional parsed content"""
    
    raw_text: Optional[str] = Field(None, description="full raw text of the pdf")
    sections: Optional[List] = Field(None, description="list of sections with titles and content")
    refrences: Optional[Dict[str, Any]] = Field(None, description="list of refrences if extracted")
    
    parser_used: Optional[str] = Field(None, description="parser name (DOCLING, ...)")
    parser_metadata: Optional[Dict[str, Any]] = Field(None, description="parser metadata")
    pdf_processed: Optional[bool] = Field(False, description="pdf is successfully processed or not")
    pdf_processing_date: Optional[datetime] = Field(None, description="when pdf is processed")


class PaperResponse(PaperBase):
    """schema for paper API responses with all content"""
    
    id: UUID
    
    raw_text: Optional[str] = Field(None, description="full raw text of the pdf")
    sections: Optional[List] = Field(None, description="list of sections with titles and content")
    refrences: Optional[Dict[str, Any]] = Field(None, description="list of refrences if extracted")
    
    parser_used: Optional[str] = Field(None, description="parser name (DOCLING, ...)")
    parser_metadata: Optional[Dict[str, Any]] = Field(None, description="parser metadata")
    pdf_processed: Optional[bool] = Field(False, description="pdf is successfully processed or not")
    pdf_processing_date: Optional[datetime] = Field(None, description="when pdf is processed") 
    
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class PaperSerachResponse(BaseModel):
    papers: List[PaperResponse]
    total: int
