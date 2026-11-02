import pytest

async def test_search_endpoint(client):
    
    data = {"query": "artificial intelligence", "size": 5}
    
    response = await client.post("/api/v1/hybrid-search/", json=data)
    
    assert response.status_code == 200
    data = response.json()
    assert data["query"] == "artificial intelligence"
    assert "size" in data
    assert "total" in data
    assert "from" in data
    assert "query" in data
    assert "hits" in data
    assert isinstance(data["total"], int)
    assert isinstance(data["hits"], list)
    
    
async def test_search_endpoint_with_latest_papers(client):
    
    data = {"query": "artificial intelligence", "size": 5, "latest_papers": True, "use_hybrid": False}
        
    response = await client.post("/api/v1/hybrid-search/", json=data)

    
    assert response.status_code == 200
    data = response.json()
    assert data["query"] == "artificial intelligence"
    
    
async def test_search_endpoint_with_categories(client):
    
    data = {"query": "artificial intelligence", "size": 5, "categories": ["cs.AI"], "use_hybrid": False}
            
    response = await client.post("/api/v1/hybrid-search/", json=data)
    
    assert response.status_code == 200
    data = response.json()
    assert data["query"] == "artificial intelligence"
    
    
async def test_search_endpoint_with_validation_errors(client):
    
    response = await client.post("/api/v1/hybrid-search/", json={"query": ""})
    assert response.status_code == 422

    response = await client.post("/api/v1/hybrid-search/", json={"query": "test", "size": 0})
    assert response.status_code == 422

    response = await client.post("/api/v1/hybrid-search/", json={"size": 10})
    assert response.status_code == 422

async def test_search_endpoint_with_pagination(client):
    
    data = {"query": "artificial intelligence", "size": 15, "from": 5, "categories": ["cs.AI"], "use_hybrid": False}
                
    response = await client.post("/api/v1/hybrid-search/", json=data)
    
    assert response.status_code == 200
    data = response.json()
    assert data["query"] == "artificial intelligence"
    
    
async def test_search_endpoint_full(client):
    
    data = {
            "query": "artificial intelligence",
            "size": 15,
            "from": 5,
            "categories": ["cs.AI"],
            "latest_papers": True,
            "use_hybrid": False,
        }
    
    response = await client.post("/api/v1/hybrid-search/", json=data)

    assert response.status_code == 200
    data = response.json()

    assert data["query"] == "artificial intelligence"
    assert isinstance(data["total"], int)
    assert isinstance(data["hits"], list)

    for hit in data["hits"]:
        assert "arxiv_id" in hit
        assert "title" in hit
        assert "score" in hit
               
    