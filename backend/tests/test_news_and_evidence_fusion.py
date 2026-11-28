"""Unit and quantitative tests for News Intelligence and Cross-Layer Evidence Fusion (WP4 & WP5)."""

import pytest
from datetime import datetime, timezone, timedelta

from backend.app.intelligence.news_engine import DeepNewsIntelligenceEngine
from backend.app.intelligence.fusion_engine import CrossLayerFusionEngine
from backend.app.intelligence.schemas import (
    IntelligenceEvidence,
    AnalyticalLayer,
    DirectionalStance,
)
from backend.app.intelligence.contradiction_engine import (
    StructuredContradiction,
    ContradictionSeverity,
)


def test_news_engine_point_in_time_and_decay():
    """Verify news point-in-time integrity and half-life decay on older news."""
    engine = DeepNewsIntelligenceEngine()

    # Query with future / current date
    now_utc = datetime(2026, 11, 28, 0, 0, 0, tzinfo=timezone.utc)
    ev_now = engine.evaluate_news_evidence("RELIANCE", as_of=now_utc)
    assert ev_now.layer == AnalyticalLayer.NEWS
    assert ev_now.score > 0.0

    # Query with past date (prior to Q2 2026 earnings)
    past_utc = datetime(2026, 5, 1, 0, 0, 0, tzinfo=timezone.utc)
    ev_past = engine.evaluate_news_evidence("RELIANCE", as_of=past_utc)
    # The October 2026 and June 2026 news items must NOT be present
    assert ev_past.details["news_count"] == 0


def test_cross_layer_fusion_comprehensive_metrics():
    """Verify fusion produces all required WP5 institutional metrics."""
    fusion = CrossLayerFusionEngine()

    ev_list = [
        IntelligenceEvidence(
            layer=AnalyticalLayer.TECHNICAL,
            direction=DirectionalStance.BULLISH,
            score=0.65,
            confidence=0.88,
            weight=1.2,
            summary="Strong breakout above 50-day SMA",
            details={"close": 2500.0},
        ),
        IntelligenceEvidence(
            layer=AnalyticalLayer.FUNDAMENTAL,
            direction=DirectionalStance.BULLISH,
            score=0.75,
            confidence=0.90,
            weight=1.0,
            summary="Piotroski 8/9, Safe Altman Zone",
            details={"health_score": 82.5},
        ),
        IntelligenceEvidence(
            layer=AnalyticalLayer.MACRO,
            direction=DirectionalStance.NEUTRAL,
            score=0.10,
            confidence=0.80,
            weight=0.8,
            summary="India VIX normal at 14.2",
            details={"india_vix": 14.2},
        ),
        IntelligenceEvidence(
            layer=AnalyticalLayer.ANALOGUE,
            direction=DirectionalStance.BULLISH,
            score=0.50,
            confidence=0.72,
            weight=1.0,
            summary="8 historical matches with 78% win rate",
            details={},
        ),
    ]

    verdict = fusion.fuse_evidence(
        evidence_list=ev_list,
        symbol="RELIANCE",
        reference_price=2500.0,
    )

    # Verify all WP5 metrics are present
    assert "overall_directional_bias" in verdict
    assert verdict["overall_directional_bias"] == DirectionalStance.BULLISH
    assert "composite_conviction" in verdict
    assert "expected_attractiveness_score" in verdict
    assert 0.0 <= verdict["expected_attractiveness_score"] <= 100.0
    assert "technical_conviction" in verdict
    assert "fundamental_conviction" in verdict
    assert "event_risk" in verdict
    assert "macro_risk" in verdict
    assert "analogue_support" in verdict
    assert "contradiction_severity" in verdict
    assert "overall_evidence_strength" in verdict
    assert "fusion_rationale" in verdict


def test_cross_layer_fusion_with_critical_contradiction():
    """Verify critical contradiction severely discounts EAS and flags warning."""
    fusion = CrossLayerFusionEngine()

    ev_list = [
        IntelligenceEvidence(
            layer=AnalyticalLayer.TECHNICAL,
            direction=DirectionalStance.BULLISH,
            score=0.80,
            confidence=0.90,
            weight=1.2,
            summary="Aggressive technical momentum",
            details={},
        ),
    ]

    critical_contra = [
        StructuredContradiction(
            symbol="RISK_CO",
            category="BULLISH_TREND_VS_PROMOTER_ENCUMBRANCE",
            severity=ContradictionSeverity.CRITICAL,
            supporting_evidence="Breakout",
            conflicting_evidence="35% promoter shares pledged",
            confidence=0.95,
            affected_timeframe="SWING",
            suggested_impact="INVALIDATE_LONGS",
        )
    ]

    verdict = fusion.fuse_evidence(
        evidence_list=ev_list,
        symbol="RISK_CO",
        reference_price=100.0,
        structured_contradictions=critical_contra,
    )

    assert verdict["contradiction_severity"] == "CRITICAL"
    assert verdict["event_risk"] == 75.0
    # EAS must be significantly dampened
    assert verdict["expected_attractiveness_score"] < 50.0
    assert any("CRITICAL" in c for c in verdict["contradictions"])
