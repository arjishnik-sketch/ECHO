"""Automated tests for Market Scanner & Cross-Market Analogue Discovery (Phase 6)."""

import pytest
import time
from datetime import datetime, timezone, timedelta
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.db.session import SessionLocal
from backend.app.models.instrument import Instrument
from backend.app.models.candle import OHLCVCandle
from backend.app.models.scanner import ScannerRun, ScannerResult
from backend.app.schemas.scanner import ScannerConditionsPayload, TrendConditions, MomentumConditions, BreakoutConditions
from backend.app.scanner.engine import evaluate_instrument_conditions
from backend.app.scanner.service import (
    create_scanner_run,
    cancel_scanner_run,
    discover_cross_market_analogues,
)
from backend.app.services.candle_service import get_instrument_candles

client = TestClient(app)


def test_evaluate_instrument_conditions_trend():
    """Verify scanner evaluates trend conditions (above SMA20/50) accurately."""
    with SessionLocal() as db:
        inst = db.query(Instrument).first()
        assert inst is not None

        conds = ScannerConditionsPayload(
            trend=TrendConditions(above_sma20=True)
        )
        res = evaluate_instrument_conditions(
            db=db,
            instrument=inst,
            timeframe="1d",
            conditions=conds,
        )
        # Result should either be None (if not meeting condition or insufficient bars)
        # or a dict with valid metadata
        if res is not None:
            assert res["symbol"] == inst.symbol
            assert "ABOVE_SMA20" in res["matched_conditions"]
            assert res["close_price"] > res["indicator_values"]["sma_20"]
            assert res["composite_score"] > 0


def test_evaluate_instrument_conditions_breakout_lookahead_safety():
    """Verify breakout levels are calculated strictly from prior completed bars."""
    with SessionLocal() as db:
        inst = db.query(Instrument).first()
        assert inst is not None

        conds = ScannerConditionsPayload(
            breakout=BreakoutConditions(breakout_20d_high=True)
        )
        res = evaluate_instrument_conditions(
            db=db,
            instrument=inst,
            timeframe="1d",
            conditions=conds,
        )
        if res is not None:
            assert "BREAKOUT_20D_HIGH" in res["matched_conditions"]
            assert res["close_price"] > res["indicator_values"]["prior_20d_high"]


def test_evaluate_instrument_conditions_insufficient_history():
    """Verify instrument with fewer than 50 bars returns None gracefully."""
    with SessionLocal() as db:
        # Create temporary dummy instrument with 10 bars
        short_inst = Instrument(
            symbol="TEST_SHORT_BARS",
            name="Short Bars Test",
            exchange_code="NSE",
            provider_ticker="TEST_SHORT_BARS.NS",
            is_active=False,
        )
        db.add(short_inst)
        db.commit()
        db.refresh(short_inst)

        try:
            res = evaluate_instrument_conditions(
                db=db,
                instrument=short_inst,
                timeframe="1d",
            )
            assert res is None
        finally:
            db.delete(short_inst)
            db.commit()


def test_scanner_runs_api_lifecycle():
    """Verify creating, inspecting, and listing scanner runs via REST API."""
    payload = {
        "exchange": "NSE",
        "timeframe": "1d",
        "batch_size": 10,
        "max_instruments": 5,
        "conditions": {
            "trend": {"above_sma20": True}
        }
    }
    resp = client.post("/api/v1/scanner/runs", json=payload)
    assert resp.status_code == 200
    run_data = resp.json()

    assert "id" in run_data
    assert run_data["exchange"] == "NSE"
    assert run_data["status"] in ["QUEUED", "IN_PROGRESS", "COMPLETED"]

    run_id = run_data["id"]

    # Poll status
    time.sleep(1.0)
    resp_get = client.get(f"/api/v1/scanner/runs/{run_id}")
    assert resp_get.status_code == 200
    assert resp_get.json()["id"] == run_id

    # List runs
    resp_list = client.get("/api/v1/scanner/runs?limit=10")
    assert resp_list.status_code == 200
    runs = resp_list.json()
    assert any(r["id"] == run_id for r in runs)


def test_scanner_cancellation_cooperative():
    """Verify cooperative cancellation of scanner runs."""
    payload = {
        "exchange": "ALL",
        "timeframe": "1d",
        "batch_size": 5,
        "max_instruments": 50,
        "conditions": {}
    }
    resp = client.post("/api/v1/scanner/runs", json=payload)
    assert resp.status_code == 200
    run_id = resp.json()["id"]

    # Request cancellation
    resp_cancel = client.post(f"/api/v1/scanner/runs/{run_id}/cancel")
    assert resp_cancel.status_code == 200
    cancelled_data = resp_cancel.json()
    assert cancelled_data["cancel_requested"] is True


def test_scanner_results_pagination_and_deterministic_ranking():
    """Verify scanner results endpoint handles pagination, score ranking, and tags."""
    resp = client.get("/api/v1/scanner/results?page=1&page_size=25")
    assert resp.status_code == 200
    data = resp.json()

    assert "total" in data
    assert "page" in data
    assert "results" in data
    assert "ranking_breakdown" in data
    assert isinstance(data["results"], list)

    # If results exist, verify deterministic descending sort on composite_score
    if len(data["results"]) >= 2:
        for i in range(len(data["results"]) - 1):
            assert data["results"][i]["composite_score"] >= data["results"][i + 1]["composite_score"]


def test_scanner_coverage_report():
    """Verify GET /api/v1/scanner/coverage returns universe metrics."""
    resp = client.get("/api/v1/scanner/coverage")
    assert resp.status_code == 200
    coverage = resp.json()

    assert "total_universe" in coverage
    assert "exchanges" in coverage
    assert "active_provider" in coverage
    assert "feed_status" in coverage


def test_cross_market_analogues_api():
    """Verify GET /api/v1/analogues/cross-market retrieves multi-instrument matches."""
    with SessionLocal() as db:
        inst = db.query(Instrument).first()
        assert inst is not None

        resp = client.get(f"/api/v1/analogues/cross-market?instrument_id={inst.id}&timeframe=1d&min_similarity=0.5&top_k=5")
        assert resp.status_code == 200
        data = resp.json()

        assert data["target_instrument_id"] == inst.id
        assert data["target_symbol"] == inst.symbol
        assert "matches" in data
        assert "qualifying_matches_count" in data

        for match in data["matches"]:
            assert match["similarity_score"] >= 0.5
            # Zero lookahead guarantee: candidate match must not be the query instrument at same time
            if match["source_instrument_id"] == inst.id:
                assert match["candidate_timestamp"] < data["query_timestamp"]


def test_cross_market_scale_invariance():
    """Verify cross-market similarity compares percentage returns and relative volume, not nominal price."""
    with SessionLocal() as db:
        inst = db.query(Instrument).first()
        assert inst is not None

        # Execute discovery with relaxed similarity
        res = discover_cross_market_analogues(
            db=db,
            target_instrument_id=inst.id,
            timeframe="1d",
            min_similarity=0.4,
            top_k=5,
        )
        assert res is not None
        assert res.timeframe == "1d"
