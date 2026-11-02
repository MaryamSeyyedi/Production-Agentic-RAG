from functools import lru_cache

from src2.config import Settings, get_settings
from src2.services.langfuse.client import LangfuseTracer


@lru_cache(maxsize=1)
def make_langfuse_tracer() -> LangfuseTracer:
    
    settings = get_settings()
    langfuse_tracer = LangfuseTracer(settings=settings)
    return langfuse_tracer