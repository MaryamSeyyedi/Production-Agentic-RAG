import logging

from fastapi import APIRouter, HTTPException

from src2.schemas.api.search import HybridSearchRequest, SearchHit, SearchResponse
from src2.dependencies import OpenSearchDep, EmbeddingsDep

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/hybrid-search", tags=["hybrid-search"])


@router.post("/", response_model=SearchResponse)
async def hybrid_search(
    request: HybridSearchRequest,
    opensearch_client: OpenSearchDep,
    embedding_service: EmbeddingsDep
) -> SearchResponse:
    
    try:
        if not opensearch_client.health_check():
            raise HTTPException(status_code=503, detail="search service is currently unavailable")
    
        query_embedding = None
        if request.use_hybrid:
            try:
                query_embedding =  await embedding_service.embed_query(
                    query=request.query
                )
                logger.info(f"embeddings generated for the query")
                
            except Exception as e:
                logger.warning(f"failed to embed the query, falling back to BM25 based search")
                query_embedding = None

        results = opensearch_client.search_unified(
            query=request.query,
            query_embedding=query_embedding,
            size=request.size,
            categories=request.categories,
            latest=request.latest_papers,
            use_hybrid=request.use_hybrid,
            min_score=request.min_Score
        )
        
        hits = results.get("hits", [])
        for hit in hits: 
            hits.append(
                SearchHit(
                    arxiv_id=hit.get("arxiv_id", ""),
                    title=hit.get("title", ""),
                    authors=hit.get("authors", []),
                    abstract=hit.get("abstract", ""),
                    published_date=hit.get("published_date", ""),
                    pdf_url=hit.get("pdf_url", ""),
                    score=hit.get("score", 0.0),
                    highlights=hit.get("highlights"),
                    chunk_text=hit.get("chunk_text"),
                    chunk_id=hit.get("chunk_id"),
                    section_name=hit.get("section_name")
                )
            )  
            
        search_response = SearchResponse(
            query=request.query,
            total=results.get("total", 0),
            hits=hits,
            size=request.size,
            search_mode="hybrid" if (request.use_hybrid == True and query_embedding) else "bm25",
            **{"from": request.from_},
        )
        logger.info(f"search completed with {search_response.total} results")
        return search_response
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"hybrid search error: {str(e)}")
        raise HTTPException(status_code=503, detail=f"search failure: {str(e)}")