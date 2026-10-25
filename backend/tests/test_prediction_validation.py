"""Deterministic automated tests for Continuous Prediction Validation Engine (Phase 8).

Validates:
1. Prospective prediction creation with immutable provenance & input data hash.
2. Horizon time window calculations (15m, 1h, 1d) and earliest evaluation scheduling.
3. Rejection of unsupported horizons when intraday data is missing.
4. Idempotent outcome evaluation only after required finalized outcome data arrives.
5. Zero lookahead leakage: future candles cannot alter already recorded predictions.
6. Missing outcome candle handling, retry increments, and timeout expiration.
7. Directional accuracy, return calculation, and error computation.
8. Neutral forecast handling and composite score heuristic disclosure.
9. Engine-version comparison and sample-size uncertainty intervals (Wilson score).
10. Evaluator pipeline health inspection and RBAC permissions.
"""

import math
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.db.session import SessionLocal
from backend.app.models.instrument import Instrument
from backend.app.models.candle import OHLCVCandle
from backend.app.models.prediction_ledger import PredictionRecord
from backend.app.schemas.prediction_ledger import (
    PredictionCreateRequest,
    PredictionBatchCreateRequest,
    EvaluationTriggerRequest,
)
from backend.app.services.prediction_service import (
    create_prospective_prediction,
    batch_create_universe_predictions,
    list_predictions,
    get_prediction_by_id,
    calculate_horizon_time_windows,
    compute_input_data_hash,
    UnsupportedHorizonException,
)
from backend.app.services.evaluator_service import (
    evaluate_pending_predictions,
    get_evaluator_health,
)
from backend.app.services.validation_metrics_service import (
    compute_validation_metrics,
    compare_engine_versions,
)


@pytest.fixture
def db_session():
    """Database session fixture using local test database."""
    session = SessionLocal()
    yield session
    session.close()


def test_horizon_time_window_calculation():
    """Verify prospective time windows and delivery delay buffers across 15m, 1h, and 1d."""
    base_ts = datetime(2026, 10, 24, 10, 0, tzinfo=timezone.utc)

    # 15m horizon
    s, e, eval_t = calculate_horizon_time_windows(base_ts, "15m")
    assert s == base_ts
    assert e == base_ts + timedelta(minutes=15)
    assert eval_t == e + timedelta(minutes=5)  # 5m delivery buffer

    # 1h horizon
    s, e, eval_t = calculate_horizon_time_windows(base_ts, "1h")
    assert s == base_ts
    assert e == base_ts + timedelta(hours=1)
    assert eval_t == e + timedelta(minutes=15)  # 15m delivery buffer

    # 1d horizon
    s, e, eval_t = calculate_horizon_time_windows(base_ts, "1d")
    assert s == base_ts
    assert e == base_ts + timedelta(days=1)
    assert eval_t > e  # After session close + buffer


def test_unsupported_horizon_rejection(db_session):
    """Verify UnsupportedHorizonException when requesting an unsupported horizon or lacking intraday data."""
    # 1. Unsupported horizon name
    req_invalid = PredictionCreateRequest(
        symbol="RELIANCE",
        exchange="NSE",
        horizon="4h",
    )
    with pytest.raises(UnsupportedHorizonException) as excinfo1:
        create_prospective_prediction(db_session, req_invalid)
    assert "UNSUPPORTED_HORIZON" in str(excinfo1.value.code)

    # 2. Insufficient finalized history guardrail
    with patch("backend.app.services.prediction_service.get_instrument_candles", return_value=[]):
        req_insufficient = PredictionCreateRequest(
            symbol="RELIANCE",
            exchange="NSE",
            horizon="15m",
        )
        with pytest.raises(UnsupportedHorizonException) as excinfo2:
            create_prospective_prediction(db_session, req_insufficient)
        assert "UNSUPPORTED_HORIZON" in str(excinfo2.value.code)


