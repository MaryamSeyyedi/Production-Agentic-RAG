import os

import pytest

from src2.config import Settings


def test_settings_initialization():
    
    settings = Settings()
    
    assert settings.app_version == "0.1.0"
    assert settings.service_name == "rag-api"
    assert settings.environment == "development"
    assert settings.debug == True
    
def test_settings_opensearch_defaults():
    
    settings = Settings()
    
    assert settings.opensearch.host == "http://localhost:9200"
    assert settings.opensearch.index_name == "arxiv-papers"
    
def test_settings_postgress_defaults():
    
    settings = Settings()
    
    assert settings.postgres_max_overflow == 0
    assert settings.postgres_echo_sql == False
    assert settings.postgres_pool_size == 20
    assert "postgresql://" in settings.postgres_database_url
    
def test_settings_ollama_default():
    
    settings = Settings()
    
    assert settings.ollama_host in ["http://localhost:11434", "http://ollama:11434"]
    