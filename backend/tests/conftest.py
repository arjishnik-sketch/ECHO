"""Pytest fixtures and configuration."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.main import app
from backend.app.core.config import settings
from backend.app.db.session import get_db, SessionLocal
from backend.app.services.market_service import seed_reference_data
from backend.app.services.instrument_service import ensure_seed_universe


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    """Ensure database has reference markets and instruments seeded for tests."""
    settings.ENABLE_DEMONSTRATION_FIXTURES = True
    with SessionLocal() as db:
        seed_reference_data(db)
        ensure_seed_universe(db)
    yield
    import logging
    logging.raiseExceptions = False
    from backend.app.scanner.service import shutdown_scanner_executor
    shutdown_scanner_executor(wait=True, cancel_futures=True)


@pytest.fixture
def client():
    """FastAPI test client."""
    with TestClient(app) as test_client:
        yield test_client
