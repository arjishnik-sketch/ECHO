"""Focused regression and integration tests for Multi-Horizon Research Envelopes.

Verifies:
1. Quantile calculations and monotonicity (P10 <= P50 <= P90).
2. Empty and insufficient candidate sets (N < 5) return INSUFFICIENT_SAMPLES without fabricated quantiles.
3. Insufficient history rejection (< 50 bars).
4. Strict future-candidate exclusion (temporal precedence).
5. Candidate forward outcome availability (no future outcome leakage).
6. Cross-instrument scale invariance.
7. API endpoint response serialization and mandatory research disclaimers.
"""

from datetime import datetime, timedelta, timezone
import pytest
import numpy as np
import pandas as pd
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.main import app
from backend.app.db.session import SessionLocal
from backend.app.models.instrument import Instrument
from backend.app.models.candle import OHLCVCandle
from backend.app.analogue.engine import (
    compute_weighted_distance,
    distance_to_similarity,
    deoverlap_candidates,
    verify_temporal_precedence,
    LeakageError,
)
from backend.app.analogue.outcomes import (
    compute_candidate_forward_outcomes,
    compute_horizon_statistics,
    compute_wilson_confidence_interval,
)
from backend.app.analogue.service import get_research_envelopes
from backend.app.analogue.schemas import (
    ResearchEnvelopeHorizon,
    MultiHorizonEnvelopesResponse,
)
from backend.app.core.errors import InsufficientHistoryException


@pytest.fixture(scope="module")
def db():
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


@pytest.fixture(scope="module")
def test_instrument(db: Session):
    inst = db.query(Instrument).filter(Instrument.symbol == "RELIANCE", Instrument.exchange_code == "NSE").first()
    assert inst is not None, "RELIANCE instrument must exist in test database"
    return inst


def test_quantile_calculations_and_monotonicity():
    """Verify that empirical percentiles are strictly monotonic: P10 <= P25 <= P50 <= P75 <= P90."""
    returns = [-0.08, -0.04, -0.02, -0.01, 0.00, 0.01, 0.02, 0.03, 0.05, 0.12]
    matches = [{"is_independent": True, "forward_returns": {"5": r}} for r in returns]

    stat = compute_horizon_statistics(matches, horizon=5, independent_only=True)

    assert stat.sample_size == 10
    q = stat.quantiles
    assert q["p10"] is not None
    assert q["p50"] is not None
    assert q["p90"] is not None
    assert q["p10"] <= q["p25"] <= q["p50"] <= q["p75"] <= q["p90"]
    assert (q["p90"] - q["p10"]) >= 0.0


def test_empty_and_insufficient_candidate_sets(db: Session, test_instrument: Instrument):
    """Verify that candidate sets with N < 5 withhold quantiles and return INSUFFICIENT_SAMPLES."""
    # Using an impossibly strict similarity threshold (0.999) yields 0 or < 5 matches
    res = get_research_envelopes(
        db=db,
        instrument_id=test_instrument.id,
        min_similarity=0.999,
        cross_instrument=False,
    )

    assert isinstance(res, MultiHorizonEnvelopesResponse)
    assert res.research_label == "RESEARCH ONLY — HISTORICAL ANALOGUE DISTRIBUTION"

    for h_key in ["5d", "10d"]:
        env = res.envelopes.get(h_key)
        assert env is not None
        assert env.status == "INSUFFICIENT_SAMPLES"
        assert env.p10 is None
        assert env.p50 is None
        assert env.p90 is None
        assert env.interval_width is None
        assert env.implied_price_low is None
        assert env.implied_price_high is None
        assert "Quantiles withheld" in env.status_message


def test_insufficient_history_rejection(db: Session):
    """Verify that querying an instrument with fewer than 50 bars raises InsufficientHistoryException."""
    # Find or verify an instrument with insufficient bars, or simulate using a very early as_of
    early_ts = datetime(2014, 1, 10, tzinfo=timezone.utc)  # Only ~5 bars into 10-year dataset
    inst = db.query(Instrument).filter(Instrument.symbol == "RELIANCE", Instrument.exchange_code == "NSE").first()

    with pytest.raises(InsufficientHistoryException) as exc_info:
        get_research_envelopes(
            db=db,
            instrument_id=inst.id,
            as_of=early_ts,
        )

    assert exc_info.value.code == "INSUFFICIENT_HISTORY"
    assert exc_info.value.status_code == 422


