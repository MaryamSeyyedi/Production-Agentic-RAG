from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List, Union
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
ENV_FILE_PATH = PROJECT_ROOT / ".env"

class BaseConfigSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=[".env", str(ENV_FILE_PATH)],
        extra="ignore",
        frozen=True,
        env_nested_delimiter="__",
        case_sensitive=False
    )
 
class PDFParserSettings(BaseConfigSettings):
    model_config = SettingsConfigDict(
            env_file=[".env", str(ENV_FILE_PATH)],
            env_prefix="PDF_PARSER__",
            extra="ignore",
            frozen=True,
            case_sensitive=False
        )
    max_pages: int = 30
    max_file_size_mb: int = 20
    do_ocr: bool = False
    do_table_structure: bool = True 
    
class ArxivSettings(BaseConfigSettings):
    model_config = SettingsConfigDict(
        env_file=[".env", str(ENV_FILE_PATH)],
        env_prefix="ARXIV__",
        extra="ignore",
        frozen=True,
        case_sensitive=False
    )
    base_url: str = "https://export.arxiv.org/api/query"
    namespaces: dict = Field(
        default={
            "atom": "http://www.w3.org/2005/Atom",
            "opensearch": "http://a9.com/-/spec/opensearch/1.1/",
            "arxiv": "http://arxiv.org/schemas/atom",
        }
    )
    pdf_cache_dir: str = "./data/arxiv_pdfs"
    rate_limit_delay: float = 3.0  
    timeout_seconds: int = 30
    max_results: int = 100
    search_category: str = "cs.AI" 
    max_concurrent_downloads: int = 5
    max_concurrent_parsing: int = 1
    download_retry_delay_base: float = 5.0
    download_max_retries: int = 3
    
class OpenSearchSettings(BaseConfigSettings):
    model_config = SettingsConfigDict(
        env_file=[".env", str(ENV_FILE_PATH)],
        env_prefix="OPENSEARCH__",
        extra="ignore",
        frozen=True,
        case_sensitive=False,
    )

    host: str = "http://localhost:9200"
    index_name: str = "arxiv-papers"
    max_text_size: int = 1000000
    chunk_index_suffix: str = "chunks"
    vector_dimension: int = 1024  
    vector_space_type: str = "cosinesimil" 
    rrf_pipeline_name: str = "hybrid-rrf-pipeline"
    hybrid_search_size_multiplier: int = 2
    
class ChunkingSettings(BaseConfigSettings):
    model_config = SettingsConfigDict(
        env_file=[".env", str(ENV_FILE_PATH)],
        env_prefix="CHUNKING__",
        extra="ignore",
        frozen=True,
        case_sensitive=False,
    )

    chunk_size: int = 600  
    overlap_size: int = 100  
    min_chunk_size: int = 100  
    section_based: bool = True  

class LangfuseSettings(BaseConfigSettings):
    model_config = SettingsConfigDict(
        env_file=[".env", str(ENV_FILE_PATH)],
        env_prefix="LANGFUSE__",
        extra="ignore",
        frozen=True,
        case_sensitive=False,
    ) 
    
    public_key: str = ""
    private_key: str = ""
    host: str = "http://localhost:3000"
    enabled: bool = True
    flush_at: int = 15
    flush_interval: float = 1.0
    max_retries: int = 3
    timeout: int = 30
    debug: bool = False
    
    
class RedisSettings(BaseConfigSettings):
    model_config = SettingsConfigDict(
        env_file=[".env", str(ENV_FILE_PATH)],
        env_prefix="REDIS__",
        extra="ignore",
        frozen=True,
        case_sensitive=False, 
    )
    
    host: str = "localhost"
    port: int = 6379
    password: str = ""
    db: int = 0
    decode_response: bool = True
    socket_timeout: int = 30
    socket_connect_timeout: int = 30
    ttl_hours: int = 6

class TelegramSettings(BaseConfigSettings):
    model_config = SettingsConfigDict(
        env_file=[".env", str(ENV_FILE_PATH)],
        env_prefix="TELEGRAM__",
        extra="ignore",
        frozen=True,
        case_sensitive=False, 
    )
    
    bot_token: str = ""
    enabled: bool = True


class Settings(BaseConfigSettings):
    """app settings"""
    
    app_version: str = "0.1.0"
    debug: bool = True
    environment: str = "development"
    service_name: str = "rag-api"
    
    # OpenSearch config
    opensearch_host: str = "http://localhost:9200"
    
    # Ollama config
    ollama_host: str = "http://localhost:11434"
    # ollama_models: Union[str, List[str]] = Field(default=["gpt-oss:20b", "llama3.2:1b"])
    # ollama_default_model: str = "llama3.2:1b"
    ollama_model: str = "llama3.2:1b"
    ollama_timeout: int = 300
    
    # PostgreSQL config
    postgres_database_url: str = "postgresql://rag_user:rag_password@localhost:5432/rag_db"
    postgres_echo_sql: bool = False
    postgres_pool_size: int = 20
    postgres_max_overflow: int = 0
    
    # Jina Embedding config
    jina_api_key: str = ""
    
    # arxiv config
    arxiv: ArxivSettings = Field(default_factory=ArxivSettings)

    # PDF parser config
    pdf_parser: PDFParserSettings = Field(default_factory=PDFParserSettings)

    # opensearch config
    opensearch: OpenSearchSettings = Field(default_factory=OpenSearchSettings)
    
    # chunk config
    chunking: ChunkingSettings = Field(default_factory=ChunkingSettings)
    
    # langfuse config
    langfuse: LangfuseSettings = Field(default_factory=LangfuseSettings)
    
    #redis config
    redis: RedisSettings = Field(default_factory=RedisSettings)
    
    # telegram config
    telegram: TelegramSettings = Field(default_factory=TelegramSettings)
    
    
    # @field_validator("ollama_models", mode="before")
    # @classmethod
    # def parse_ollama_models(cls, v):
    #     """parse comma separetd string to list of models"""
    #     if isinstance(v, str):
    #         return [model.strip() for model in v.split(" ,") if model.strip()]
    #     return v
    
    @field_validator("postgres_database_url")
    @classmethod
    def validate_database_url(cls, v: str) -> str:
        if not (v.startswith("postgresql://") or v.startswith("postgresql+psycopg2://")):
            raise ValueError("DB url must start with `postgresql://` or `postgresql+psycopg2://`")
        return v


def get_settings() -> Settings:
    return Settings()
    
    