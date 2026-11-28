"""Adversarial tests for Fundamental Data Truthfulness & Scoring Integrity (Mission 12.1.2).

Verifies that no fabricated defaults (PE 20, PB 2, ROE 15%, ROCE 1.15*ROE, FCF 0.75*CFO,
Promoter 50%, Institutional 30%, Pledged 0%) enter normalized fundamental data, and
missing inputs are never treated as zeros or awarded false debt-free bonuses.
"""

import pytest
from unittest.mock import MagicMock

from backend.app.intelligence.provenance import DataQualityStatus
from backend.app.intelligence.fundamental_provider import YFinanceFundamentalProvider
from backend.app.intelligence.fundamental_models import (
    compute_piotroski_f_score,
    compute_altman_z_score,
    fuse_fundamental_intelligence,
)
from backend.app.intelligence.fundamental_engine import FundamentalIntelligenceEngine


def test_fundamental_provider_eliminates_fabricated_defaults():
    """Verify missing source metrics in yfinance result in explicit None, never hardcoded defaults."""
    provider = YFinanceFundamentalProvider()

    # Mock yfinance Ticker info returning only partial fields
    mock_info = {
        "trailingPE": None,          # Missing P/E
        "priceToBook": None,         # Missing P/B
        "returnOnEquity": None,      # Missing ROE
        "returnOnAssets": None,      # Missing ROA
        "debtToEquity": None,        # Missing Debt/Equity
        "freeCashflow": None,        # Missing FCF
        "operatingCashflow": 1e8,    # 10 Cr CFO
        "heldPercentInsiders": None, # Missing promoter
        "heldPercentInstitutions": None, # Missing institutional
        "totalRevenue": 5e8,         # 50 Cr Revenue
        "currency": "INR",
        "exchange": "NSE",
    }

    mock_ticker = MagicMock()
    mock_ticker.info = mock_info
    
    with pytest.MonkeyPatch.context() as mp:
        import yfinance as yf
        mp.setattr(yf, "Ticker", lambda sym: mock_ticker)

        data = provider.get_financials("TESTSTOCK")
        assert data is not None

        # Verify NO fabricated defaults
        assert data["pe_ratio"] is None, f"Expected None for missing PE, got {data['pe_ratio']}"
        assert data["pb_ratio"] is None, f"Expected None for missing PB, got {data['pb_ratio']}"
        assert data["roe_pct"] is None, f"Expected None for missing ROE, got {data['roe_pct']}"
        assert data["roce_pct"] is None, f"Expected None for missing ROCE, got {data['roce_pct']}"
        assert data["free_cash_flow_cr"] is None, f"Expected None for missing FCF (not 75% of CFO), got {data['free_cash_flow_cr']}"
        assert data["promoter_holding_pct"] is None, f"Expected None for missing promoter holding, got {data['promoter_holding_pct']}"
        assert data["institutional_holding_pct"] is None, f"Expected None for missing institutional holding, got {data['institutional_holding_pct']}"
        assert data["debt_to_equity"] is None, f"Expected None for missing debt/equity, got {data['debt_to_equity']}"

        # Quality status must be VERIFIED_PARTIAL
        assert data["quality_status"] == DataQualityStatus.VERIFIED_PARTIAL.value
        assert "pe_ratio" in data["missing_fields"]
        assert "debt_to_equity" in data["missing_fields"]


def test_fundamental_engine_does_not_award_debt_free_bonus_for_missing_leverage():
    """Verify missing debt_to_equity is not defaulted to 0.0 or awarded the +12 point debt-free bonus."""
    provider = MagicMock()
    # Provide data where debt_to_equity is None
    provider.get_financials.return_value = {
        "symbol": "PARTIALCO",
        "revenue_cr": 1000.0,
        "net_profit_cr": 100.0,
        "debt_to_equity": None,  # Missing
        "roe_pct": 15.0,
        "sector": "Technology",
    }

    engine = FundamentalIntelligenceEngine(provider=provider, allow_fixtures=False)
    profile = engine.get_fundamentals("PARTIALCO")
    assert profile is not None
    assert profile.debt_to_equity is None

    # Check strengths: must NOT claim "Zero long-term debt (Debt-free balance sheet)"
    assert not any("Debt-free balance sheet" in s for s in profile.strengths), \
        "Engine awarded debt-free balance sheet bonus on missing debt/equity data!"


def test_piotroski_f_score_honest_handling_of_missing_inputs():
    """Verify Piotroski returns INSUFFICIENT_DATA and score=None when fewer than 5 criteria can be evaluated."""
    # Data with only 2 available metrics
    sparse_financials = {
        "net_profit_cr": 50.0,
        "revenue_growth_yoy_pct": 10.0,
    }

    res = compute_piotroski_f_score(sparse_financials)
    assert res["status"] == "INSUFFICIENT_DATA"
    assert res["score"] is None
    assert res["available_tests"] < 5
    assert "INSUFFICIENT_DATA" in res["interpretation"]
    assert res["components"]["positive_roa"]["status"] == "UNAVAILABLE"
    assert res["components"]["improving_roa"]["status"] == "UNAVAILABLE"


def test_altman_z_score_rejection_of_missing_balance_sheet():
    """Verify Altman Z-score does not invent total assets, liabilities, or working capital when missing."""
    sparse_financials = {
        "revenue_cr": 500.0,
        "net_profit_cr": 50.0,
        # Missing total_assets_cr, total_liabilities_cr, working_capital_cr, retained_earnings_cr
    }

    res = compute_altman_z_score(sparse_financials, sector="Manufacturing")
    assert res["status"] == "INSUFFICIENT_DATA"
    assert res["score"] is None
    assert res["zone"] == "UNAVAILABLE"
    assert "missing_components" in res
    assert len(res["missing_components"]) > 0


def test_altman_z_score_not_applicable_to_banks():
    """Verify Altman Z-Score explicitly returns NOT_APPLICABLE for banks and financial institutions."""
    bank_financials = {
        "total_assets_cr": 200000.0,
        "revenue_cr": 25000.0,
        "net_profit_cr": 5000.0,
    }
    res = compute_altman_z_score(bank_financials, sector="Financial Services (Banking)")
    assert res["status"] == "NOT_APPLICABLE"
    assert res["score"] is None
    assert res["zone"] == "NOT_APPLICABLE"
