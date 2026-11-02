import logging
from typing import Dict, List, Optional

from src2.services.embeddings.jina_client import JinaEmbeddingClient
from src2.services.opensearch.client import OpenSearchClient

from src2.services.indexing.text_chunker import TextChunker

logger = logging.getLogger(__name__)


class HybridIndexingService:
    
    def __init__(
        self,
        chunker: TextChunker,
        embeddings_client: JinaEmbeddingClient,
        opensearch_client: OpenSearchClient
    ):
        self.chunker = chunker
        self.embeddings_client = embeddings_client
        self.opensearch_client = opensearch_client
        
        logger.info("hybrid indexing client initialized")
       
        
    async def index_paper(self, paper_data: Dict) -> Dict[str, int]:
        
        arxiv_id = paper_data.get("arxiv_id")
        paper_id = str(paper_data.get("id", ""))
        
        if not arxiv_id:
            logger.error(f"paper does not have arxiv_id")
            return {"chunks_created": 0, "chunks_indexed": 0, "embeddings_generated": 0, "errors": 1}
        
        try:
            # 1. chunking paper (hybrid-section based)
            chunks = self.chunker.chunk_paper(
                title=paper_data.get("title", ""),
                abstract=paper_data.get("abstract", ""),
                full_text=paper_data.get("raw_text", paper_data.get("full_text", "")),
                arxiv_id=arxiv_id,
                paper_id=paper_id,
                sections=paper_data.get("sections")
            )
            if not chunks:
                logger.warning(f"no chunks created for paper: {arxiv_id}")
                return {"chunks_created": 0, "chunks_indexed": 0, "embeddings_generated": 0, "errors": 0}
                        
            logger.info(f"{len(chunks)} chunks created for paper {arxiv_id}")
            
            # 2. genarate embeddings for chunks
            chunk_texts = [chunk.text for chunk in chunks]
            embeddings = await self.embeddings_client.embed_passages(
                texts=chunk_texts,
                batch_size=50
            )
            
            if len(embeddings) != len(chunks):
                logger.error(f"embeddings count is not equal to chunks count")
                return {"chunks_created": len(chunks), "chunks_indexed": 0, "embeddings_generated": len(embeddings), "errors": 1}
                        
            
            # 3. (chunk + embedding)
            chunks_with_embeddings = []
            
            for chunk, embedding in zip(chunks, embeddings):
                chunk_data = {
                    "arxiv_id": arxiv_id,
                    "paper_id": paper_id,
                    "chunk_index": chunk.metadata.chunk_index,
                    "chunk_word_count": chunk.metadata.word_count,
                    "chunk_text": chunk.text,
                    "start_char": chunk.metadata.start_char,
                    "end_char": chunk.metadata.end_char,
                    "section_title": chunk.metadata.section_title,
                    "embedding_model": "jina-embedding-v3",
                    "title": paper_data.get("title", ""),
                    "authors": " ,".join(paper_data.get("authors", [])) if isinstance(paper_data.get("authors"), list)  else paper_data.get("authors", ""),
                    "abstract": paper_data.get("abstract", ""),
                    "categories": paper_data.get("categories", []),
                    "published_date": paper_data.get("published_date")
                }
                chunks_with_embeddings.append(
                    {
                        "chunk_data": chunk_data,
                        "embedding": embedding
                    }
                )
            
            # 4. indexing to opensearch
            results = self.opensearch_client.bulk_index_chunks(chunks_with_embeddings)
            logger.info(f"paper {arxiv_id} indexed successfully to opensearch")
            
            return {
                "chunks_created": len(chunks),
                "chunks_indexed": results["success"],
                "embeddings_generated": len(embeddings),
                "errors": results["failed"]
            }
        except Exception as e:
            logger.error(f"unexpected error indexing paper {arxiv_id}")
            return {"chunks_created": 0, "chunks_indexed": 0, "embeddings_generated": 0, "errors": 1}
                            
                            
    async def index_papers_batch(self, papers: List[Dict], replace_existing: bool = False) -> Dict[str, int]:
        
        total_stats = {
            "papers_processed": 0,
            "total_chunks_created": 0,
            "total_chunks_indexed": 0,
            "total_embeddings_generated": 0,
            "total_errors": 0
        }
        
        for paper in papers:
            arxiv_id = paper.get("arxiv_id")
            
            if arxiv_id and replace_existing:
                self.opensearch_client.delete_paper_chunks(arxiv_id)
                
                stats = await self.index_paper(paper)
                
                total_stats["papers_processed"] += 1
                total_stats["total_chunks_created"] += stats["chunks_created"]
                total_stats["total_chunks_indexed"] += stats["chunks_created"]
                total_stats["total_embeddings_generated"] += stats["embeddings_generated"]
                total_stats["total_errors"] += stats["errors"]
                
        logger.info(f"batch indexing completed: {total_stats["papers_processed"]} papers processed. {total_stats["total_chunks_created"]} chunks created. {total_stats["total_embeddings_generated"]} embeddings generated. {total_stats["total_chunks_indexed"]} chunks indexed. with {total_stats["total_errors"]} errors.")
        return total_stats
    
    
    async def reindex_paper(self, arxiv_id: str, paper_data: Dict) -> Dict[str, int]:
        
        deleted = self.opensearch_client.delete_paper_chunks(arxiv_id)
        if deleted:
            logger.info(f"deleted existing chunks for paper {arxiv_id}")
            
        return await self.index_paper(paper_data)