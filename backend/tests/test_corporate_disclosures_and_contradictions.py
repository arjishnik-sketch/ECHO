"""Unit and point-in-time integrity tests for Corporate Disclosures and Cross-Layer Contradictions (WP3)."""

import pytest
from datetime import datetime, timezone, timedelta

from backend.app.intelligence.disclosure_engine import (
    CorporateDisclosureEngine,
    CorporateDisclosureItem,
    DisclosureCategory,
    DisclosureClassification,
)
from backend.app.intelligence.contradiction_engine import (
    CrossLayerContradictionDetector,
    ContradictionSeverity,
)


def test_corporate_disclosure_point_in_time_enforcement():
    """Verify disclosures published after the as-of timestamp are strictly excluded."""
    engine = CorporateDisclosureEngine()

    # Baseline query at current time includes all Reliance disclosures
    all_disc = engine.get_disclosures_point_in_time("RELIANCE")
    assert len(all_disc) >= 2

    # Query with historical as-of prior to Q2 FY27 board meeting (e.g. 2026-09-01)
    as_of_sept = datetime(2026, 9, 1, 0, 0, 0, tzinfo=timezone.utc)
    sept_disc = engine.get_disclosures_point_in_time("RELIANCE", as_of=as_of_sept)

    # Disclosures published on 2026-10-18 must NOT be visible as of 2026-09-01
    assert len(sept_disc) == 0

    # Query with as-of just after the board meeting (e.g. 2026-10-19)
    as_of_oct = datetime(2026, 10, 19, 0, 0, 0, tzinfo=timezone.utc)
    oct_disc = engine.get_disclosures_point_in_time("RELIANCE", as_of=as_of_oct)
    assert len(oct_disc) >= 2
    assert oct_disc[0].content_hash is not None
    assert len(oct_disc[0].stated_facts) > 0


def test_contradiction_bullish_vs_promoter_pledging():
    """Verify critical contradiction fires when stock is technically bullish but promoter pledge is high."""
    detector = CrossLayerContradictionDetector()

    contradictions = detector.detect_contradictions(
        symbol="TEST_CO",
        technical_evidence={"direction": "bullish"},
        fundamental_evidence={"promoter_pledged_pct": 28.5},
    )

    crit_pledge = [c for c in contradictions if c.category == "BULLISH_TREND_VS_PROMOTER_ENCUMBRANCE"]
    assert len(crit_pledge) == 1
    assert crit_pledge[0].severity == ContradictionSeverity.CRITICAL
    assert "28.5%" in crit_pledge[0].conflicting_evidence

    penalty = detector.calculate_penalty(contradictions)
    assert penalty <= 0.65


def test_contradiction_earnings_vs_cashflow_accruals():
    """Verify contradiction triggers on high profit growth with poor operating cash conversion."""
    detector = CrossLayerContradictionDetector()

    contradictions = detector.detect_contradictions(
        symbol="ACCRUAL_RISK_CO",
        technical_evidence={"direction": "bullish"},
        fundamental_evidence={
            "net_profit_cr": 10000.0,
            "free_cash_flow_cr": 2000.0,  # FCF is only 20% of net profit
            "revenue_growth_yoy_pct": 18.0,
        },
    )

    accrual_contra = [c for c in contradictions if c.category == "EARNINGS_VS_CASH_FLOW_DIVERGENCE"]
    assert len(accrual_contra) == 1
    assert accrual_contra[0].severity == ContradictionSeverity.HIGH


def test_contradiction_volume_profile_trapped_price():
    """Verify contradiction triggers when bullish signal is trapped below Value Area Low."""
    detector = CrossLayerContradictionDetector()

    contradictions = detector.detect_contradictions(
        symbol="TRAPPED_CO",
        technical_evidence={"direction": "bullish"},
        volume_profile={
            "status": "VALID",
            "acceptance_status": "BELOW_VALUE_AREA",
            "val_price": 2450.0,
        },
    )

    vp_contra = [c for c in contradictions if c.category == "TECHNICAL_BREAKOUT_VS_VOLUME_PROFILE_TRAP"]
    assert len(vp_contra) == 1
    assert vp_contra[0].severity == ContradictionSeverity.HIGH
