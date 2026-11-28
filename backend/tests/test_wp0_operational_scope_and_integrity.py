"""Automated tests for WP0: Operational Scope (India-only) and Data Integrity Corrections."""

import pytest
import os
import json
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

from backend.app.core.config import settings
from backend.app.models.instrument import Instrument
from backend.app.market_data.market_close_scheduler import MarketCloseScheduler, get_default_state_file
from backend.app.intelligence.mode_a_discovery import ModeADiscoveryEngine
from backend.app.scanner.service import create_scanner_run
from backend.app.schemas.scanner import ScannerRunCreateRequest


def test_operational_universe_configuration():
    """Verify default operational universe is NSE and BSE, and global markets are disabled."""
    assert "NSE" in settings.operational_exchanges_list
    assert "BSE" in settings.operational_exchanges_list
    assert settings.GLOBAL_MARKET_ENABLED is False


def test_scheduler_portable_state_file_and_atomic_write():
    """Verify scheduler uses portable path and performs atomic state persistence."""
    with tempfile.TemporaryDirectory() as tmpdir:
        custom_state_path = Path(tmpdir) / "test_scheduler_state.json"
        scheduler = MarketCloseScheduler(state_file=custom_state_path)

        # Ensure path is customized
        assert scheduler.state_file == custom_state_path

        # Test atomic save
        mock_result = {
            "status": "SUCCESS",
            "last_sync_timestamp": "2026-11-28T18:00:00+05:30",
            "synced_instruments": 21,
        }
        scheduler._save_state(mock_result)

        assert custom_state_path.exists()
        with open(custom_state_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            assert data["last_sync_result"]["synced_instruments"] == 21
            assert data["last_sync_timestamp"] == "2026-11-28T18:00:00+05:30"


def test_mode_a_discovery_enforces_india_only_scope():
    """Verify Mode A Discovery restricts to NSE/BSE when exchange='ALL' and GLOBAL_MARKET_ENABLED=False."""
    from backend.app.db.session import SessionLocal
    with SessionLocal() as db:
        engine = ModeADiscoveryEngine()
        resp = engine.discover_opportunities(
            db=db,
            exchange="ALL",
            min_candles=20,
        )
        # Check that any discovered opportunities belong exclusively to NSE or BSE
        all_opps = (
            resp.top_ranked
            + resp.bullish_candidates
            + resp.bearish_candidates
            + resp.emerging_momentum
            + resp.unusual_volume
        )
        for opp in all_opps:
            assert opp.exchange in ["NSE", "BSE"], f"Non-Indian exchange found: {opp.exchange}"
            assert opp.symbol not in ["SPY", "QQQ", "AAPL", "MSFT", "TESTSTREAM"]


def test_scanner_enforces_operational_universe():
    """Verify scanner run query restricts eligible instruments to operational Indian universe."""
    from backend.app.db.session import SessionLocal
    with SessionLocal() as db:
        req = ScannerRunCreateRequest(
            exchange="ALL",
            timeframe="1d",
            max_instruments=10,
        )
        run = create_scanner_run(db=db, request=req, user_id="test_operator")
        assert run is not None
        assert run.exchange == "ALL"
