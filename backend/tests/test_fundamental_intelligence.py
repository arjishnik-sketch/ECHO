"""Unit and quantitative tests for Piotroski F-Score, Altman Z-Score, and Fundamental Intelligence (WP2)."""

import pytest
from backend.app.intelligence.fundamental_models import (
    compute_piotroski_f_score,
    compute_altman_z_score,
    fuse_fundamental_intelligence,
)
from backend.app.intelligence.fundamental_engine import FundamentalIntelligenceEngine


def test_piotroski_f_score_high_quality():
    """Verify high-quality firm achieves 8-9 points across all 9 criteria."""
    firm_data = {
        "net_profit_cr": 45000.0,
        "net_profit_prior_cr": 40000.0,
        "total_assets_cr": 200000.0,
        "total_assets_prior_cr": 190000.0,
        "cfo_cr": 55000.0,  # CFO > Net Profit (accrual pass)
        "roa_pct": 18.5,
        "roa_prior_pct": 15.2,  # Improving ROA
        "debt_to_equity": 0.0,  # Debt free
        "debt_to_equity_prior": 0.05,
        "current_ratio": 2.2,
        "current_ratio_prior": 1.9,
        "shares_diluted_yoy": False,
        "gross_margin_pct": 28.5,
        "gross_margin_prior_pct": 26.2,
        "asset_turnover": 1.45,
        "asset_turnover_prior": 1.30,
    }
    res = compute_piotroski_f_score(firm_data)
    assert res["score"] == 9
    assert res["max_score"] == 9
    assert "STRONG_QUALITY" in res["interpretation"]
    assert res["components"]["positive_roa"]["passed"] is True
    assert res["components"]["cfo_exceeds_net_income"]["passed"] is True
    assert res["components"]["no_dilution"]["passed"] is True


def test_piotroski_f_score_distressed_firm():
    """Verify distressed firm with negative cash flows and deteriorating margins scores low."""
    firm_data = {
        "net_profit_cr": -500.0,
        "net_profit_prior_cr": 100.0,
        "total_assets_cr": 5000.0,
        "total_assets_prior_cr": 5200.0,
        "cfo_cr": -1200.0,
        "roa_pct": -4.2,
        "roa_prior_pct": -1.0,
        "debt_to_equity": 2.8,
        "debt_to_equity_prior": 1.5,
        "current_ratio": 0.7,
        "current_ratio_prior": 1.1,
        "shares_diluted_yoy": True,
        "gross_margin_pct": 4.0,
        "gross_margin_prior_pct": 8.5,
        "asset_turnover": 0.60,
        "asset_turnover_prior": 0.75,
    }
    res = compute_piotroski_f_score(firm_data)
    assert res["score"] <= 2
    assert "WEAK_QUALITY" in res["interpretation"]


def test_altman_z_score_models():
    """Verify Altman Z-Score selects appropriate formula by sector and flags banking exemption."""
    # 1. Manufacturing firm (Original Z)
    mfg_data = {
        "total_assets_cr": 100000.0,
        "working_capital_cr": 25000.0,
        "retained_earnings_cr": 40000.0,
        "ebit_cr": 18000.0,
        "total_liabilities_cr": 45000.0,
        "market_cap_cr": 350000.0,
        "revenue_cr": 120000.0,
    }
    mfg_res = compute_altman_z_score(mfg_data, sector="Energy & Manufacturing")
    assert mfg_res["status"] == "VALID"
    assert mfg_res["model"] == "ORIGINAL_ALTMAN_Z_MANUFACTURING"
    assert mfg_res["zone"] == "SAFE"
    assert mfg_res["score"] > 2.99

    # 2. Service / IT firm (Altman Z'')
    service_data = {
        "total_assets_cr": 50000.0,
        "working_capital_cr": 15000.0,
        "retained_earnings_cr": 25000.0,
        "ebit_cr": 12000.0,
        "total_liabilities_cr": 18000.0,
        "market_cap_cr": 180000.0,
        "revenue_cr": 60000.0,
    }
    serv_res = compute_altman_z_score(service_data, sector="Information Technology")
    assert serv_res["status"] == "VALID"
    assert serv_res["model"] == "ALTMAN_Z_DOUBLE_PRIME_EMERGING_SERVICE"
    assert serv_res["zone"] == "SAFE"
    assert serv_res["score"] > 2.60

    # 3. Bank / Financial Institution Exemption
    bank_res = compute_altman_z_score({}, sector="Financial Services (Banking)")
    assert bank_res["status"] == "NOT_APPLICABLE"
    assert bank_res["zone"] == "NOT_APPLICABLE"
    assert "banks and financial institutions" in bank_res["interpretation"]


def test_fundamental_intelligence_engine_integration():
    """Verify full engine returns populated Piotroski and Altman fields."""
    engine = FundamentalIntelligenceEngine(allow_fixtures=True)
    tcs_fund = engine.get_fundamentals("TCS")

    assert tcs_fund is not None
    assert tcs_fund.piotroski_f_score is not None
    assert tcs_fund.piotroski_f_score >= 7
    assert tcs_fund.altman_z_score is not None
    assert tcs_fund.altman_zone == "SAFE"
    assert tcs_fund.financial_health_score >= 75.0

    # HDFC Bank test
    hdfc_fund = engine.get_fundamentals("HDFCBANK")
    assert hdfc_fund is not None
    assert hdfc_fund.altman_zone == "NOT_APPLICABLE"
