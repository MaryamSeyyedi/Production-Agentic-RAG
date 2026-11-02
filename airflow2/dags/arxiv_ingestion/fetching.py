import logging
import asyncio
from typing import Optional
from datetime import datetime, timedelta

from airflow2.dags.arxiv_ingestion.common import get_cached_services


logger = logging.getLogger(__name__)


async def run_paper_ingestion_pipeline(
    target_date: str,
    process_pdfs: bool = True
) -> dict:
    
    arxiv_client, pdf_parser, database, metadata_fetcher, opensearch_client = get_cached_services()
    
    max_results = arxiv_client.max_reuslts
    
    with database.get_session() as session:
        return await metadata_fetcher.fetch_and_process_papers(
            max_results=max_results,
            from_date=target_date,
            to_date=target_date,
            process_pdfs=process_pdfs,
            store_to_db=True,
            db_session=session
        )
        
def fetch_daily_papers(**context):
    
    logging.info(f"starting daily paper fetching..")
    
    execution_date = context.get("execution_date")
    if execution_date:
        target_date = execution_date - timedelta(days=1)
    else:
        yesterday = datetime.now() - timedelta(days=1)
        target_date = yesterday.strftime("%Y%m%d")
        
    results = asyncio.run(
        run_paper_ingestion_pipeline(
            target_date=target_date,
            process_pdfs=True
        )
    )
    
    logger.info(f"daily paper fetching completed. {results["papers_fetched"]} papers for {target_date} fetched")
    results["date"] = target_date
    
    ti = context.get("ti")
    if ti:
        ti.xcom_push(
            key="fetch_results",
            value=results
        )
    
    return results
    
