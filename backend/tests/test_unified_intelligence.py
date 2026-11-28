"""Comprehensive Unit and Integration Tests for Unified Intelligence Architecture (Mission 10).

Verifies:
1. First-passage vs terminal price-target probabilities mathematical consistency (touch >= close).
2. Multi-horizon distribution monotonicity (P10 <= P25 <= P50 <= P75 <= P90).
3. Strict point-in-time enforcement in Deep News Intelligence (zero future leak).
4. Fundamental intelligence health scoring, leverage checks, and red flags.
5. Macro India VIX regimes and Sector relative strength calculations.
6. Cross-layer intelligence fusion, contradiction detection, and explainability.
7. Mode A: Autonomous Market Discovery ranking and opportunity categorizations.
8. Mode B: Deep Stock Intelligence end-to-end multi-layered investigation.
9. REST API endpoints for /discovery and /deep-intelligence.
"""

from datetime import datetime, timezone
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.main import app
from backend.app.db.session import SessionLocal
from backend.app.models.instrument import Instrument
from backend.app.intelligence.schemas import (
    AnalyticalLayer,
    DirectionalStance,
    IntelligenceEvidence,
)
from backend.app.intelligence.news_engine import DeepNewsIntelligenceEngine
from backend.app.intelligence.fundamental_engine import FundamentalIntelligenceEngine
from backend.app.intelligence.macro_sector_engine import MacroSectorIntelligenceEngine
from backend.app.intelligence.probabilistic_engine import (
    compute_target_probabilities,
    generate_multi_horizon_distribution,
    generate_scenarios,
)
from backend.app.intelligence.fusion_engine import CrossLayerFusionEngine
from backend.app.intelligence.mode_a_discovery import ModeADiscoveryEngine
from backend.app.intelligence.mode_b_deep import ModeBDeepIntelligenceEngine


@pytest.fixture(scope="module")
def db():
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


# -------------------------------------------------------------
# 1. Probabilistic Price-Target Consistency
# -------------------------------------------------------------

def test_target_probabilities_mathematical_consistency():
    """Verify that touch probability >= close probability for any target."""
    ref_price = 1000.0
    targets = compute_target_probabilities(
        reference_price=ref_price,
        horizon_days=30,
        expected_annual_drift=0.10,
        annual_volatility=0.25,
        custom_targets=[900.0, 950.0, 1050.0, 1100.0],
    )
    assert len(targets) == 4
    for t in targets:
        # Probabilities must be valid in [0, 1]
        assert 0.0 <= t.touch_probability <= 1.0
        assert 0.0 <= t.close_probability <= 1.0
        # Crucial invariant: Touching target at ANY time during horizon >= Closing above/below at maturity
        assert t.touch_probability >= t.close_probability - 1e-6
        # Confidence intervals must be bounded in [0, 1]
        assert 0.0 <= t.touch_ci_95[0] <= t.touch_ci_95[1] <= 1.0
        assert 0.0 <= t.close_ci_95[0] <= t.close_ci_95[1] <= 1.0


def test_multi_horizon_distribution_percentile_monotonicity():
    """Verify distribution percentiles obey strict ordering: P10 <= P25 <= P50 <= P75 <= P90."""
    dist = generate_multi_horizon_distribution(
        reference_price=1200.0,
        horizon="10d",
        expected_return_pct=2.5,
        annual_volatility=0.22,
    )
    p = dist.distribution_percentiles
    assert p["P10"] <= p["P25"] <= p["P50"] <= p["P75"] <= p["P90"]
    assert dist.expected_max_drawdown_pct >= 0.0
    assert dist.expected_max_favourable_pct >= 0.0


def test_scenario_generation_probabilities_sum():
    """Verify scenario outcomes form a coherent probability distribution summing to ~1.0."""
    scenarios = generate_scenarios(
        reference_price=500.0,
        horizon="20d",
        directional_bias="bullish",
    )
    assert len(scenarios) == 4
    prob_sum = sum(s.probability for s in scenarios)
    assert pytest.approx(prob_sum, 0.01) == 1.0
    for s in scenarios:
        assert s.target_price_low <= s.target_price_high
        assert len(s.invalidation_criteria) >= 1


# -------------------------------------------------------------
# 2. News Point-in-Time Enforcement
# -------------------------------------------------------------

def test_news_engine_point_in_time_enforcement():
    """Verify that news items published after as_of cutoff are strictly omitted."""
    engine = DeepNewsIntelligenceEngine()

    # Query with as_of prior to October 2026 Q2 results (e.g. August 1, 2026)
    cutoff_dt = datetime(2026, 8, 1, 0, 0, 0, tzinfo=timezone.utc)
    early_news = engine.get_news_for_instrument("RELIANCE", as_of=cutoff_dt, lookback_days=180)
    for n in early_news:
        assert n.published_at <= cutoff_dt

    # Ensure October 18 Q2 result is NOT present in August cutoff
    oct_headlines = [n.headline for n in early_news if "Q2 EBITDA" in n.headline]
    assert len(oct_headlines) == 0

    # Query with modern date (October 25, 2026)
    later_cutoff = datetime(2026, 10, 25, 0, 0, 0, tzinfo=timezone.utc)
    modern_news = engine.get_news_for_instrument("RELIANCE", as_of=later_cutoff, lookback_days=180)
    oct_q2 = [n for n in modern_news if "Q2 EBITDA" in n.headline]
    assert len(oct_q2) >= 1
    assert oct_q2[0].sentiment == "POSITIVE"


# -------------------------------------------------------------
# 3. Fundamental & Macro/Sector Intelligence
# -------------------------------------------------------------

