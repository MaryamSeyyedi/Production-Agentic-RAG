from pydantic import Field, BaseModel
from typing import List, Dict

class JinaEmbeddingRequest(BaseModel):
    """request model for jina embedding API"""
    
    model: str = "jina-embedding-v3"
    task: str = "retrieval.passage"  # or "retrieval.query" for queries
    dimensions: int = 1024
    late_chunking: bool = False
    embedding_type: str = "float"
    input: List[str]
    
class JinaEmbeddingResponse(BaseModel):
    """response model for jina embedding API"""
    
    model: str
    usage: Dict[str, int]
    object: str = "list"
    data: List[Dict]
    
    
    