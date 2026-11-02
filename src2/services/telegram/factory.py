import logging
from typing import Optional

from src2.services.telegram.bot import TelegramBot
from src2.config import get_settings


logger = logging.getLogger(__name__)


def make_telegram_service(
    opensearch_client,
    ollama_client,
    embeddings_client,
    langfuse_tracer = None,
    cache_client=None
) -> Optional[TelegramBot]:
    
    settings = get_settings()
    
    if not settings.telegram.enabled:
        logger.warning(f"telegram is not enabled")
        return None
    
    if not settings.telegram.bot_token:
        logger.warning(f"telegram bot token is required")
        return None
    
    
    telegram_bot = TelegramBot(
        bot_token=settings.telegram.bot_token,
        opensearch_client=opensearch_client,
        ollama_client=ollama_client,
        embeddings_client=embeddings_client,
        # langfuse_tracer=langfuse_tracer,
        cache_client=cache_client
    )
    
    logger.info(f"telegram bot generated sucessfully")
    return telegram_bot