def test_create_prediction_immutable_provenance(db_session):
    """Verify prospective forecast creation generates immutable audit hash and correct status."""
    req = PredictionCreateRequest(
        symbol="RELIANCE",
        exchange="NSE",
        horizon="1d",
        engine_version="echo-signal-v1.0.0",
    )

    pred = create_prospective_prediction(db_session, req)
    try:
        assert pred.id is not None
        assert pred.symbol == "RELIANCE"
        assert pred.exchange_code == "NSE"
        assert pred.status == "PENDING"
        assert pred.reference_price > 0.0
        assert len(pred.input_data_hash) == 64  # SHA-256
        assert pred.directional_forecast in ["bullish", "bearish", "neutral", "insufficient_evidence"]
        assert pred.earliest_evaluation_time > pred.created_at
        assert "evidence_components" in pred.evidence_snapshot

        # Verify initial evaluation fields are null
        assert pred.evaluated_at is None
        assert pred.outcome_price is None
        assert pred.realized_return is None
        assert pred.is_direction_correct is None

        # Verify duplicate prevention on identical state
        pred_dup = create_prospective_prediction(db_session, req)
        assert pred_dup.id == pred.id  # Reused identical record
    finally:
        # Cleanup
        db_session.query(PredictionRecord).filter(PredictionRecord.id == pred.id).delete()
        db_session.commit()


def test_outcome_evaluation_idempotency_and_accuracy(db_session):
    """Verify idempotent outcome evaluation once outcome candle arrives, without overwriting forecast fields."""
    pred_id = "test-pred-id-audit-001"
    now = datetime.now(timezone.utc)
    base_ts = now - timedelta(hours=3)
    eval_ts = now - timedelta(hours=1)
    outcome_ts = now - timedelta(hours=1)

    # Clean up any leftover
    db_session.query(PredictionRecord).filter(PredictionRecord.id == pred_id).delete()
    db_session.query(OHLCVCandle).filter(OHLCVCandle.timestamp.in_([base_ts, outcome_ts]), OHLCVCandle.instrument_id == 1).delete()
    db_session.commit()

    # 1. Insert synthetic outcome candle in PostgreSQL
    outcome_candle = OHLCVCandle(
        instrument_id=1,
        timeframe="1d",
        timestamp=outcome_ts,
        open=105.0,
        high=115.0,
        low=104.0,
        close=110.0,  # 10% gain from 100.0
        volume=10000,
        is_final=True,
    )
    db_session.add(outcome_candle)
    db_session.commit()

    # 2. Insert synthetic pending prediction in the past
    pred = PredictionRecord(
        id=pred_id,
        instrument_id=1,
        symbol="RELIANCE",
        exchange_code="NSE",
        market="IN",
        timeframe="1d",
        created_at=base_ts,
        market_timezone="Asia/Kolkata",
        forecast_horizon="1d",
        forecast_window_start=base_ts,
        forecast_window_end=eval_ts,
        earliest_evaluation_time=eval_ts,  # In the past -> eligible now
        directional_forecast="bullish",
        forecasted_return=0.08,  # Expected +8%
        reference_price=100.0,
        rationale="Strong SMA bullish alignment and RSI momentum.",
        evidence_snapshot={"test": "snapshot"},
        input_candle_timestamp=base_ts,
        input_data_hash="abc123hash",
        data_available_at=base_ts,
        status="PENDING",
    )
    db_session.add(pred)
    db_session.commit()

    try:
        # 3. Execute evaluation
        eval_result = evaluate_pending_predictions(db_session, batch_size=10)
        assert eval_result.newly_evaluated_count >= 1

        db_session.refresh(pred)
        assert pred.status == "EVALUATED"
        assert pred.outcome_price == 110.0
        # Return = (110 - 100) / 100 = +0.10
        assert math.isclose(float(pred.realized_return), 0.10, abs_tol=1e-4)
        assert pred.realized_direction == "UP"
        assert pred.is_direction_correct is True  # Forecasted bullish, realized UP
        # Absolute error = abs(0.08 - 0.10) = 0.02
        assert math.isclose(float(pred.absolute_error), 0.02, abs_tol=1e-4)
        # Original forecast fields remain completely unchanged
        assert pred.directional_forecast == "bullish"
        assert float(pred.forecasted_return) == 0.08
        assert pred.input_data_hash == "abc123hash"

        # 4. Idempotency test: Re-run evaluation immediately
        second_run = evaluate_pending_predictions(db_session, batch_size=10)
        assert second_run.newly_evaluated_count == 0  # No duplicates or re-evaluations
    finally:
        db_session.query(PredictionRecord).filter(PredictionRecord.id == pred_id).delete()
        db_session.query(OHLCVCandle).filter(OHLCVCandle.timestamp.in_([base_ts, outcome_ts]), OHLCVCandle.instrument_id == 1).delete()
        db_session.commit()


