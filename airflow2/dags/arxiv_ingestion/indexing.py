import logging
import asyncio
from datetime import datetime, timedelta, timezone

from src2.services.indexing.factory import make_hybrid_indexing_service
from src2.services.opensearch.factory import make_opensearch_client_fresh
from src.db.factory import make_database
from src2.models.paper import Paper
from sqlalchemy import desc

logger = logging.getLogger(__name__)

async def _index_papers_with_chunks(papers):
    
    indexing_service = make_hybrid_indexing_service()
    
    papers_data = []
    for paper in papers:
        if hasattr(paper, "__dict__"):
            paper_dict = {
                "id": str(paper.id),
                "arxiv_id": paper.arxiv_id,
                "title": paper.title,
                "authors": paper.authors,
                "abstract": paper.abstract,
                "categories": paper.categories,
                "published_date": paper.published_date,
                "raw_text": paper.raw_text,
                "sections": paper.sections,
            }
        else:
            paper_dict = paper
            
        papers_data.append(paper_dict)
        
        stats = await indexing_service.index_papers_batch(
            papers=papers_data,
            replace_existing=True
        )
        return stats
    
    
def index_papers_hybrid(**context):
    
    try:
        
        fetch_results = None
        ti = context.get("ti")
        if ti:
            fetch_results = ti.xcom_pull(
                key="fetch_results",
                task_ids="fetch_daily_papers"
            )
            
        database = make_database()
        with database.get_session() as session:
            if fetch_results and fetch_results.get("papers_stored", 0) > 0:
                papers = session.query(Paper).order_by(desc(Paper.created_at)).limit(fetch_results["papers_stored"]).all()
            else:
                target_date = datetime.now(timezone.utc) - timedelta(days=1)
                papers = session.query(Paper).filter(Paper.created_at >= target_date).all()
                
            if not papers:
                logger.info(f" no papers found to inddex in hybrid index")
                return {"papers_indexed": 0, "chunks_created": 0}
            
            logger.info(f"indexing {len(papers)} papers to hybrid index")
            stats = asyncio.run(_index_papers_with_chunks(papers))
            
            logger.info(f"hybrid indexing completed. {stats["papers_processed"]} papers indexed")
            
            if ti:
                ti.xcom_push(key="hybrid_index_stats", value=stats)
                
            return stats
        
    except Exception as e:
        logger.error(f"failed to index papers for hybrid search")
        raise
    
    
def verify_hybrid_index(**context):
    
    try:
        opensearch_client = make_opensearch_client_fresh()
        
        stats = opensearch_client.client.indices.stats(
            index=opensearch_client.index_name
        )
        count = opensearch_client.client.count(
            index=opensearch_client.index_name
        )
        
        paper_count_query = {"aggs": {"unique_papers": {"cardinality": {"field": "arxiv_id"}}}, "size": 0}
        paper_count_response = opensearch_client.client.search(
            index=opensearch_client.index_name,
            body=paper_count_query
        )
        unique_papers = paper_count_response["aggregations"]["unique_papers"]["value"]
        
        result = {
           "index_name": opensearch_client.index_name,
            "total_chunks": count["count"],
            "unique_papers": unique_papers,
            "avg_chunks_per_paper": (count["count"] / unique_papers if unique_papers > 0 else 0),
            "index_size_mb": stats["indices"][opensearch_client.index_name]["total"]["store"]["size_in_bytes"] / (1024 * 1024),
        }
        

        return result
    
    except Exception as e:
        logger.error(f"failed to verify hybrid index")
        raise