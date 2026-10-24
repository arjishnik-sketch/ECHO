"""Health check endpoint."""

from fastapi import APIRouter
from backend.app.schemas.common import HealthResponse
from backend.app.core.config import settings
from backend.app.db.session import check_db_connection
from backend.app.providers.factory import get_data_provider

router = APIRouter()


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Service Health Check",
    description="Inspect overall service status, PostgreSQL connectivity, and data provider operational state.",
)
def get_health() -> HealthResponse:
    db_ok = check_db_connection()
    provider = get_data_provider()
    provider_ok = provider.check_health()

    status_str = "healthy" if (db_ok and provider_ok) else "degraded"

    return HealthResponse(
        status=status_str,
        environment=settings.ENVIRONMENT,
        database_connected=db_ok,
        active_provider=settings.ECHO_DATA_PROVIDER,
        provider_available=provider_ok,
        version="0.1.0",
    )


@router.get(
    "/ready",
    summary="Readiness Probe",
    description="Kubernetes / Orchestration readiness probe returning 200 if database and provider are operational.",
)
def get_ready():
    db_ok = check_db_connection()
    provider = get_data_provider()
    provider_ok = provider.check_health()

    if db_ok and provider_ok:
        return {"status": "ready", "database": "connected", "provider": "operational"}
    
    from fastapi.responses import JSONResponse
    return JSONResponse(
        status_code=503,
        content={"status": "not_ready", "database": "connected" if db_ok else "disconnected", "provider": "operational" if provider_ok else "unavailable"},
    )
