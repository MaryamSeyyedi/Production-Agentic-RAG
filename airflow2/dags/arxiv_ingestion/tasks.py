import sys
import logging
import asyncio
from functools import lru_cache
from typing import Tuple, Any
from datetime import datetime, timedelta

# Add project root to Python path for imports
sys.path.insert(0, "/opt/airflow2")

from sqlalchemy import text
from src2.db.factory import make_database
from src2.services.arxiv.factory import make_arxiv_client
from src2.services.metadata_fetcher import make_metadata_fetcher
from src2.services.pdf_parser.factory import make_pdf_parser_service
from src2.services.opensearch.factory import make_opensearch_client
from src2.repositories.paper import PaperRepository

logger = logging.getLogger(__name__)

@lru_cache(maxsize=1)
def get_cached_services() -> Tuple[Any, Any, Any, Any, Any]:
    
    logger.info(f"initializing services (cached with ltu_cache)")
    
    arxiv_client = make_arxiv_client()
    pdf_parser = make_pdf_parser_service()
    database = make_database()
    opensearch_client = make_opensearch_client()
    metadata_fetcher = make_metadata_fetcher(arxiv_client, pdf_parser, opensearch_client)
    
    logger.info(f"all services initialized and cached with lru_Cache")
    
    return arxiv_client, pdf_parser, database, metadata_fetcher, opensearch_client


async def run_paper_ingestion_pipeline(
    target_date: str,
    max_results: int = 5,
    process_pdfs: bool = True,
    index_to_opensearch: bool = True
) -> dict:
    
    _arxiv_client, _pdf_parser, _database, _metadata_fetcher, opensearch_client = get_cached_services()
    
    if max_results is None:
        max_results = _arxiv_client.max_results
        logger.info(f"using default max_results from config: {max_results}")
        
    with _database.get_session() as session:
        return await _metadata_fetcher.fetch_andprocess_papers(
            max_results=max_results,
            from_date=target_date,
            to_date=target_date,
            process_pdfs=process_pdfs,
            store_to_db=True,
            db_session=session,
            index_to_opensearch=index_to_opensearch
        )
        
def setup_environment():
    logger.info(f"setting up environment for arxiv aper ingestion")
    
    try:
        _arxiv_client, _pdf_parser, _database, _metadata_fetcher, opensearch_client = get_cached_services()
        
        with _database.get_session() as session:
            session.execute(text("SELECT 1"))
            logger.info(f"db connection verified")
            
        if opensearch_client.health_check():
            logger.info(f"opensearch connected")
            if opensearch_client.create_index(force=False):
                logger.info("opensearch index created")
            else:
                logger.info("opensearch index already exists")
        else:
            logger.warning("opensearch is not healthy. indexing will be skipped")
        
        logger.info(f"arxiv client ready: {_arxiv_client.base_url}")
        logger.info(f"pdf parser service is ready (Docling model cached)")
        
        return {"status": "success", "message": "environment setup completed"}
    
    except Exception as e:
        error_msg = f"environment setup failed: {str(e)}"
        logger.error(error_msg)
        raise Exception(error_msg)
    
            
         
def fetch_daily_papers(**context):
    logger.info("starting daily arxiv papers fetch")
    
    try:
        execution_date = context["ds"]  # YYYY-MM-DD format
        execution_dt = datetime.strptime(execution_date, "%Y-%m-%d")
        target_dt = execution_dt - timedelta(days=1)  # Get papers from day before
        target_date = target_dt.strftime("%Y%m%d")
        
        logger.info(f"fetching papers for date: {target_date}")
        
        results = asyncio.run(
            run_paper_ingestion_pipeline(
                target_date=target_date,
                max_results=10,
                process_pdfs=True
            )
        )
        
        logger.info("daily paper fetch completed")
        
        context["task_instance"].xcom_push(key="fetch_results", value=results)
        
        return results
    
    
    except Exception as e:
        error_msg = f"daily paper fetch failed: {str(e)}"
        logger.error(error_msg)
        raise Exception(error_msg)
    
    
def process_failed_pdfs(**context):
    logger.info("processing failed PDFs")
    
    try:
        fetch_results = context["task_instance"].xcom_pull(task_ids="fetch_daily_papers", key="fetch_results")
        
        if not fetch_results or not fetch_results.get("errors"):
            logger.info("no failed PDFs to retry")
            return {"status": "skipped", "message": "no failures to retry"}
        
        logger.info(f"found {len(fetch_results['errors'])} errors to investigate")
        
        for error in fetch_results['errors']:
            # implement retry logic
            logger.warning(f"error to investigate: {error}")
            
        return {
            "status": "analyzed",
            "error_logged": len(fetch_results['errors']),
            "message": "errors logged for investigation"
        }
        
    except Exception as e:
        error_msg = f"failed pdf processing error: {str(e)}"
        logger.error(error_msg)
        raise Exception(error_msg)
    
    
    
    
    
    
    
    
