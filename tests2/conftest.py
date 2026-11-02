import pytest
from polyfactory.factories.pydantic_factory import ModelFactory

from src2.config import Settings
from src2.schemas.ask import AskRequest, PaperSource
from src2.schemas.arxiv.paper import PaperCreate, PaperResponse

@pytest.fixture
def settings() -> Settings:
    return Settings()

class PaperCreateFactory(ModelFactory[PaperCreate]):
    ...

class PaperResponseFactory(ModelFactory[PaperResponse]):
    ...
    
class AskRequestFactory(ModelFactory[AskRequest]):
    ...
    
class PaperSourceFactory(ModelFactory[PaperSource]):
    ...
    


@pytest.fixture
def paper_create_data() -> PaperCreate:
    return PaperCreateFactory.build()

@pytest.fixture
def paper_response_data() -> PaperResponse:
    return PaperResponseFactory.build()

@pytest.fixture
def ask_request_data() -> AskRequest:
    return AskRequestFactory.build()

@pytest.fixture
def paper_source_data() -> PaperSource:
    return PaperSourceFactory.build()