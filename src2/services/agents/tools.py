import logging

from langchain_core.tools import tool
from langchain_core.documents import Document

from src2.services.embeddings.jina_client import JinaEmbeddingClient
from src2.services.opensearch.client import OpenSearchClient

logger = logging.getLogger(__name__)


def create_retriever_tool(
    opensearch_client: OpenSearchClient,
    embedding_client: JinaEmbeddingClient,
    top_k: int = 3,
    use_hybrid: bool = True
):
    
    @tool
    async def retrive_papers(query: str) -> list[Document]:
        
        logger.info(f"start retrieving documents for query: {query}")
        logger.debug(f"search mode: {'hybrid' if use_hybrid else 'bm25'}, top_k: {top_k}")
        
        logger.debug(f"generating embedding for the query")
        
        query_embedding = await embedding_client.embed_query(query=query)
        logger.debug(f"generated embedding with {len(query)} dimensions")
        
        logger.debug(f"searching for relevant papers in opensearch")
        search_results = opensearch_client.search_unified(
            query=query,
            query_embedding=query_embedding,
            size=top_k,
            use_hybrid=use_hybrid
        )
        
        documents = []
        hits = search_results.get("hits", [])
        for hit in hits:
            doc = Document(
                page_content=hit.get("chunk_text", ""),
                metadata={
                    "arxiv_id": hit.get("arxiv_id", ""),
                    "title": hit.get("title", ""),
                    "authors": hit.get("authors", ""),
                    "source": f"https://arxiv.org/pdf/{hit['arxiv_id']}.pdf",
                    "section": hit.get("section_name", ""),
                    "score": hit.get("score", 0.0),
                    "search_mode": "hybrid" if use_hybrid else "bm25",
                    "top_k": top_k
                }
            )
            documents.append((doc))
            
        logger.debug(f"retrieved {len(documents)} relevant papers")
        logger.debug(f"{len(documents)} relevant papers converted to langchain Document")
        
        return documents

    return retrive_papers
        