def index_papers_to_opensearch(**context):
    logger.info("starting opensearch indexing")
    
    try:
        fetch_results = context['task_instance'].xcom_pull(task_ids="fetch_daily_papers", key="fetch_results")
        
        if not fetch_results:
            logger.warning("no fetch results available for opensearch placeholders")
            return {"status": "skipped", "message": "no papers to process"}

        papers_stored = fetch_results.get("papers_stored", 0)
        
        if papers_stored == 0:
            logger.info(f"no papers were stored. skipping opensearch indexing")
            return {"status": "skipped", "papers_indexed": 0, "message": "no papers available for indexing"}
        
        logger.info(f"processing {papers_stored} papers for opensearch indexing")
        
        _arxiv_client, _pdf_parser, database, _metadata_fetcher, opensearch_client = get_cached_services()
        
        if not opensearch_client.health_check():
            logger.error(f"opensearch is not available, skipping indexing")
            return {"status":"failed", "papers_indexed":0, "message":"opensearch cluster is not healthy"}
        
        
        indexed_count = 0
        failed_count = 0
        
        with database.get_session() as session:
            paper_repo = PaperRepository(session=session)
            query = f"""
                SELECT * FROM papers
                WHERE DATA(created_at) = CURRENT_DATE
                ORDER BY created_at DESC
                LIMIT{fetch_results.get("papers_stored", 0) if fetch_results else 100}
            """
            result = session.execute(text(query))
            papers = result.fetchall()
            logger.info(f"found {len(papers)} papers from today's run to index")
            
            for paper_temp in papers:
                try:
                    paper = paper_repo.get_by_id(paper_temp.id)
                    if not paper:
                        continue
                    paper_doc = {
                        "arxiv_id": paper.arxiv_id,
                        "title": paper.title,
                        "authors": ", ".join(paper.authors) if isinstance(paper.authors, list) else str(paper.authors),
                        "abstract": paper.abstract,
                        "categories": paper.categories,
                        "pdf_url": paper.pdf_url,
                        "published_date": paper.published_date.isoformat()
                        if hasattr(paper.published_date, "isoformat")
                        else str(paper.published_date),
                        "raw_text": paper.raw_text
                        if hasattr(paper, "raw_text") and paper.raw_text
                        else "",  
                        "created_at": paper.created_at.isoformat()
                        if hasattr(paper.created_at, "isoformat")
                        else str(paper.created_at),
                        "updated_at": paper.updated_at.isoformat()
                        if hasattr(paper.updated_at, "isoformat")
                        else str(paper.updated_at),
                    }
                    
                    success = opensearch_client.index_paper(paper_doc)
                    if success:
                        indexed_count += 1
                        logger.info(f"paper {paper.arxiv_id} indexed to opensearch successfully")
                    else:
                        failed_count += 1
                        logger.warning(f"failed to index paper {paper.arxiv_id}")
                        
                except Exception as e:
                    failed_count += 1
                    logger.error(f"error indexing paper {paper_temp.arxiv_id} to opensearch: {str(e)}")
        
        try:
            final_stats = opensearch_client.get_index_stats()
            total_docs = final_stats.get("document_count", 0) if final_stats else 0
        except Exception as e:
            total_docs = "unknown"
            

        indexing_results = {
            "status": "completed",
            "papers_indexed": indexed_count,
            "indexing_failures": failed_count,
            "total_documents_in_index": total_docs,
            "message": f"{indexed_count} papers indexed to opensearch and {failed_count} failed"
        }
       
        logger.info("=" * 60)
        logger.info("opensearch indexing summary:")
        logger.info(f"  papers found in DB: {len(papers)}")
        logger.info(f"  papers indexed: {indexed_count}")
        logger.info(f"  indexing failures: {failed_count}")
        logger.info(f"  total docs in index: {total_docs}")
        logger.info("=" * 60)
        
        return indexing_results
    
    except Exception as e:
        error_msg = f"opensearch indexing failed: {str(e)}"
        logger.error(error_msg)
        return {"status": "error", "papers_indexed": 0, "message": error_msg}
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
def generate_daily_report(**context):
    logger.info("generating daily processing report")
    
    try:
        fetch_results = context["task_instance"].xcom_pull(task_ids="fetch_daily_papers", key="fetch_results")

        failed_pdf_results = context["task_instance"].xcom_pull(task_ids="process_failed_pdfs")

        opensearch_results = context["task_instance"].xcom_pull(task_ids="create_opensearch_placeholders")

        report = {
            "date": context["ds"],
            "execution_time": datetime.now().isoformat(),
            "papers": {
                "fetched": fetch_results.get("papers_fetched", 0) if fetch_results else 0,
                "pdfs_downloaded": fetch_results.get("pdfs_downloaded", 0) if fetch_results else 0,
                "pdfs_parsed": fetch_results.get("pdfs_parsed", 0) if fetch_results else 0,
                "stored": fetch_results.get("papers_stored", 0) if fetch_results else 0,
            },
            "processing": {
                "processing_time_seconds": fetch_results.get("processing_time", 0) if fetch_results else 0,
                "errors": len(fetch_results.get("errors", [])) if fetch_results else 0,
                "failed_pdf_retries": failed_pdf_results.get("errors_logged", 0) if failed_pdf_results else 0,
            },
            "opensearch": {
                "placeholders_created": opensearch_results.get("papers_ready_for_indexing", 0) if opensearch_results else 0,
                "status": opensearch_results.get("status", "unknown") if opensearch_results else "unknown",
            },
        }

        logger.info("=== DAILY ARXIV PROCESSING REPORT ===")
        logger.info(f"Date: {report['date']}")
        logger.info(f"Papers fetched: {report['papers']['fetched']}")
        logger.info(f"PDFs downloaded: {report['papers']['pdfs_downloaded']}")
        logger.info(f"PDFs parsed: {report['papers']['pdfs_parsed']}")
        logger.info(f"Papers stored: {report['papers']['stored']}")
        logger.info(f"Processing time: {report['processing']['processing_time_seconds']:.1f}s")
        logger.info(f"Errors encountered: {report['processing']['errors']}")
        logger.info(f"OpenSearch placeholders: {report['opensearch']['placeholders_created']}")
        logger.info("=== END REPORT ===")

        return report

    except Exception as e:
        error_msg = f"Report generation failed: {str(e)}"
        logger.error(error_msg)
        raise Exception(error_msg)
