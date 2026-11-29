"""Live market data integration smoke tests.

These tests invoke actual external providers over live network connections.
Run explicitly with: pytest backend/tests/smoke/
Excluded from offline deterministic CI regression runs.
"""

import pytest
from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


@pytest.mark.smoke
def test_live_index_quotes():
    """Live smoke test: check index quotes against upstream gateway."""
    response = client.get("/api/v1/market-data/index-quotes")
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 5


@pytest.mark.smoke
def test_live_market_regime():
    """Live smoke test: check market regime against live index feeds."""
    response = client.get("/api/v1/market-data/regime")
    assert response.status_code == 200
    data = response.json()
    assert "regime_classification" in data


@pytest.mark.smoke
def test_live_providers_telemetry():
    """Live smoke test: check actual operational telemetry."""
    response = client.get("/api/v1/market-data/providers-telemetry")
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 4
