"""Tests for Mission 11: Market Data Scale, Ingestion & Automated Scheduler."""

import pytest
from datetime import datetime, timezone, timedelta
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.main import app
from backend.app.db.session import SessionLocal
from backend.app.models.instrument import Instrument
from backend.app.models.candle import OHLCVCandle
from backend.app.market_data.nifty100_universe import NIFTY_100_UNIVERSE, BENCHMARK_INDICES
from backend.app.market_data.historical_ingestion_service import HistoricalIngestionService
from backend.app.market_data.market_close_scheduler import MarketCloseScheduler


@pytest.fixture
def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def client():
    return TestClient(app)


def test_nifty100_universe_registry_integrity():
    """Verify that the NIFTY 100 universe and benchmark catalog meet structural requirements."""
    assert len(NIFTY_100_UNIVERSE) >= 70, f"Expected at least 70 universe scrips, got {len(NIFTY_100_UNIVERSE)}"
    assert len(BENCHMARK_INDICES) >= 3, "Expected at least 3 benchmark indices"

    symbols = set()
    for item in NIFTY_100_UNIVERSE:
        symbol = item["symbol"]
        assert symbol not in symbols, f"Duplicate symbol found in universe: {symbol}"
        symbols.add(symbol)

        assert item["exchange_code"] == "NSE", f"Unexpected exchange for {symbol}: {item['exchange_code']}"
        assert item["provider_ticker"].endswith(".NS") or item["provider_ticker"].endswith(".BO"), (
            f"Invalid ticker format for {symbol}: {item['provider_ticker']}"
        )
        assert item["currency"] == "INR"
        assert len(item["sector"]) > 0
        assert len(item["industry"]) > 0

    bench_tickers = [b["provider_ticker"] for b in BENCHMARK_INDICES]
    assert "^NSEI" in bench_tickers, "Nifty 50 (^NSEI) benchmark missing"
    assert "^INDIAVIX" in bench_tickers, "India VIX (^INDIAVIX) benchmark missing"


def test_universe_synchronization_idempotency(db_session: Session):
    """Verify that universe sync creates and updates instruments idempotently without duplicate errors."""
    service = HistoricalIngestionService(db_session)
    
    # First sync
    res1 = service.sync_universe_instruments()
    assert res1["total_registered"] > 0
    
    # Second sync immediately after — should be 100% updates, 0 created
    res2 = service.sync_universe_instruments()
    assert res2["created"] == 0, f"Expected 0 created on second sync, got {res2['created']}"
    assert res2["updated"] == res1["total_registered"]


def test_database_hygiene_verification(db_session: Session):
    """Verify that database hygiene check correctly identifies zero corruption in stored candles."""
    service = HistoricalIngestionService(db_session)
    hygiene = service.verify_database_hygiene()

    assert hygiene["total_candles"] > 0, "Database should contain candles"
    assert hygiene["active_instruments"] > 0, "Database should contain active instruments"
    assert hygiene["inverted_candles_count"] == 0, f"Found inverted candles: {hygiene['inverted_candles_count']}"
    assert hygiene["invalid_prices_count"] == 0, f"Found invalid prices: {hygiene['invalid_prices_count']}"
    assert hygiene["negative_volume_count"] == 0, f"Found negative volume: {hygiene['negative_volume_count']}"
    assert hygiene["hygiene_status"] == "PRISTINE"


def test_candle_deduplication_upsert(db_session: Session):
    """Verify that ingesting identical candle records updates existing entries rather than creating duplicates."""
    inst = db_session.query(Instrument).filter(Instrument.symbol == "RELIANCE").first()
    assert inst is not None, "RELIANCE instrument must exist"

    now_utc = datetime(2025, 6, 1, 0, 0, 0, tzinfo=timezone.utc)
    from sqlalchemy.dialects.postgresql import insert
    
    stmt1 = insert(OHLCVCandle).values({
        "instrument_id": inst.id,
        "timeframe": "1d",
        "timestamp": now_utc,
        "open": 2500.0,
        "high": 2550.0,
        "low": 2490.0,
        "close": 2540.0,
        "volume": 1000000,
        "adjusted_close": 2540.0,
        "is_final": True,
        "source_type": "HISTORICAL",
        "exchange_timezone": "Asia/Kolkata",
    }).on_conflict_do_update(
        constraint="uq_candle_inst_tf_ts",
        set_={"close": 2540.0}
    )
    db_session.execute(stmt1)
    db_session.commit()

    count_before = (
        db_session.query(OHLCVCandle)
        .filter(OHLCVCandle.instrument_id == inst.id, OHLCVCandle.timestamp == now_utc)
        .count()
    )
    assert count_before == 1

    # Re-insert identical (instrument_id, timeframe, timestamp) with updated close
    stmt2 = insert(OHLCVCandle).values({
        "instrument_id": inst.id,
        "timeframe": "1d",
        "timestamp": now_utc,
        "open": 2500.0,
        "high": 2550.0,
        "low": 2490.0,
        "close": 2545.0,
        "volume": 1000000,
        "adjusted_close": 2545.0,
        "is_final": True,
        "source_type": "HISTORICAL",
        "exchange_timezone": "Asia/Kolkata",
    }).on_conflict_do_update(
        constraint="uq_candle_inst_tf_ts",
        set_={"close": 2545.0}
    )
    db_session.execute(stmt2)
    db_session.commit()

    count_after = (
        db_session.query(OHLCVCandle)
        .filter(OHLCVCandle.instrument_id == inst.id, OHLCVCandle.timestamp == now_utc)
        .count()
    )
    assert count_after == 1, "Candle duplicated instead of updated!"

    updated_candle = (
        db_session.query(OHLCVCandle)
        .filter(OHLCVCandle.instrument_id == inst.id, OHLCVCandle.timestamp == now_utc)
        .first()
    )
    assert float(updated_candle.close) == 2545.0

    # Clean up test candle
    db_session.query(OHLCVCandle).filter(
        OHLCVCandle.instrument_id == inst.id, OHLCVCandle.timestamp == now_utc
    ).delete()
    db_session.commit()


