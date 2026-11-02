import os
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from src2.config import get_settings
from src2.db.factory import make_database
from src2.routers import ping, ask, papers

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    
    logger.info("Starting RAG API")
    
    settings = get_settings()
    app.state.settings = settings
    
    database = make_database()
    app.state.database = database
    logger.info("db connected")
    
    app.state.pdf_parser_service = None
    app.state.opensearch_service = None
    app.state.llm_servie = None
    
    logger.info("API ready!")
    yield
    
    database.teardown()
    logger.info("API shutdown completed")
    

app = FastAPI(
    title="arxiv paper curator API",
    description="Paper curator with RAG",
    version=os.getenv("APP_VERSION", "0.1.0"),
    root_path="/api/v1",
    lifespan=lifespan
)

app.include_router(ping.router)
app.include_router(ask.router)
app.include_router(papers.router)

if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(app, host="0.0.0.0", port=8000)