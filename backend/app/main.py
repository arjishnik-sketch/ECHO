"""ECHO Intelligence FastAPI Application Entrypoint."""

import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.core.config import settings
from backend.app.core.errors import EchoException
from backend.app.db.session import SessionLocal, check_db_connection
from backend.app.services.market_service import seed_reference_data
from backend.app.services.instrument_service import ensure_seed_universe
from backend.app.api.v1.router import api_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("echo.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown lifecycle handler."""
    logger.info("Initializing ECHO Intelligence service...")
    # Verify DB connectivity and bootstrap baseline data if DB is available
    if check_db_connection():
        logger.info("PostgreSQL connection confirmed. Seeding reference data...")
        with SessionLocal() as db:
            try:
                seed_reference_data(db)
                ensure_seed_universe(db)
                logger.info("Reference markets and seed universe initialized.")
            except Exception as exc:
                logger.error(f"Error during baseline data seeding: {exc}")
    else:
        logger.warning("PostgreSQL connection check failed during startup; running with degraded DB capability.")
    
    yield
    logger.info("ECHO Intelligence shutting down.")


app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Evidence-driven Cross-market Historical Observation Platform for Indian and Global Equities.",
    version="0.1.0",
    openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
    docs_url=f"{settings.API_V1_PREFIX}/docs",
    redoc_url=f"{settings.API_V1_PREFIX}/redoc",
    lifespan=lifespan,
)

# CORS middleware configured strictly to allowed origins
origins = settings.cors_origins_list
logger.info(f"Configuring CORS origins: {origins}")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(EchoException)
async def echo_exception_handler(request: Request, exc: EchoException):
    """Handle custom application exceptions with standardized error payload."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.code,
                "message": exc.message,
                "details": exc.details,
            }
        },
    )


# Mount API v1 router
app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.get("/", tags=["Root"])
def root():
    return {
        "service": settings.PROJECT_NAME,
        "version": "0.1.0",
        "documentation": f"{settings.API_V1_PREFIX}/docs",
        "health": f"{settings.API_V1_PREFIX}/health",
    }
