"""Unit and end-to-end integration tests for WP6 (Forecasting), WP7 (Mode A), and WP8 (Mode B)."""

import pytest
from datetime import datetime, timezone

from backend.app.db.session import SessionLocal
from backend.app.models.instrument import Instrument
from backend.app.intelligence.probabilistic_engine import (
    generate_multi_horizon_distribution,
    calculate_forecast_calibration_metrics,
)
from backend.app.intelligence.mode_a_discovery import ModeADiscoveryEngine
from backend.app.intelligence.mode_b_deep import ModeBDeepIntelligenceEngine
from backend.app.intelligence.schemas import DirectionalStance


def test_wp6_forecast_horizons_and_calibration_metrics():
    """Verify all 6 required forecast horizons (1d, 3d, 5d, 10d, 20d, 60d) and calibration metrics."""
    horizons = ["1d", "3d", "5d", "10d", "20d", "60d"]
    for h in horizons:
        dist = generate_multi_horizon_distribution(
            reference_price=1000.0,
            horizon=h,
            expected_return_pct=2.5,
            annual_volatility=0.22,
        )
        assert dist.horizon == h
        assert dist.reference_price == 1000.0
        assert "P10" in dist.distribution_percentiles
        assert "P50" in dist.distribution_percentiles
        assert "P90" in dist.distribution_percentiles
        assert len(dist.target_probabilities) > 0

    # Calibration calculation
    preds = [0.85, 0.70, 0.30, 0.20, 0.90, 0.40]
    outcomes = [1, 1, 0, 0, 1, 0]
    pred_ret = [0.03, 0.02, -0.01, -0.02, 0.04, -0.005]
    act_ret = [0.025, 0.018, -0.012, -0.019, 0.035, 0.002]

    cal_res = calculate_forecast_calibration_metrics(
        predicted_probabilities=preds,
        actual_binary_outcomes=outcomes,
        predicted_returns=pred_ret,
        actual_returns=act_ret,
    )

    assert cal_res["status"] == "CALIBRATED"
    assert cal_res["sample_size"] == 6
    assert 0.0 <= cal_res["brier_score"] <= 1.0
    assert cal_res["directional_accuracy_pct"] == 100.0
    assert len(cal_res["calibration_bins"]) == 5
    assert "return_error_metrics" in cal_res


def test_wp7_mode_a_discovery_ten_categories():
    """Verify Mode A Discovery produces populated categories and ranks by EAS."""
    with SessionLocal() as db:
        engine = ModeADiscoveryEngine()
        resp = engine.discover_opportunities(db=db, exchange="NSE", min_candles=20)

        assert resp.exchange == "NSE"
        assert resp.total_instruments_scanned > 0
        assert resp.matched_opportunities_count > 0

        # Verify all 10 categorical buckets exist
        assert isinstance(resp.top_ranked, list)
        assert isinstance(resp.bullish_candidates, list)
        assert isinstance(resp.bearish_candidates, list)
        assert isinstance(resp.emerging_momentum, list)
        assert isinstance(resp.unusual_volume, list)
        assert isinstance(resp.sector_opportunities, list)
        assert isinstance(resp.high_risk_candidates, list)
        assert isinstance(resp.fundamental_improvement, list)
        assert isinstance(resp.corporate_event_opportunities, list)
        assert isinstance(resp.divergence_candidates, list)

        # Verify ranking order
        if len(resp.top_ranked) >= 2:
            assert resp.top_ranked[0].expected_attractiveness_score >= resp.top_ranked[1].expected_attractiveness_score


def test_wp8_mode_b_deep_research_dossier():
    """Verify Mode B produces an exhaustive 8-section research dossier for an Indian equity."""
    with SessionLocal() as db:
        inst = db.query(Instrument).filter(Instrument.symbol == "RELIANCE", Instrument.is_active == True).first()
        assert inst is not None

        engine = ModeBDeepIntelligenceEngine()
        report = engine.conduct_deep_investigation(db=db, instrument=inst)

        # Section A: Overview
        assert report.symbol == "RELIANCE"
        assert report.reference_price > 0.0

        # Section B: Technical & Volume Profile
        assert "volume_profile" in report.technical_intelligence
        assert "multi_timeframe_alignment" in report.technical_intelligence

        # Section C: Fundamental
        assert report.fundamental_intelligence is not None
        assert report.fundamental_intelligence.piotroski_f_score is not None
        assert report.fundamental_intelligence.altman_z_score is not None

        # Section D: News & Disclosures
        assert "corporate_disclosures" in report.news_intelligence

        # Section E: Sector & Macro
        assert report.sector_intelligence is not None
        assert report.macro_intelligence is not None

        # Section F: Historical Analogues
        assert report.historical_analogue_intelligence is not None

        # Section G: Forecast Matrix (All 6 horizons)
        for h in ["1d", "3d", "5d", "10d", "20d", "60d"]:
            assert h in report.multi_horizon_forecasts

        # Section H: Research Conclusion & Scenarios
        assert len(report.scenarios) >= 3
        assert report.overall_directional_bias in [DirectionalStance.BULLISH, DirectionalStance.BEARISH, DirectionalStance.NEUTRAL]
        assert report.composite_conviction > 0.0