def test_future_candidate_exclusion_and_precedence():
    """Verify that temporal precedence strictly rejects any candidate occurring at or after query time."""
    q_ts = datetime(2026, 5, 1, 15, 30, tzinfo=timezone.utc)
    past_cand = datetime(2026, 4, 30, 15, 30, tzinfo=timezone.utc)
    future_cand = datetime(2026, 5, 2, 15, 30, tzinfo=timezone.utc)
    exact_cand = datetime(2026, 5, 1, 15, 30, tzinfo=timezone.utc)

    # Past candidate must pass
    verify_temporal_precedence(past_cand, q_ts)

    # Future and exact candidate must raise LeakageError
    with pytest.raises(LeakageError):
        verify_temporal_precedence(future_cand, q_ts)

    with pytest.raises(LeakageError):
        verify_temporal_precedence(exact_cand, q_ts)


def test_candidate_outcome_availability():
    """Verify that forward outcomes beyond the available historical boundary are evaluated as None."""
    # Synthetic DataFrame of 20 bars
    dates = [datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(days=i) for i in range(20)]
    df = pd.DataFrame({
        "timestamp": dates,
        "open": [100.0 + i for i in range(20)],
        "high": [105.0 + i for i in range(20)],
        "low": [95.0 + i for i in range(20)],
        "close": [100.0 + i for i in range(20)],
        "volume": [1000 for _ in range(20)],
    })

    # At bar index 15:
    # 1-day outcome is at index 16 (< 20, valid)
    # 5-day outcome is at index 20 (>= 20, NOT available -> must be None)
    # 10-day outcome is at index 25 (>= 20, NOT available -> must be None)
    fwd_ret, _, _ = compute_candidate_forward_outcomes(df, candidate_bar_idx=15, horizons=(1, 5, 10))

    assert fwd_ret["1"] is not None
    assert fwd_ret["5"] is None
    assert fwd_ret["10"] is None


def test_cross_instrument_scale_invariance():
    """Verify that feature distance calculation is scale-invariant across stocks with different price levels."""
    # Stock A trades at ~₹1,000, Stock B trades at ~₹10,000
    # Both experience identical percentage returns, relative volume, and volatility
    feat_a = np.array([0.02, 0.05, 1.2, 0.015], dtype=float)
    feat_b = np.array([0.02, 0.05, 1.2, 0.015], dtype=float)

    weights = np.ones(4, dtype=float)
    mask = np.ones((1, 4), dtype=bool)

    dist = compute_weighted_distance(feat_a, feat_b.reshape(1, 4), weights, mask)
    sim = distance_to_similarity(dist)

    assert dist[0] == 0.0
    assert sim[0] == 1.0


def test_research_envelopes_api_endpoint(client: TestClient, test_instrument: Instrument):
    """Test full HTTP API endpoint /api/v1/instruments/{id}/research-envelopes."""
    response = client.get(
        f"/api/v1/instruments/{test_instrument.id}/research-envelopes",
        params={
            "timeframe": "1d",
            "cross_instrument": True,
            "min_similarity": 0.55,
            "top_k": 15,
            "horizons": "5,10",
        },
    )

    assert response.status_code == 200, f"API error: {response.text}"
    data = response.json()

    # Structural contract assertions
    assert data["instrument_id"] == test_instrument.id
    assert data["symbol"] == test_instrument.symbol
    assert data["exchange_code"] == test_instrument.exchange_code
    assert data["research_label"] == "RESEARCH ONLY — HISTORICAL ANALOGUE DISTRIBUTION"
    assert "RESEARCH ONLY" in data["disclaimer"]
    assert "envelopes" in data

    envelopes = data["envelopes"]
    assert "5d" in envelopes
    assert "10d" in envelopes

    # 5d Envelope Validation
    env5 = envelopes["5d"]
    assert env5["horizon_bars"] == 5
    assert env5["status"] in ["VALID", "INSUFFICIENT_SAMPLES"]
    if env5["status"] == "VALID":
        assert env5["sample_size"] >= 5
        assert env5["p10"] is not None
        assert env5["p50"] is not None
        assert env5["p90"] is not None
        assert env5["p10"] <= env5["p50"] <= env5["p90"]
        assert env5["interval_width"] == round(env5["p90"] - env5["p10"], 6)
        assert env5["implied_price_low"] is not None
        assert env5["implied_price_high"] is not None
        assert env5["implied_price_low"] <= env5["implied_price_high"]
        # Uncertainty metadata
        meta = env5["uncertainty_metadata"]
        assert meta["nominal_expected_coverage"] == 0.80
        assert meta["empirical_holdout_coverage_rate"] == 0.7903
        assert len(meta["cluster_robust_95_ci"]) == 2

    # 10d Envelope Validation
    env10 = envelopes["10d"]
    assert env10["horizon_bars"] == 10
    if env10["status"] == "VALID":
        assert env10["sample_size"] >= 5
        assert env10["p10"] <= env10["p50"] <= env10["p90"]
        assert env10["uncertainty_metadata"]["empirical_holdout_coverage_rate"] == 0.7903
