from typing import List, Optional
from pydantic import Field, BaseModel


class SearchRequest(BaseModel):
    
    query: str = Field(..., min_length=1, max_length=500, description="Search query across title, abstract, and authors")
    from_: int = Field(default=0, ge=0, alias="from", description="offset for pagination")
    size: int = Field(default=10, ge=1, le=50, description="number of results to return")
    latest_papers: bool = Field(default=False, description="sort by publication date")
    categories: Optional[List[str]] = Field(default=None, description="filter by category")
    
class SearchHit(BaseModel):
    
    arxiv_id: str
    title: str
    authors: Optional[str]
    abstract: Optional[str]
    published_date: Optional[str]
    pdf_url: Optional[str]
    score: float
    highlights: Optional[dict] = None
    chunk_text: Optional[str] = Field(None, description="content of the result chunk")
    chunk_id: Optional[str] = Field(None, description="id of the result chunk")
    section_name: Optional[str] = Field(None, description="section name of the chunk")
    

class SearchResponse(BaseModel):
    
    query: str
    total: int
    hits: List[SearchHit]
    error: Optional[str] = None
    size: int = Field(description="number of the results")
    from_: int = Field(description="offset for pagination", alias="from")
    search_mode: Optional[str] = Field(None, description="search mode: BM25 or vector")
    
    class Config:
        allow_population_by_field_name = True

class HybridSearchRequest(BaseModel):
    
    query: str = Field(..., description="search query", min_length=1, max_length=500)
    from_: int = Field(0, description="offset for pagination", ge=0, alias="from")
    size: int = Field(10, description="number of results to return", le=100, ge=10)
    categories: Optional[List[str]] = Field(None, description="which arxiv categories to filter")
    latest_papers: bool = Field(False, description="sort by publication date instead of relevance")
    min_Score: float = Field(0.0, description="min score threshold for results")
    use_hybrid: bool = Field(True, description="enable hybrid search or not (bm25 + vector)")
    
    class Config:
        allow_population_by_field_name = True
        json_schame_extra = {
            "example": {
                "query": "generative engineering in LLMs",
                "size": 20,
                "categories": ["cs.AI", "cs.LG"],
                "latest_papers": False,
                "use_hybrid": True
            }
        }