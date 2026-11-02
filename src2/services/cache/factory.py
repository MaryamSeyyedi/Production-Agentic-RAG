import logging

import redis

from src2.config import Settings
from src2.services.cache.client import CacheClient


logger = logging.getLogger(__name__)


def make_redis_client(settings: Settings):
    
    try:
        client = redis.Redis(
            host=settings.redis.host,
            port=settings.redis.port,
            db=settings.redis.db,
            socket_timeout=settings.redis.socket_timeout,
            socket_connect_timeout=settings.redis.socket_connect_timeout,
            decode_responses=settings.redis.decode_response,
            password=settings.redis.password if settings.redis.password else None,
            retry_on_error=[redis.ConnectionError, redis.TimeoutError],
            retry_on_timeout=True
        )
        
        client.ping()
        logger.info(f"successfully connected to redis on host: {settings.redis.host} and port: {settings.redis.port}")
        return client
    
    except redis.ConnectionError as e:
        logger.error(f"redis connection failure: {str(e)}")
        raise
    except Exception as e:
        logger.error(f"unknown error connecting to redis: {str(e)}")
        raise
        
        
        
        
def cache_client(settings: Settings) -> CacheClient:
    
    try:
        redis_client = make_redis_client(settings)
        cache_client = CacheClient(
            redis_client=redis_client,
            settings=settings.redis
        )
        logger.info(f"cache client created successfully")
        return cache_client
    except Exception as e:
        logger.error(f"creating cache client failure: {str(e)}")
        raise