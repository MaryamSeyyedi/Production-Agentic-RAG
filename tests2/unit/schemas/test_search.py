from pydantic import ValidationError
import pytest

from src2.schemas.api.search import SearchHit, SearchRequest, SearchResponse


def test_search_request_valid():
    
    request = SearchRequest(
        query="artificial intelligence",
        categories=["cs.AI", "cs.LG"],
        size=5,
        latest_papers=True
    )
    
    assert request.query == "artificial intelligence"
    assert request.categories == ["cs.AI", "cs.LG"]
    assert request.size == 5
    assert request.latest_papers == True

def test_search_request_defaults():
    
    request = SearchRequest(query="artificial intelligence")
    
    assert request.latest_papers == False
    assert request.categories is None
    assert request.size == 10
    assert request.from_ == 0
    assert request.query == "artificial intelligence"
    
    
def test_search_hit_creation():
    
    hit = SearchHit(
       abstract="this is paper abstract",
       arxiv_id="2026.12345v1",
       title="paper title",
       published_date="2026-01-01T00.00.00z",
       pdf_url="https://arxiv.org/pdf/2026.12345v1.pdf",
       score=1.5,
       highlights={"title": ["<mark> paper</mark> title"]},
       authors="maryam seyyedi, zahra seyfi"
    )
    
    assert hit.arxiv_id == "2026.12345v1"
    assert hit.title == " paper title"
    assert hit.score == 1.5
    assert hit.highlights == {"title": ["<mark> paper</mark> title"]}
    
    
def test_search_response_creation():
    
    hits = [SearchHit(
           abstract="this is paper abstract",
           arxiv_id="2026.12345v1",
           title="paper title",
           published_date="2026-01-01T00.00.00z",
           pdf_url="https://arxiv.org/pdf/2026.12345v1.pdf",
           score=1.5,
           highlights={"title": ["<mark> paper</mark> title"]},
           authors="maryam seyyedi, zahra seyfi"
        )]
    
    response = SearchResponse(
        query="test query",
        total=1,
        hits=hits,
        **{"from": 0}
    )
    
    assert response.query == "test query"
    assert response.total == 1
    assert response.error == None
    assert len(response.hits) == 1