from pydantic import Field, BaseModel
from typing import Optional, Dict

class ServiceStatus(BaseModel):
    """Individual service status"""
    
    status: str = Field(..., description="service status", example="healthy")
    message: Optional[str] = Field(None, description="status message", example="conneected")
    

class HealthResponse(BaseModel):
    
    status: str = Field(..., description="overall health status", example="ok")
    version: str = Field(..., description="app version", example="0.1.0")
    environment: str = Field(..., description="deployment environment", example="development")
    service_name: str = Field(..., description="service identifier", example="rag-api")
    services: Optional[Dict[str, ServiceStatus]] = Field(None, description="individual service statuses")
        
    class Config:
        
        json_schema_extra = {
            "example":{
                "status": "ok",
                "version": "0.1.0",
                "environment": "development",
                "service_name": "rag_api",
                "services": {
                    "database": {"status": "healthy", "message":"connected"},
                    "pdf_parser":{"status":"healthy", "message":"docling parser is ready"}
                }
            }
        }