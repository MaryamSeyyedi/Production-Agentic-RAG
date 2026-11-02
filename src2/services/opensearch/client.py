import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta, timezone

from opensearchpy import OpenSearch, helpers
from opensearchpy.exceptions import RequestError, NotFoundError

from src2.config import get_settings, Settings
from src2.services.opensearch.query_builder import QueryBuilder
from src2.services.opensearch.index_config_hybrid import ARXIV_PAPERS_INDEX, ARXIV_PAPERS_CHUNKS_MAPPING, HYBRID_RRF_PIPELINE 


logger = logging.getLogger(__name__)



class OpenSearchClient:
    
    def __init__(self, host: str = "http://localhost:9200", settings: Optional[Settings] = None):
        
        self.host = host
        self.settings = get_settings() or settings
        self.index_name = f"{self.settings.opensearch.index_name}-{self.settings.opensearch.chunk_index_suffix}"
        self.client = OpenSearch(
            hosts=[host],
            http_compress=True,
            use_ssl=False,
            verify_certs=False,
            ssl_assert_hostname=False,
            ssl_show_warn=False
        )
        
        logger.info(f"opensearch client initialized with host: {self.host}")
           
        
    def create_index(self, force: bool = False) -> bool:
        
        try:
            if self.client.indices.exists(index=self.index_name):
                if force:
                    logger.info(f"deleting existing index: {self.index_name}")
                    self.client.indices.delete(index=self.index_name)
                else:
                    logger.info(f"index {self.index_name} already exists")
                    return False
            
            response = self.client.indices.create(index=self.index_name, body=ARXIV_PAPERS_CHUNKS_MAPPING)
            if response.get("acknowledged"):
                logger.info(f"index {self.index_name} successfully created")
                return True
            else:
                logger.error(f"failed to create index: {self.index_name}")
                return False
        
        except RequestError as e:
            logger.error(f"error creating index: {str(e)}")
            return False
        except Exception as e:
            logger.error(f"unexpected error creating index: {str(e)}")
            return False
    
    def index_paper(self, paper_data: Dict[str, Any]) -> bool:
        try:
            if "arxiv_id" not in paper_data:
               logger.error(f"missing arxiv_id in paper_data")
               return False
            if "created_at" not in paper_data:
                paper_data["created_at"] = datetime.now(timezone.utc).isoformat() 
            if "updated_at" not in paper_data:
                paper_data["updated_at"] = datetime.now(timezone.utc).isoformat()
            if isinstance(paper_data["authors"], list):
                paper_data["authors"] = " ,".join(paper_data["authors"])
                
            response = self.client.index(
                index=self.index_name,
                id=paper_data["arxiv_id"],
                body=paper_data,
                refresh=True
            )    
            
            if response.get("result") in ["created", "updated"]:
                logger.debug(f"paper index in opensearch: {paper_data["arxiv_id"]}")
                return True
            else:
                logger.error(f"opensearch failed to index paper: {paper_data["arxiv_id"]}")
                return False
        except Exception as e:
            logger.error(f"opensearch error indexing paper {paper_data.get("arxiv_id", "unknown")}")
            return False
                              
    def bulk_index_papers(self, papers: List[Dict[str, Any]]):
        
        results = {
            "success": 0,
            "failed": 0
        }
        
        for paper in papers:
            if self.index_paper(paper):
                results["success"] += 1
            else:
                results["failed"] += 1
        logger.info(f"opensearch bulk indexing completed: {results["success"]} successful and {results["failed"]} failed")
        return results
     
    # def search_papers(
    #     self,
    #     query: str,
    #     size: int = 10,
    #     from_: int = 0,
    #     fields: Optional[List[str]] = None,
    #     categories: Optional[List[str]] = None,
    #     track_total_hits: bool = True,
    #     latest_papers: bool = False,
    # ) -> Dict[str, Any]:
        
    #     try:
    #         query_builder = PaperQueryBuilder(
    #             query=query,
    #             size=size,
    #             from_=from_,
    #             fields=fields,
    #             categories=categories,
    #             track_total_hits=track_total_hits,
    #             latest_papers=latest_papers
    #         )
            
    #         search_body = query_builder.build()
            
    #         response = self.client.search(index=self.index_name, body=search_body)
            
    #         results = {"total": response["hits"]["total"]["value"], "hits":[]}
            
    #         for hit in response["hits"]["hits"]:
    #             paper = hit["_source"]
    #             paper["score"] = hit["_score"]
    #             if "highlight" in hit:
    #                 paper["highlights"] = hit["highlight"]
    #             results["hits"].append(paper)
            
    #         logger.info(f"search for query {query} returned {results["total"]} results")
    #         return results
        
    #     except NotFoundError:
    #         logger.error(f"opensearch index {self.index_name} not found")
    #         return {"total": 0, "hits": [], "error":"index not found"}
    #     except Exception as e:
    #         logger.error(f"opensearch search error: {str(e)}")
    #         return {"total": 0, "hits": [], "error":{str(e)}}
      
    def get_index_stats(self) -> Dict[str, Any]:
         try:
            if not self.client.indices.exists(index=self.index_name):
                return {
                        "index_name": self.index_name,
                        "document_count": 0,
                        "exists": False
                 }
            
            stats = self.client.indices.stats(index=self.index_name)
            index_stats = stats["indices"][self.index_name]["total"]
            
            return {
                "index_name": self.index_name,
                "document_count": index_stats["count"],
                "deleted_count": index_stats["docs"]["deleted"],
                "size_in_bytes": index_stats["indices"][self.index_name]["total"]["store"]["size_in_bytes"],
                "exists": True
            }
         except Exception as e:
             logger.error(f"error getting opensearch index stats: {str(e)}")
             return {
                        "index_name": self.index_name,
                        "document_count": 0,
                        "exists": False,
                        "error": str(e)
                        }
     
    def health_check(self):
        try:
            health = self.client.cluster.health()
            return health["status"] in ["green", "yellow"]
        except Exception as e:
            logger.error(f"error getting opensearch health check: {str(e)}")
            return False   
        
    def get_cluster_info(self) -> Optional[Dict[str, Any]]:
        try:
            info = self.client.info()
            return info
        except Exception as e:
            logger.error(f"error getting opensearch cluster info : {str(e)}")
            return None
    
    def get_cluster_health(self) -> Optional[Dict[str, Any]]:
        try:
            health = self.client.cluster.health()
            return health
        except Exception as e:
            logger.error(f"error getting opensearch cluster health: {str(e)}")
            return None
     
    def get_index_mappings(self) -> Optional[Dict[str, Any]]:
        try:
            mappings = self.client.indices.get_mapping(index=self.index_name)
            if mappings and self.index_name in mappings:
                return mappings[self.index_name].get("mappings", {})
            return {}
        except Exception as e:
            logger.error(f"error getting opensearch index mapping")
            return None
     
    def get_index_settings(self) -> Optional[Dict[str, Any]]:
        
        try:
            settings = self.client.indices.get_settings(index=self.index_name)
            if settings and self.index_name in settings:
                return settings[self.index_name].get("settings", {})
            return {}
        except Exception as e:
            logger.error(f"error getting opensearch index settings: {e}")
            return None
        
    def setup_indices(self, force: bool = False) -> Dict[str, bool]:
        
        results = {}
        results["hybrid_index"] = self._create_hybrid_index(force)
        results["rrf_pipeline"] = self._create_rrf_pipeline(force)
        return results
    
    def _create_hybrid_index(self, force: bool = False) -> bool:
        
        try:
            if force and self.client.indices.exists(index=self.index_name):
                self.client.indices.delete(index=self.index_name)
                logger.info(f"deleted existing hybrid index: {self.index_name}")
            
            if not self.client.indices.exists(index=self.index_name):
                self.client.indices.create(index=self.index_name, body=ARXIV_PAPERS_CHUNKS_MAPPING)
                logger.info(f"{self.index_name} hybrid index crated")
                return True

            logger.info(f"{self.index_name} hybrid index already exists")
            return False
        
        except Exception as e:
            logger.error(f"error creating hybrid index")
            raise
    
    def _create_rrf_pipeline(self, force: bool = False) -> bool:
        
        try:
            pipeline_id = HYBRID_RRF_PIPELINE["id"]
            
            if force:
                try:
                    self.client.ingest.get_pipeline(id=pipeline_id)
                    self.client.ingest.delete_pipeline(id=pipeline_id)
                    logger.info(f"{pipeline_id} RRF pipeline deleted")
                except Exception as e:
                    pass
            
            try:
                self.client.ingest.get_pipeline(id=pipeline_id)
                logger.info(f"{pipeline_id} RRf pipeline already exists")
                return False
            except Exception as e:
                pass
            
            pipeline_body = {
                "description": HYBRID_RRF_PIPELINE["description"],
                "phase_results_processors": HYBRID_RRF_PIPELINE["phase_results_processors"]
            }
            self.client.transport.perform_request(
                "PUT",
                f"/_search/pipeline/{pipeline_id}",
                body=pipeline_body
            )
            logger.info(f"{pipeline_id} rrf pipeline created")
            return True
        
        except Exception as e:
            logger.error(f"error creating rrf pipeline: {str(e)}")
            raise
        
    def _search_bm25_only(
        self,
        query: str,
        size: int,
        from_: int,
        categories: Optional[List[str]],
        latest: bool
    ) -> Dict[str, Any]:
        
        builder = QueryBuilder(
            query=query,
            size=size,
            from_=from_,
            categories=categories,
            latest_papers=latest,
            search_chunks=True
        )
        search_body = builder.build()
        
        response = self.client.search(index=self.index_name, body=search_body)
        results = {
            "total": response["hits"]["total"]["value"],
            "hits": []
        }
        
        for hit in response["hits"]["hits"]:
            chunk = hit["_source"]
            chunk["score"] = hit["_score"]
            chunk["chunk_id"] = hit["_id"]
            
            if "highlight" in hit:
                chunk["highlights"] = hit["highlight"]
            
            results["hits"].append(chunk)
        
        logger.info(f"BM25 search for {query} returned {results["total"]} results")
        return results
    
    def search_chunks_vector(
        self,
        query_embedding: List[float],
        size: int = 10,
        categories: Optional[List[str]] = None,      
    ) -> Dict[str, Any]:
        
        try:
            filter_clause = []
            if categories:
                filter_clause.append({"terms": {"categories": categories}})
                
            search_body = {
                "size": size,
                "query": {
                    "knn":{
                        "embedding":{
                            "vector": query_embedding,
                            "k": size
                        }
                    }
                },
                "_source": {"excludes": ["embedding"]}
            }
            
            if filter_clause:
                search_body["query"] = {"bool": {"must": [search_body["query"]], "filter": filter_clause}}
            
            response = self.client.search(index=self.index_name, body=search_body)
            results = {"total": response["hits"]["total"]["value"], "hits":[]}
            for hit in response["hits"]["hits"]:
                chunk = hit["_source"]
                chunk["score"] = hit["_score"]
                chunk["chunk_id"] = hit["_id"]
                results["hits"].append(chunk)
            
            return results
        
        except Exception as e:
            logger.error(f"vector search error: {e}")
            return {"total": 0, "hits": []}
                    
    def search_unified(
        self,
        query: str,
        query_embedding: Optional[List[float]] = None,
        size: int = 10,
        from_: int = 0,
        categories: Optional[List[str]] = None,
        latest: bool = False,
        use_hybrid: bool = True,
        min_score: float = 0.0
    ) -> Dict[str, Any]:
        
        try:
            if not query_embedding or not use_hybrid:
                return self._search_bm25_only(query=query, size=size, from_=from_, categories=categories, latest=latest)
            
            return self._search_hybrid_native(
                query=query,
                size=size,
                query_embedding=query_embedding,
                from_=from_,
                categories=categories,
                min_score=min_score
            )
        
        except Exception as e:
            logger.error(f"unified search error: {str(e)}")
            return {"total": 0, "hits": []}
        
    def search_papers(
        self,
        query: str,
        size: int,
        from_: int = 0,
        categories: Optional[List[str]] = None,
        latest: bool = True,
    ) -> Dict[str, Any]:
        return self._search_bm25_only(
            query=query,
            size=size,
            from_=from_,
            categories=categories,
            latest=latest
        )
    
    def _search_hybrid_native(
        self,
        query: str,
        query_embedding: List[float],
        from_: int = 0,
        size: int = 10,
        categories: Optional[List[str]] = None,
        min_score: float = 0.0,
    ) -> Dict[str, Any]:
       
        builder = QueryBuilder(
            query=query,
            size=size*2,
            from_=0,
            categories=categories,
            latest_papers=False,
            search_chunks=True
        )
        
        bm_25_search_body = builder._build_query()
        bm_25_query = bm_25_search_body["query"]
        highlight = bm_25_search_body["highlight"]
        source = bm_25_search_body["highlight"]
        
        hybrid_query = {
            "hybrid":{
                "queries":[
                    bm_25_query,
                    {
                        "knn":{
                            "embedding":{
                                "vector": query_embedding,
                                "k": size*2
                            }
                        }
                    }
                ]
            }
        }
        search_body = {
            "query": hybrid_query,
            "size": size,
            "highlight":highlight,
            "_source": source
        }
        
        response = self.client.search(
            index=self.index_name,
            body=search_body,
            params={
                "search_pipeline": HYBRID_RRF_PIPELINE["id"]
            }
        )
        results = {"total": response["hits"]["total"]["value"], "hits": []}
        
        for hit in results["hits"]["hits"]:
            if hit["_score"] < min_score:
                continue
            chunk = hit["_source"]
            chunk["score"] = hit["_score"]
            chunk["chunk_id"] = hit["_id"]
            if "highlight" in hit:
                chunk["highlight"] = hit["highlight"]
            results["hits"].append(chunk)
        
        results["total"] = len(results["hits"])
        return results
           
    def search_chunks_hybrid(
        self,
        query: str,
        query_embedding: List[float],
        size: int = 10,
        categories: Optional[List[str]] = None,
        min_score: float = 0.0,
    ) -> Dict[str, Any]:
        

        return self._search_hybrid_native(
            query=query,
            query_embedding=query_embedding,
            size=size,
            categories=categories,
            min_score=min_score
        )
         
    def index_chunk(self, chunk_data: Dict[str, Any], embedding: List[float]) -> bool:
        
        try:
            chunk_data["embedding"] = embedding
            response = self.client.index(index=self.index_name, body=chunk_data, refresh=True)
            return response["result"] in ["created", "updated"]
        
        except Exception as e:
            logger.error(f"error indexing chunk: {str(e)}")
            raise 
        
    def bulk_index_chunks(self, chunks: List[Dict[str, Any]]) -> Dict[str, int]:
        
        try:
            actions = []
            for chunk in chunks:
                chunk_data = chunk["chunk_data"].copy()
                chunk_data["embedding"] = chunk["embedding"]
                
                action = {"_index": self.index_name, "_source": chunk_data}
                actions.append(action)
                
            success, failed = helpers.bulk(self.client, actions, refresh=True)
            logger.info(f"bulk index finished with {success} success and {failed} failure")
            return {"success": success, "failed": failed}
        
        except Exception as e:
            logger.error(f"bulk chunk indexing error")
            raise
    
    def delete_paper_chunks(self, arxiv_id: str) -> bool:
        
        try:
            delete_body = {
                "query": {"term": {"arxiv_id": arxiv_id}}
            }
            
            response = self.client.delete_by_query(index=self.index_name, body=delete_body)
            deleted = response.get("deleted", 0)
            logger.info(f"deleted {deleted} chunks of the paper {arxiv_id}")
            return deleted > 0
        
        except Exception as e:
            logger.error(f"error deleting chunks of paper {arxiv_id}: {str(e)}")
            return False
    
    def get_chunks_by_paper(self, arxiv_id: str) -> List[Dict[str, Any]]:
    
        try:
            search_body = {
                "query": {"term": {"arxiv_id": arxiv_id}},
                "size": 100,
                "sort": [{"chunk_index": "asc"}],
                "_source": {"excludes": ["embedding"]}
            }
            
            response = self.client.search(index=self.index_name, body=search_body)
            chunks = []
            for hit in response["hits"]["hits"]:
                chunk = hit["_source"]
                chunk["chunk_id"] = hit["_id"]
                chunks.append(chunk)
                
            return chunks

        except Exception as e:
            logger.error(f"error getting chunks: {str(e)}")
            return []
    
    
    