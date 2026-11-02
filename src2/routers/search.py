import logging

from fastapi import APIRouter, HTTPException
from src2.dependencies import OpenSearchDep
from src2.schemas.api.search import SearchHit, SearchRequest, SearchResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/search", tags=["search"])

@router.post("/", response_model=SearchResponse)
async def search_papers(request: SearchRequest, opensearch_client: OpenSearchDep) -> SearchResponse:
    """search papers using BM25 scoring in OpenSearch
        search = 3*title + 2*abstract + 1*author
        order = relevance or publication date
    """
    
    try:
        if not opensearch_client.health_check():
            raise HTTPException(status_code=503, detail="opensearch service is unavailable")
        
        logger.info(f"searching for: {request.query}\nlatest papers: {request.latest_papers}")
        results = opensearch_client.search_papers(
            query=request.query,
            latest_papers=request.latest_papers,
            cetegories=request.categories,
            from_=request.from_,
            size=request.size
        )
        
        hits = []
        for hit in results.get("hits", []):
            hits.append(
                SearchHit(
                    arxiv_id=hit.get("arxiv_id", ""),
                    title=hit.get("title", ""),
                    abstract=hit.get("abstarct", ""),
                    authors=hit.get("authors", []),
                    published_date=hit.get("published_date"),
                    pdf_url=hit.get("pdf_url"),
                    score=hit.get("score", 0.0),
                    highlights=hit.get("highlights")
                )
            )
        return SearchResponse(query=request.query, total=results.get("total", 0), hits=hits, errors=results.get("error"))
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"search error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"search error: {str(e)}")