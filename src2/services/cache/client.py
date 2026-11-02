import logging
import json
import hashlib
from datetime import timedelta
from typing import Optional

import redis

from src2.config import RedisSettings
from src2.schemas.api.ask import AskRequest, AskResponse

logger = logging.getLogger(__name__)


class CacheClient:
    
    def __init__(
        self,
        redis_client: redis.Redis,
        settings: RedisSettings
    ):
        self.redis = redis_client
        self.settings = settings
        self.ttl = settings.ttl_hours
        
    def _generate_cache_key(self, request: AskRequest):
        
        key_data = {
            "query": request.query,
            "top_k": request.top_k,
            "model": request.model,
            "use_hybrid": request.use_hybrid,
            "categories": request.categories if request.categories else []
        }
        key_string = json.dumps(key_data, sort_keys=True)
        key_hash = hashlib.sha256(key_string.encode()).hexdigest()[:16]
        
        return f"exact_cache:{key_hash}"
    
    
    async def store_response(self, request: AskRequest, response: AskResponse) -> bool:
        
        try:
            cache_key = self._generate_cache_key(request=request)
            result = self.redis.set(cache_key, response.model_dump_json(), ex=self.ttl)
            
            if result:
                logger.info(f"response stored in the cache with the key: {cache_key[:16]}")
                return True
            else:
                logger.error(f"failure in storing response in cache")
                return False
        
        except Exception as e:
            logger.error(f"failure in storing response in cache: {str(e)}")
            return False
              
        
    async def find_cached_response(self, request: AskRequest) -> Optional[AskResponse]:
        
        try:
            cache_key = self._generate_cache_key(request=request)
            cached_response = self.redis.get(cache_key)
            
            if cached_response:
                try:
                    response_data = json.loads(cached_response)
                    logger.info(f"response retrieved from the cache")
                    return AskResponse(**response_data)
                except:
                    logger.warning(f"failure in deserializing cached response")
                    return None
            
            return None
        
        except Exception as e:
            logger.error(f"failure checking cache: {str(e)}")
            return None
        