def test_fundamental_intelligence_scoring_and_red_flags():
    """Verify financial health score, ROCE, and red flag handling."""
    engine = FundamentalIntelligenceEngine()

    # High quality cash-rich stock (TCS: 0 debt, > 50% ROCE)
    tcs = engine.get_fundamentals("TCS")
    assert tcs is not None
    assert tcs.debt_to_equity == 0.0
    assert tcs.roce_pct > 50.0
    assert tcs.financial_health_score >= 75.0
    assert len(tcs.red_flags) == 0

    # Fragile/leveraged profile (VIPCLOTHNG: low ROCE, high debt)
    vip = engine.get_fundamentals("VIPCLOTHNG")
    assert vip is not None
    assert vip.financial_health_score < 55.0
    assert len(vip.red_flags) >= 1


def test_macro_sector_intelligence_evaluation():
    """Verify India VIX regime and sector leadership calculations."""
    engine = MacroSectorIntelligenceEngine()

    macro = engine.get_macro_intelligence()
    assert macro.india_vix > 0
    assert macro.vix_regime in ["LOW", "NORMAL", "EXPANDING", "EXTREME"]

    sec = engine.get_sector_intelligence("INFY")
    assert sec is not None
    assert sec.sector_name == "Nifty IT"
    assert sec.relative_strength_vs_nifty > 1.0


# -------------------------------------------------------------
# 4. Cross-Layer Intelligence Fusion
# -------------------------------------------------------------

def test_cross_layer_fusion_contradiction_detection():
    """Verify that conflicting technical vs fundamental/news layers trigger contradictions."""
    fusion = CrossLayerFusionEngine()

    # Create artificial conflicting evidence: Strong technical breakout vs Terrible fundamentals
    ev_tech = IntelligenceEvidence(
        layer=AnalyticalLayer.TECHNICAL,
        direction=DirectionalStance.BULLISH,
        score=0.8,
        confidence=0.9,
        weight=1.0,
        summary="Strong 20d breakout with volume surge",
    )
    ev_fund = IntelligenceEvidence(
        layer=AnalyticalLayer.FUNDAMENTAL,
        direction=DirectionalStance.BEARISH,
        score=-0.7,
        confidence=0.85,
        weight=1.0,
        summary="Deteriorating earnings and high debt",
    )

    verdict = fusion.fuse_evidence([ev_tech, ev_fund], symbol="TEST", reference_price=100.0)
    assert len(verdict["contradictions"]) >= 1
    assert "contradicts" in verdict["contradictions"][0] or "conflicts" in verdict["contradictions"][0]
    assert len(verdict["invalidation_criteria"]) >= 1


# -------------------------------------------------------------
# 5. Mode A: Autonomous Market Discovery Integration
# -------------------------------------------------------------

def test_mode_a_discovery_engine_execution(db: Session):
    """Verify that Mode A successfully scans active NSE equities and ranks opportunities."""
    engine = ModeADiscoveryEngine()
    res = engine.discover_opportunities(db=db, exchange="NSE")

    assert res.total_instruments_scanned > 0
    assert res.matched_opportunities_count > 0
    assert len(res.top_ranked) > 0

    # Ensure ranking is strictly monotonic by Expected Attractiveness Score
    scores = [o.expected_attractiveness_score for o in res.top_ranked]
    assert scores == sorted(scores, reverse=True)

    top_opp = res.top_ranked[0]
    assert top_opp.expected_attractiveness_score >= 10.0
    assert top_opp.primary_horizon == "10d"
    assert top_opp.directional_bias in [DirectionalStance.BULLISH, DirectionalStance.BEARISH, DirectionalStance.NEUTRAL]


# -------------------------------------------------------------
# 6. Mode B: Deep Stock Intelligence Integration
# -------------------------------------------------------------

def test_mode_b_deep_investigation_execution(db: Session):
    """Verify that Mode B runs full multi-layered investigation on RELIANCE."""
    inst = db.query(Instrument).filter(Instrument.symbol == "RELIANCE").first()
    assert inst is not None

    engine = ModeBDeepIntelligenceEngine()
    report = engine.conduct_deep_investigation(db=db, instrument=inst)

    assert report.symbol == "RELIANCE"
    assert report.reference_price > 0
    assert report.composite_conviction >= 0.0
    assert len(report.multi_horizon_forecasts) >= 4
    assert len(report.scenarios) == 4
    assert report.fundamental_intelligence is not None
    assert report.sector_intelligence is not None
    assert report.macro_intelligence is not None


# -------------------------------------------------------------
# 7. REST API Endpoints Verification
# -------------------------------------------------------------

def test_discovery_and_deep_intelligence_api_endpoints(client: TestClient, db: Session):
    """Verify HTTP endpoints for Mode A discovery and Mode B deep investigation."""
    # Mode A Discovery Endpoint
    res_a = client.get("/api/v1/discovery?exchange=NSE")
    assert res_a.status_code == 200
    data_a = res_a.json()
    assert "top_ranked" in data_a
    assert len(data_a["top_ranked"]) > 0

    # Mode B Deep Intelligence Endpoint
    inst = db.query(Instrument).filter(Instrument.symbol == "RELIANCE").first()
    assert inst is not None

    res_b = client.get(f"/api/v1/deep-intelligence/{inst.id}")
    assert res_b.status_code == 200
    data_b = res_b.json()
    assert data_b["symbol"] == "RELIANCE"
    assert "multi_horizon_forecasts" in data_b
    assert "scenarios" in data_b

    # Mode B Custom Probabilities Endpoint
    res_prob = client.get(f"/api/v1/deep-intelligence/{inst.id}/probabilities?horizon_days=30&targets=1100,1200,1300")
    assert res_prob.status_code == 200
    prob_list = res_prob.json()
    assert len(prob_list) == 3
    for p in prob_list:
        assert p["touch_probability"] >= p["close_probability"] - 1e-6
