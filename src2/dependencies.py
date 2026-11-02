from src2.db.interfaces.base import BaseDatabase
from src2.config import Settings

from sqlalchemy.orm import Session
from functools import lru_cache
from fastapi import Request, Depends
from typing import Generator, Annotated, Optional

from src2.services.embeddings.jina_client import JinaEmbeddingClient
from src2.services.arxiv.client import ArxivClient
from src2.services.ollama.client import OllamaClient
from src2.services.pdf_parser.parser import PDFParserService
from src2.services.opensearch.client import OpenSearchClient
from src2.db.interfaces.base import BaseDatabase
from src2.services.cache.client import CacheClient
from src2.services.langfuse.client import LangfuseTracer
from src2.services.telegram.bot import TelegramBot
from src2.services.agents.agentic_rag import AgenticRagService
from src2.services.agents.factory import make_agentic_rag_service

@lru_cache 
def get_settings() -> Settings:
    """get app settings"""
    return Settings()

def get_request_settings(request: Request) -> Settings:
    """get settings from the request state"""
    return request.app.state.settings

def get_database(request: Request) -> BaseDatabase:
    return request.app.state.database

def get_db_session(database: Annotated[BaseDatabase, Depends(get_database)]) -> Generator[Session, None, None]:
    """get db session"""
    with database.get_session() as session:
        yield session
        
def get_pdf_parser_service(request: Request):
    """get pdf parser service from app state"""
    return None

def get_opensearch_client(request: Request):
    """get opensearch service from app state"""
    return request.app.state.opensearch_client

def get_llm_service(request: Request):
    """get llm service from app state"""
    return None

def get_embeddings_service(request: Request):
    """get embeddings service from request state"""
    return request.app.state.embedding_service

def get_arxiv_client(request: Request):
    """get arxiv client from request data"""
    return request.app.state.arxiv_client

def get_ollama_Client(request: Request):
    """get ollama client from request data"""
    return request.app.state.ollama_client

def get_langfuse_tracer(request: Request) -> LangfuseTracer:
    """get langfuse tracer from request data"""
    return request.app.state.langfuse_tracer

def get_cache_client(request: Request) -> CacheClient | None:
    """get cache client from request data"""
    return request.app.state.cache_client

def get_telegram_service(request: Request) -> Optional[TelegramBot]:
    """get telegram service from request data"""
    return request.app.state.telegram_service



SettingsDep = Annotated[Settings, Depends(get_settings)]
DatabaseDep = Annotated[BaseDatabase, Depends(get_database)]
SessionDep = Annotated[Session, Depends(get_db_session)]
PDFParserServiceDep = Annotated[PDFParserService, Depends(get_pdf_parser_service)]
OpenSearchDep = Annotated[OpenSearchClient, Depends(get_opensearch_client)]
# LLMServiceDep = Annotated[object, Depends(get_llm_service)]
EmbeddingsDep = Annotated[JinaEmbeddingClient, Depends(get_embeddings_service)]
ArxivDep = Annotated[ArxivClient, Depends(get_arxiv_client)]
OllamaDep = Annotated[OllamaClient, Depends(get_ollama_Client)]
CacheDep = Annotated[CacheClient | None, Depends(get_cache_client)]
LangfuseDep = Annotated[LangfuseTracer, Depends(get_langfuse_tracer)]
TelegramDep = Annotated[Optional[TelegramBot], Depends(get_telegram_service)]



def get_agentic_rag_service(
    opensearch: OpenSearchDep,
    ollama: OllamaDep,
    embeddings: EmbeddingsDep,
    langfuse: LangfuseDep,
    settings: Annotated[Settings, Depends(get_settings)]
) -> AgenticRagService:
    
    return make_agentic_rag_service(
        opensearch_client=opensearch,
        ollama_client=ollama,
        embeddings_client=embeddings,
        langfuse_tracer=langfuse,
        model=settings.ollama_model
    )
    
AgenticRagDep = Annotated[AgenticRagService, Depends(make_agentic_rag_service)]