import logging

from sqlalchemy import text

from airflow2.dags.arxiv_ingestion.common import get_cached_services


logger = logging.getLogger(__name__)


def setup_environment():
    
    logger.info(f"setting up environment for arxiv paper ingestion")
    
    try:
        arxiv_client, pdf_parser, database, metadata_fetcher, opensearch_client = get_cached_services()
        
        with database.get_session() as session:
            session.execute(text("SELECT 1"))
            logger.info(f"db connected")
            
        try:
            opensearch_health = opensearch_client.client.cluster.health()
            if opensearch_health["status"] in ["green", "yellow", "red"]:
                logger.info(f"opensearch client connected with status: {opensearch_health["status"]}")
            else:
                raise Exception(f"opensearch cluster is not healthy: {opensearch_health["status"]}")
            
        except Exception as e:
            raise Exception(f"failed to connect opensearch client") 
        
        setup_results = opensearch_client.setup_indices(force=False)
        
        if setup_results.get("hybrid_index"):  
            logger.info(f"hybrid search index created")
        else:
            logger.info(f"hybrid search index already exists")
            
           
        if setup_results.get("rrf_pipeline"):
            logger.info(f"RRf pipeline created successfully")
        else:
            logger.info(f"RRF pipeline already exists")
            
        logger.info(f"hybrid search setup completed successfully")
        logger.info(f"arxiv client is ready: {arxiv_client.base_url}")
        logger.info(f"PDF parser service is ready")
        
        return {"status": "success", "message": "environment setup completed"}
    
    except Exception as e:
        logger.error(f"environment setup failed: {str(e)}")
        raise Exception(f"environment setup failed: {str(e)}")