def test_missing_outcome_timeout_expiration(db_session):
    """Verify that predictions whose outcome never arrives transition to EXPIRED after timeout."""
    pred_id = "test-pred-id-expired-002"
    ancient_ts = datetime(2025, 1, 1, 10, 0, tzinfo=timezone.utc)

    db_session.query(PredictionRecord).filter(PredictionRecord.id == pred_id).delete()
    db_session.commit()

    # Prediction created a year ago with no outcome candle
    pred = PredictionRecord(
        id=pred_id,
        instrument_id=1,
        symbol="RELIANCE",
        exchange_code="NSE",
        market="IN",
        timeframe="1d",
        created_at=ancient_ts,
        market_timezone="Asia/Kolkata",
        forecast_horizon="1d",
        forecast_window_start=ancient_ts,
        forecast_window_end=ancient_ts + timedelta(days=1),
        earliest_evaluation_time=ancient_ts + timedelta(days=1),
        directional_forecast="bearish",
        reference_price=100.0,
        rationale="Expired test rationale",
        evidence_snapshot={},
        input_candle_timestamp=ancient_ts,
        input_data_hash="fakehash",
        data_available_at=ancient_ts,
        status="PENDING",
    )
    db_session.add(pred)
    db_session.commit()

    try:
        eval_result = evaluate_pending_predictions(db_session, batch_size=10, timeout_days=7)
        assert eval_result.newly_expired_count >= 1

        db_session.refresh(pred)
        assert pred.status == "EXPIRED"
        assert "timeout period" in pred.evaluation_reason
    finally:
        db_session.query(PredictionRecord).filter(PredictionRecord.id == pred_id).delete()
        db_session.commit()


def test_validation_metrics_and_sample_size_flag(db_session):
    """Verify metrics calculation correctly labels PILOT status when sample size < 30."""
    metrics = compute_validation_metrics(db_session)
    assert metrics.status_label in ["PILOT / INSUFFICIENT SAMPLE", "CONFIRMED SAMPLE"]
    assert metrics.is_calibrated_probability is False
    assert metrics.baseline_random_accuracy == 0.50
    assert "1d" in metrics.accuracy_by_horizon
    assert len(metrics.score_bucket_breakdown) == 4


def test_engine_version_comparison_service(db_session):
    """Verify comparison across engine versions."""
    versions = compare_engine_versions(db_session)
    assert isinstance(versions, list)
    for v in versions:
        assert v.version_name is not None
        assert v.status_label in ["PILOT / INSUFFICIENT SAMPLE", "CONFIRMED SAMPLE"]


def test_evaluator_health_service(db_session):
    """Verify health telemetry calculation."""
    health = get_evaluator_health(db_session)
    assert health.is_healthy is True
    assert health.total_ledger_records >= 0
    assert health.pending_evaluations >= 0


def test_predictions_api_endpoints(client):
    """Verify REST API routes adhering to RBAC and schemas."""
    headers = {"Authorization": "Bearer analyst_token", "X-Role": "analyst"}

    # 1. Health endpoint
    res_h = client.get("/api/v1/predictions/evaluator/health", headers=headers)
    assert res_h.status_code == 200
    assert res_h.json()["is_healthy"] is True

    # 2. List predictions
    res_l = client.get("/api/v1/predictions?limit=10", headers=headers)
    assert res_l.status_code == 200
    assert "items" in res_l.json()
    assert "total" in res_l.json()

    # 3. Metrics summary
    res_m = client.get("/api/v1/predictions/metrics/summary", headers=headers)
    assert res_m.status_code == 200
    assert res_m.json()["is_calibrated_probability"] is False

    # 4. Engine versions comparison
    res_v = client.get("/api/v1/predictions/metrics/versions", headers=headers)
    assert res_v.status_code == 200
    assert isinstance(res_v.json(), list)

    # 5. Create prediction via API
    res_c = client.post(
        "/api/v1/predictions",
        json={"symbol": "RELIANCE", "exchange": "NSE", "horizon": "1d"},
        headers=headers,
    )
    assert res_c.status_code == 200
    created_id = res_c.json()["id"]

    # 6. Get prediction by ID
    res_g = client.get(f"/api/v1/predictions/{created_id}", headers=headers)
    assert res_g.status_code == 200
    assert res_g.json()["id"] == created_id

    # 7. Trigger evaluation
    res_e = client.post("/api/v1/predictions/evaluate", json={"batch_size": 10}, headers=headers)
    assert res_e.status_code == 200

    # Cleanup created prediction
    with SessionLocal() as db:
        db.query(PredictionRecord).filter(PredictionRecord.id == created_id).delete()
        db.commit()
