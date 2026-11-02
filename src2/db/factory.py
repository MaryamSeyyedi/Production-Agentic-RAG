from src2.db.interfaces.base import BaseDatabase
from src2.db.interfaces.postgesql import PostgeSQLSettings, PostgreSQLDatabase

from src2.config import get_settings

def make_database() -> BaseDatabase:
    """factory function to create a db instance

    Returns:
        BaseDatabase: instance of the db
    """
    
    settings = get_settings()
    config = PostgeSQLSettings(
        database_url=settings.postgres_database_url,
        echo_sql=settings.postgres_echo_sql,
        pool_size=settings.postgres_pool_size,
        max_overflow=settings.postgres_max_overflow
    )
    
    database = PostgreSQLDatabase(config=config)
    database.startup()
    return database