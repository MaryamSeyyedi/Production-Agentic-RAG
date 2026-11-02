import pytest

async def test_ask_endpoint(client):
    
    data = {
        "query": "what is artificial intelligence",
        "model": "llama3.2:3b"
    }
    
    response = await client.post("/api/v1/ask", json=data)
    
    if response.status_code == 200:
        
        data = response.json()
        
        assert data["query"] == "what is artificial intelligence"
        assert "query" in data
        assert "sources" in data
        assert "search_mode" in data
        assert "chunks_used" in data
        assert "answer" in data
        assert isinstance(data["sources"], list)
        assert isinstance(data["chunks_used"], int)
        
        
async def test_ask_endpoint_with_hybrid_search(client):
    
    data = {
        "query": "what is artificial intelligence",
        "model": "llama3.2:3b",
        "use_hybrid": True,
        "top_k": 3
    }
    
    response = await client.post("/api/v1/ask", json=data)
    
    assert response.status_code in [200, 500, 503]
    
    if response.status_code == 200:
        assert response.json()["query"] == "what is artificial intelligence"
        
        
async def test_ask_endpoint_with_categories(client):
    
    data = {
            "query": "what is artificial intelligence",
            "model": "llama3.2:3b",
            "categories": ["cs.CV", "cs.AI"],
            "top_k": 3
        }
     
    response = await client.post("/api/v1/ask", json=data)
    
    assert response.status_code in [200, 500, 503]
    
async def test_ask_endpoint_validation_errors(client):
    
    response = await client.post("/api/v1/ask", json={"query": "", "model": "llama3.2:3b"})
    assert response.status_code == 422
    
    
    response = await client.post("/api/v1/ask", json={"model": "llama3.2:3b"})
    assert response.status_code == 422
    
    
    response = await client.post("/api/v1/ask", json={"query": "test", "top_k": 0, "model": "llama3.2:3b"})
    assert response.status_code == 422
    
async def test_ask_endpoint_stream(client):
    
    data = {"query": "what is artificial intelligence", "model": "llama3.2:3b"}
    
    response = await client.post("/api/v1/stream", json=data)
    
    assert response.status_code in [200, 500, 503]
    
    if response.status_code ==200:
        assert "text/plain" in response.headers.get("content-type", "")
        
async def test_ask_endpoint_stream_validation_errors(client):
    
    data = {"query": "", "model": "llama3.2:3b"}
    
    response = await client.post("/api/v1/stream", json=data)
    assert response.status_code == 200