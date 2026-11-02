import logging
import json
from datetime import datetime
from sqlalchemy import func

from airflow2.dags.arxiv_ingestion.common import get_cached_services
from src2.models.paper import Paper

logger = logging.getLogger(__name__)


def generate_daily_report(**context):
    
    logger.info(f"start generating daily ingestion report..")
    
    ti = context.get("ti")
    if not ti:
        logger.warning(f" no task instance available")
        return {"status": "basic_report", "message": "no task instance available for XCom data"}
    
    fetch_stats = ti.xcom_pull(task_ids="fetch_daily_papers", key="fetch_results") or {}
    hybrid_stats = ti.xcom_pull(task_ids="index_papers_hybrid", key="hybrid_index_stats") or {}
    
    report = {
       "execution_date": context.get("execution_date", datetime.now()).isoformat(),
        "fetch_statistics": {
            "papers_fetched": fetch_stats.get("papers_fetched", 0),
            "papers_stored": fetch_stats.get("papers_stored", 0),
            "target_date": fetch_stats.get("date", "unknown"),
        },
        "indexing_statistics": {
            "papers_processed": hybrid_stats.get("papers_processed", 0),
            "chunks_created": hybrid_stats.get("total_chunks_created", 0),
            "chunks_indexed": hybrid_stats.get("total_chunks_indexed", 0),
            "embeddings_generated": hybrid_stats.get("total_embeddings_generated", 0),
        },
        "pipeline_status": "success" if fetch_stats and hybrid_stats else "partial",
    }
    
    try:
    
        arxiv_client, pdf_parser, database, metadata_fetcher, opensearch_client = get_cached_services()
        
        with database.get_session() as session:
            
            total_papers = session.query(func.count(Paper.id)).scalar()
            report["database_statistics"] = {"total_papers": total_papers}
            
            if opensearch_client.health_check():
                try:
                    stats_response = opensearch_client.client.indices.stats(index=opensearch_client.index_name)
                    count_response = opensearch_client.client.count(index=opensearch_client.index_name)
                    index_stats = stats_response["indices"][opensearch_client.index_name]["total"]

                    report["opensearch_statistics"] = {
                        "index_name": opensearch_client.index_name,
                        "document_count": count_response["count"],
                        "index_size_mb": round(index_stats["store"]["size_in_bytes"] / (1024 * 1024), 2),
                    }
                except Exception as stats_error:
                    logger.error(f"failed getting opensearch statistics: {stats_error}")
                    report["opensearch_statistics"] = {"index_name": opensearch_client.index_name, "error": str(stats_error)}
    except Exception as e:
        logger.error(f"failed getting opensearch statistics: {str(e)}")
        report["error"] = str(e)

    logger.info("daily ingestion report:")
    logger.info(json.dumps(report, indent=2))

    ti.xcom_push(key="daily_report", value=report)

    return report
        