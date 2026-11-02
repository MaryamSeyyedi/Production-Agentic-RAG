from typing import Optional

from src2.services.agents.agentic_rag import AgenticRAGService
from src2.services.agents.config import GraphConfig
from src2.services.embeddings.jina_client import JinaEmbeddingClient
from src2.services.langfuse.tracer import LangfuseTracer
from src2.services.ollama.client import OllamaClient
from src2.services.opensearch.client import OpenSearchClient


def make_agentic_rag_service(
    opensearch_client: OpenSearchClient,
    embeddings_client: JinaEmbeddingClient,
    ollama_client: OllamaClient,
    langfuse_tracer: Optional[LangfuseTracer] = None,
    top_k: int = 3,
    use_hybrid: bool = True
) -> AgenticRAGService:
    
    config = GraphConfig(
        use_hybrid=use_hybrid,
        top_k=top_k
    )
    
    agentic_rag_service = AgenticRAGService(
        embeddings=embeddings_client,
        opensearch_client=opensearch_client,
        ollama_client=ollama_client,
        langfuse_tracer=langfuse_tracer,
        graph_config=config
    )
    return agentic_rag_service