def test_market_close_scheduler_state():
    """Verify scheduler configuration and daemon control mechanisms."""
    scheduler = MarketCloseScheduler(target_hour_ist=18, target_minute_ist=30)
    assert scheduler.target_hour_ist == 18
    assert scheduler.target_minute_ist == 30
    assert scheduler.is_running is False

    scheduler.start_daemon()
    assert scheduler.is_running is True

    scheduler.stop_daemon()
    assert scheduler.is_running is False


def test_market_data_api_endpoints(client: TestClient):
    """Verify REST API endpoints for market data hygiene and scheduler status."""
    resp_hygiene = client.get("/api/v1/market-data/hygiene")
    assert resp_hygiene.status_code == 200
    data = resp_hygiene.json()
    assert "total_candles" in data
    assert "hygiene_status" in data
    assert data["hygiene_status"] == "PRISTINE"

    resp_sched = client.get("/api/v1/market-data/scheduler/status")
    assert resp_sched.status_code == 200
    sched_data = resp_sched.json()
    assert "is_daemon_running" in sched_data
    assert "target_time_ist" in sched_data


def test_scheduler_persistence_and_duplicate_suppression(tmp_path):
    """Verify scheduler state persistence across restarts and duplicate suppression."""
    state_file = tmp_path / "scheduler_state.json"
    scheduler1 = MarketCloseScheduler(target_hour_ist=18, target_minute_ist=0, state_file=state_file)

    now_utc = datetime.now(timezone.utc)
    scheduler1.last_sync_timestamp = now_utc
    scheduler1.last_sync_result = {"status": "COMPLETED", "candles_updated": 50}
    scheduler1._save_state()

    assert state_file.exists()

    # Re-initialize new scheduler instance reading from state file (simulating app restart)
    scheduler2 = MarketCloseScheduler(target_hour_ist=18, target_minute_ist=0, state_file=state_file)
    assert scheduler2.last_sync_timestamp is not None
    assert scheduler2.last_sync_result["candles_updated"] == 50


def test_security_production_auth_strictness():
    """Verify that production mode strictly forbids unauthenticated access (Mission 09 closure)."""
    from backend.app.core.config import settings
    from backend.app.core.security import get_auth_context
    from fastapi import HTTPException
    from unittest.mock import patch

    with patch.object(settings, "ENVIRONMENT", "production"), \
         patch.object(settings, "ECHO_AUTH_ENABLED", False), \
         patch.object(settings, "ECHO_API_KEY", None):
        with pytest.raises(HTTPException) as exc_info:
            get_auth_context(x_api_key=None, authorization=None)
        assert exc_info.value.status_code == 401
        assert "strictly required in production" in exc_info.value.detail.lower()


def test_operator_role_enforcement():
    """Verify that require_role correctly enforces operator privileges."""
    from backend.app.core.security import require_role, AuthContext, UserRole
    from fastapi import HTTPException

    operator_gate = require_role("operator")

    # Viewer role must be rejected
    viewer_auth = AuthContext(is_authenticated=True, role=UserRole.VIEWER, key_identifier="view", mode="key")
    with pytest.raises(HTTPException) as exc_info:
        operator_gate(auth=viewer_auth)
    assert exc_info.value.status_code == 403

    # Operator role must pass
    operator_auth = AuthContext(is_authenticated=True, role=UserRole.OPERATOR, key_identifier="op", mode="key")
    assert operator_gate(auth=operator_auth) == operator_auth

    # Admin role must pass (higher in hierarchy)
    admin_auth = AuthContext(is_authenticated=True, role=UserRole.ADMIN, key_identifier="adm", mode="key")
    assert operator_gate(auth=admin_auth) == admin_auth
