from pydantic import BaseModel, Field
from typing import List, Optional

class AskRequest(BaseModel):
    
    query: str = Field(..., description="user question", min_length=1, max_length=500)
    top_k: int = Field(3, description="number of top chunks to retrieval", ge=1, le=10)
    use_hybrid: bool = Field(True, description="use hybrid search (BM25 + vector) or not")
    model: str = Field("llama3.2:1b", description="madel to use for answer generation")
    categories: Optional[List[str]] = Field(None, description="filter by arxiv categories")
    
    class Config:
        json_schema_extra = {
            "example":{
                "query": "what is generative AI",
                "top_k": 5,
                "use_hybrid": True,
                "model": "llama3.2:1b",
                "categories": ["cs.AI", "cs.LG"]
            }
        }
        
class AskResponse(BaseModel):
    
    query: str = Field(..., description="user question")
    answer: str = Field(..., description="the answer that LLM generated")
    sources: List[str] = Field(..., description="pdf URLs of the source papers")
    chunks_used: int = Field(..., description="number of chunks used for answer generation")
    search_mode: str = Field(..., description="serach mode: BM25 or hubrid (Bm25 + vector)")
    
    class Config:
        json_schema_extra = {
            "example": {
                "query":"what is generative AI",
                "answer": "it's a kind of ...",
                "sources": ["https://arxiv.org/pdf/1706.03762.pdf", "https://arxiv.org/pdf/1810.04805.pdf"],
                "chunks_used": 3,
                "search_mode": "hybrid"
            }
        }
    
    
class AgenticAskResponse(AskResponse):
    
    trace_id: Optional[str] = Field(None, description="langfuse trace id for debugging")
    retrieval_attempts: int = Field(..., description="number of document retrieval attempts")
    reasoning_steps: List[str] = Field(..., description="agent's decision making steps")
    
    class Config:
        json_schema_extra = {
            "example":{
                "query": "what is a transformer in deep learning",
                "answer": "transformers are neural networks ...",
                "sources": ["https://arxiv.org/pdf/1706.03762.pdf"],
                "chunks_used": 4,
                "search_mode": "hybrid",
                "trace_id": "abcghfijk1234",
                "retrieval_attempts": 1,
                "reasoning_steps": [
                    "decided to retrieve relevant steps",
                    "retrieved docs from db",
                    "generated answer from retrieved relevant docs"
                ]
            }
        }
        
        
class FeedbackRequest(BaseModel):
    
    """user's feedback on RAG answer"""
    
    trace_id: str = Field(..., description="langfuse trace id")
    score: float = Field(..., description="user's feedback score (-1 to 1)", ge=-1, le=1)
    comment: Optional[str] = Field(None, description="user's comment on answer", max_length=1000)
    
    class Config:
        json_schema_extra = {
            "example":{
                "trace_id": "abcghfijk1234",
                "score": "0.4",
                "comment": "the answer was accurate but not comprehensive"
            }
        }
        
class FeedbackResponse(BaseModel):
    
    message: str = Field(..., description="status message")
    success: bool = Field(..., description="feedback was received successfully or not")
    
    class Config:
        json_schema_extra = {
            "example": {
                "message": "feedback received successfully",
                "success": True
            }
        }
    
    