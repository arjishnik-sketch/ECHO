"""Application configuration management for ECHO Intelligence."""

import json
from typing import List, Union, Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings with environment variable bindings."""

    ENVIRONMENT: str = "development"
    PROJECT_NAME: str = "ECHO Intelligence"
    API_V1_PREFIX: str = "/api/v1"
    HOST: str = "127.0.0.1"
    PORT: int = 8000

    # PostgreSQL Database
    POSTGRES_SERVER: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "echo_db"
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "postgres"
    DATABASE_URL: str = Field(
        default="postgresql://postgres:postgres@localhost:5432/echo_db",
        description="SQLAlchemy compatible database URL",
    )

    # CORS Configuration - raw string or list
    CORS_ORIGINS: Union[str, List[str]] = "http://localhost:3000,http://127.0.0.1:3000"

    # Data Provider Configuration
    ECHO_DATA_PROVIDER: str = "yfinance"
    ECHO_PROVIDER_CACHE_TTL_SECONDS: int = 300
    ECHO_PROVIDER_RATE_LIMIT_PER_MIN: int = 60

    # Indian Market Data Provider Credentials (Phase 1 Qualification)
    # Read exclusively from environment variables; never hardcoded
    SAMCO_API_KEY: Optional[str] = None
    SAMCO_API_SECRET: Optional[str] = None
    BREEZE_API_KEY: Optional[str] = None
    BREEZE_API_SECRET: Optional[str] = None
    BREEZE_SESSION_TOKEN: Optional[str] = None

    # Frontend Public URL
    NEXT_PUBLIC_API_URL: str = "http://localhost:8000/api/v1"

    # Operational Universe Configuration (India-First Scope)
    OPERATIONAL_EXCHANGES: Union[str, List[str]] = "NSE,BSE"
    GLOBAL_MARKET_ENABLED: bool = False
    ENABLE_DEMONSTRATION_FIXTURES: bool = False

    # Scheduler Persistence Configuration
    SCHEDULER_STATE_FILE: Optional[str] = None

    # Security & Authentication
    ECHO_API_KEY: Optional[str] = None
    ECHO_ADMIN_KEY: Optional[str] = None
    ECHO_ARTIFACT_SIGNING_KEY: Optional[str] = None
    ECHO_AUTH_ENABLED: bool = False
    AUDIT_LOG_ENABLED: bool = True
    MAX_REQUEST_SIZE_BYTES: int = 10_000_000  # 10 MB limit

    model_config = SettingsConfigDict(
        env_file=(".env", "backend/.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def operational_exchanges_list(self) -> List[str]:
        if isinstance(self.OPERATIONAL_EXCHANGES, list):
            return [e.upper() for e in self.OPERATIONAL_EXCHANGES]
        if isinstance(self.OPERATIONAL_EXCHANGES, str):
            val = self.OPERATIONAL_EXCHANGES.strip()
            if val.startswith("[") and val.endswith("]"):
                try:
                    return [e.upper() for e in json.loads(val)]
                except Exception:
                    pass
            return [e.strip().upper() for e in val.split(",") if e.strip()]
        return ["NSE", "BSE"]

    @property
    def scheduler_state_path(self):
        from pathlib import Path
        if self.SCHEDULER_STATE_FILE:
            return Path(self.SCHEDULER_STATE_FILE)
        # Default relative to project root / backend / data
        base_dir = Path(__file__).resolve().parents[2]
        return base_dir / "backend" / "data" / "scheduler_state.json"

    @property
    def cors_origins_list(self) -> List[str]:
        if isinstance(self.CORS_ORIGINS, list):
            return self.CORS_ORIGINS
        if isinstance(self.CORS_ORIGINS, str):
            val = self.CORS_ORIGINS.strip()
            if val.startswith("[") and val.endswith("]"):
                try:
                    return json.loads(val)
                except Exception:
                    pass
            return [origin.strip() for origin in val.split(",") if origin.strip()]
        return ["http://localhost:3000", "http://127.0.0.1:3000"]


settings = Settings()
