from pydantic import Field, BaseModel
from typing import List, Any, Dict

from src2.config import get_settings, Settings


class GraphConfig(BaseModel):
    
    settings: Settings = Field(default_factory=get_settings)
    model: str = "llama3.2:1b"
    top_k: int = 3
    use_hybrid: bool = True
    metadata: Dict[str, Any] = {}
    enable_tracing: bool = True
    max_retrieval_attempts: int = 2
    guardrail_threshold: int = 60
    temperature: float = 0.0
    