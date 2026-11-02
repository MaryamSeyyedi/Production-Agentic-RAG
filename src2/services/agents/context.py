from typing import Optional, TYPE_CHECKING
from dataclasses import dataclass

from langfuse._client.span import LangfuseSpan

from src2.services.embeddings.jina_client import JinaEmbeddingClient
from src2.services.langfuse.client import LangfuseTracer
from src2.services.ollama.client import OllamaClient
from src2.services.opensearch.client import OpenSearchClient


@dataclass
class Context:
    
    embeddings_client: JinaEmbeddingClient
    opensearch_client: OpenSearchClient
    ollama_client: OllamaClient
    langfuse_tracer: LangfuseTracer
    model_name: str = "llama3.2:1b"
    temperature: float = 0.0
    top_k: int = 3
    trace: Optional["LangfuseSpan"] = None
    langfuse_enabled: bool = False
    max_retrieval_attempts: int = 2
    guardrail_threshold: int = 60
