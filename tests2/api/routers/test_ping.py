import pytest

async def test_health_check(client):
    
    response = await client.get("/api/v1/health")
    data = response.json()
    
    assert response.status_code == 200
    assert "status" in data
    assert "service_name" in data 
    assert "services" in data 
    assert "version" in data
    