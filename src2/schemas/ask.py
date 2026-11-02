from pydantic import Field, BaseModel
from typing import List

class AskRequest(BaseModel):
    """Request schema for asking questions about papers"""
    
    question: str = Field(..., description="question to ask about arxiv paper")
    

class PaperSource(BaseModel):
    """schema for paper source information in response"""
    
    arxiv_id: str = Field(..., description="arxiv paper id")
    title: str = Field(..., description="paper title")
    authors: List[str] = Field(..., description="list of paper authors")
    abstract_preview: str = Field(..., description="preview of paper abstract")
    

class AskResponse(BaseModel):
    """response schema for question answering"""
    
    answer: str = Field(..., description="answer of the question")
    sources: List[PaperSource] = Field(..., description="source papers used to answer generation")