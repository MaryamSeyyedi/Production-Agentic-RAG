import logging
from contextlib import contextmanager
from typing import ContextManager, Optional, Generator

from pydantic import Field
from pydantic_settings import BaseSettings

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import Session, sessionmaker

from src2.db.interfaces.base import BaseDatabase


logger = logging.getLogger(__name__)


class PostgeSQLSettings(BaseSettings):
    """PostgreSQL config settings"""
    
    database_url: str = Field(
        default="postgresql://rag_user:rag_password@localhost:5432/rag_db",
        description="PostgreSQL database URL"
    )
    echo_sql: bool = Field(default=False, description="enable sql query logging")
    pool_size: int = Field(default=20, description="database connection pool size")
    max_overflow: int = Field(default=0, description="maximum pool overflow")
    
    class Config:
        env_prefix = "POSTGRES_"
        

Base = declarative_base()

class PostgreSQLDatabase(BaseDatabase):
    """PostgreSQL database implementation"""
    
    def __init__(self, config: PostgeSQLSettings):
        self.config = config
        self.engine: Optional[Engine] = None
        self.session_factory: Optional[sessionmaker] = None
        
    def startup(self) -> None:
        """initialize the db connection"""
        
        try:
            logger.info(f"trying to connect to PostgreSQL at: {self.config.database_url.split('@')[1] if '@' in self.config.database_url else 'localhost'}")
            self.engine = create_engine(
                self.config.database_url,
                echo=self.config.echo_sql,
                pool_size=self.config.pool_size,
                max_overflow=self.config.max_overflow,
                pool_pre_ping=True
            )
            self.session_factory = sessionmaker(
                bind=self.engine,
                expire_on_commit=False
            )
            
            # test the connection
            assert self.engine is not None
            with self.engine.connect() as connect:
                connect.execute(text("SELECT 1"))
                logger.info("database connection test: successful")
            
            # check existing tables before creation
            inspector = inspect(self.engine)
            existing_tables = inspector.get_table_names()
            
            # create tables if they don't exist
            Base.metadata.create_all(bind=self.engine)
            
            # check if new tables are created
            updated_tables = inspector.get_table_names()
            new_tables = set(updated_tables) - set(existing_tables)
            
            if new_tables:
                logger.info(f"new tables created: {' ,'.join(new_tables)}")
            else:
                logger.info(f"all tables already exist. no new tables created")
                
            logger.info("PostgreSQL DB initialized sucessfully")
            assert self.engine is not None
            logger.info(f"DB: {self.engine.url.database}")
            logger.info(f"total_tables: {' ,'.join(updated_tables) if updated_tables else 'None'}")
            logger.info(f"DB connection established")
        
        except Exception as e:
            logger.error(f"failed to initialize PostgreSQL db: {e}")
            
    def teardown(self) -> None:
        """close the db connection"""
        if self.engine:
            self.engine.dispose()
            logger.info("PostgreSQL DB connection closed")
    
    @contextmanager
    def get_session(self) -> Generator[Session, None, None]:
        """get a db session"""
        if not self.session_factory:
            raise RuntimeError("database not initialized. call startup() first")
       
        session = self.session_factory()
        try:
            yield session
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
        
