from pydantic import BaseModel, Field
from typing import List, Optional


class RAGResponse(BaseModel):
    
    answer: str = Field(description="the answer based on papers")
    sources: List[str] = Field(default_factory=list, description="list of pdf urls of the papers that were used in generating answer")
    confidence: Optional[str] = Field(default=None, description="confidence level based on papers relevance ")
    citations: Optional[List[str]] = Field(default=None, description="arxiv IDs or papers titles refrenced in answer")