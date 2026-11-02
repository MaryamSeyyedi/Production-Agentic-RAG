import sys
import logging
from typing import Tuple, Any
from functools import lru_cache

sys.path.insert(0, "/opt/airflow")

from src2.services.opensearch.factory import make_opensearch_client
from src2.services.pdf_parser.factory import make_pdf_parser_service
from src2.services.metadata_fetcher import make_metadata_fetcher
from src2.services.arxiv.factory import make_arxiv_client
from src2.db.factory import make_database

logger = logging.getLogger(__name__)

@lru_cache
def get_cached_services() -> Tuple[Any, Any, Any, Any, Any]:
    
    logger.info(f"initializing services (cached with lru cache)")
    
    arxiv_client = make_arxiv_client()
    opensearch_client = make_opensearch_client()
    pdf_parser = make_pdf_parser_service()
    metadata_fetcher = make_metadata_fetcher(
        arxiv_client=arxiv_client,
        pdf_parser=pdf_parser,
    )
    database = make_database()
    
    logger.info("all services initialized and cached")
    return arxiv_client, pdf_parser, database, metadata_fetcher, opensearch_client