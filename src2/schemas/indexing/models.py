from pydantic import BaseModel, Field
from typing import Optional


class ChunkMetadata(BaseModel):
    """metadata for a text chunk"""
    
    chunk_index: int
    start_char: int
    end_char: int
    word_count: int
    overlap_with_previous: int
    overlap_with_next: int
    section_title: Optional[str] = None
    
    
class TextChunk(BaseModel):
    """a chunk of text with metadata"""
    
    text: str
    metadata: ChunkMetadata
    paper_id: str
    arxiv_id: str