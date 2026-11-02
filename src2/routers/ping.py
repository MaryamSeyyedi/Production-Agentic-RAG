from fastapi import APIRouter
from sqlalchemy import text

from src2.dependencies import SettingsDep, DatabaseDep, OpenSearchDep
from src2.schemas.api.health import HealthResponse, ServiceStatus
from src2.services.ollama.client import OllamaClient
from src2.exceptions import OllamaException, OllamaTimeoutError, OllamaConnectionError

router = APIRouter()

@router.get("/ping", tags=["Health"])
async def ping():
    return {"status": "ok", "message":"pong"}

@router.get("/health", response_model=HealthResponse, tags=["Health"])
async def health_check(settings: SettingsDep, db: DatabaseDep, opensearch_client: OpenSearchDep):

    services = {}
    overall_status = "ok"
    
    def _check_service(name: str, check_func, *args, **kwargs):
        try:
            if kwargs.get('is_async'):
                return check_func(*args)
            result = check_func(*args)
            services[name] = result
            if result.status != "healthy":
                nonlocal overall_status
                overall_status = "degraded"
        except Exception as e:
            services['name'] = ServiceStatus(status="unhealthy", message=str(e))
            overall_status = "degraded"
            
    def _check_database():
        with db.get_session() as session:
            session.execute(text("SELECT 1"))
        return ServiceStatus(status="healthy", message="connected successfully")
    
    def _check_opensearch():
        if not opensearch_client.health_check():
            return ServiceStatus(status="unhealthy", message="not responding")
        stats = opensearch_client.get_index_stats()
        return ServiceStatus(
            status="healthy",
            message=f"Index '{stats.get('index_name', 'unknown')}' with {stats.get('document_count', 0)} documents"
        )


    # synchronous checks
    _check_service("database", _check_database)
    _check_service("opensearch", _check_opensearch)
    
    # ollama async check
    try:
        ollama_client = OllamaClient(settings)
        ollama_health = await ollama_client.health_check()
        services["ollama"] = ServiceStatus(status=ollama_health['status'], message=ollama_health['message'])
        if ollama_health["status"] != "healthy":
            overall_status = "degraded"
    except Exception as e:
        services['ollama'] = ServiceStatus(status="unhealthy", message=str(e))
        overall_status = "degraded"
        
    return HealthResponse(
        status=overall_status,
        version=settings.app_version,
        environment=settings.environment,
        service_name=settings.service_name,
        services=services
    )


# @router.get(
#     "/health",
#     response_model=HealthResponse,
#     summary="health check",
#     description="check the health and status of the API service and db connectivity",
#     response_description="service health info",
#     tags=["Health"]
#     )
# async def health_check(settings: SettingsDep, database: DatabaseDep) -> HealthResponse:
    
#     services = {}
#     overall_status = "ok"
    
#     try:
#         with database.get_session() as session:
#             session.execute(text("SELECT 1"))
#             services["database"] = ServiceStatus(status="healthy", message="connected successfully")
            
#     except Exception as e:
#         services["database"] = ServiceStatus(status="unhealthy", message="connection failed: {e}")
#         overall_status = "degraded"
        
#     try:
#         ollama_client = OllamaClient(settings)
#         ollama_health = await ollama_client.health_check()
#         services["ollama"] = ServiceStatus(status=ollama_health["status"], message=ollama_health["message"])
#         if ollama_health["status"] != "healthy":
#             overall_status = "degraded"
    
#     except OllamaConnectionError as e:
#         services["ollama"] = ServiceStatus(status="unhealthy", message=f"can not connect to ollama: {str(e)}")
#         overall_status = "degraded"
    
#     except OllamaTimeoutError as e:
#         services["ollama"] = ServiceStatus(status="unhealthy", message=f"ollama timeout: {str(e)}")        
#         overall_status = "degraded"
    
#     except OllamaException as e:
#         services["ollama"] = ServiceStatus(status="unhealthy", message=f"ollama error: {str(e)}")        
#         overall_status = "degraded"
            
#     except Exception as e:
#         services["ollama"] = ServiceStatus(status="unhealthy", message=f"ollama check failed: {str(e)}")
#         overall_status = "degraded"
        
#     return HealthResponse(
#         status=overall_status,
#         version=settings.app_version,
#         environment=settings.environment,
#         service_name=settings.service_name,
#         services=services
#     )