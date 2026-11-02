import logging
from typing import List
import httpx

from src2.schemas.embeddings.jina import JinaEmbeddingRequest, JinaEmbeddingResponse


logger = logging.getLogger(__name__)

class JinaEmbeddingClient:
    
    def __init__(self, api_key: str, base_url: str = "https://api.jina.ai/v1"):
        
        self.api_key = api_key
        self.base_url = base_url
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        
        self.client = httpx.AsyncClient(timeout=30.0)
        logger.info("jina embeddings client initialized")
        
    
    async def embed_passages(self, texts: List[str], batch_size: int = 100) -> List[List[float]]:
        
        embeddings = []
        for i in range(0, len(texts), batch_size):
            
            batch = texts[i:i+batch_size]
            batch_to_embed = JinaEmbeddingRequest(
                model="jina-embeddings-v3",
                task="retrieval.passage",
                dimensions=1024,
                input=batch
            )
            
            try:
                response = await self.client.post(
                    url=f"{self.base_url}/embeddings",
                    headers=self.headers,
                    json=batch_to_embed.model_dump
                )
                response.raise_for_status()
                result = JinaEmbeddingResponse(**response.json())
                batch_embeddings = [item["embedding"] for item in result.data]
                embeddings.extend(batch_embeddings)
                logger.debug(f"batch with size {len(batch)} embedded")
            
            except httpx.HTTPError as e:
                logger.error(f"error embedding passages: {str(e)}")
                raise
            except Exception as e:
                logger.error(f"unexpected error in embedding passages: {str(e)}")
                raise
        
        logger.info(f"successfully embedded {len(texts)} passages")
        return embeddings
                
                
    async def embed_query(self, query: str) -> List[float]:
        
        query_to_embed = JinaEmbeddingRequest(
            model="jina-embeddings-v3",
            task="retrieval.query",
            dimensions=1024,
            input=[query]
        )
        
        try:
            response = await self.client.post(
                url=f"{self.base_url}/embeddings",
                headers=self.headers,
                json=query_to_embed.model_dump()
            )
            response.raise_for_status()
            result = JinaEmbeddingResponse(**response.json())
            embedding = result.data[0]["embedding"]
            
            logger.debug(f"query embedded: {embedding[0:20]} ...")
            return embedding
        
        except httpx.HTTPError as e:
            logger.error(f"error embedding query: {str(e)}")
            raise
        except Exception as e:
            logger.error(f"unexpected error embedding query: {str(e)}")
            raise
        
    
    async def close(self):
        await self.client.aclose()
        
    async def __aexit__(self, exc_type, exc, tb):
        await self.close()
        
    async def __aenter__(self):
        return self
        
        
