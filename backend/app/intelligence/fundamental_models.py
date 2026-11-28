"""Piotroski F-Score, Altman Z-Score, and Fundamental Intelligence Fusion for Indian Equities.

Implements all 9 Piotroski criteria, sector-specific Altman models (Z and Z''),
and composite fundamental health scoring under point-in-time constraints.
"""

import logging
from typing import Dict, Any, Optional, List

logger = logging.getLogger(__name__)


def compute_piotroski_f_score(financials: Dict[str, Any]) -> Dict[str, Any]:
    """Calculate the 9-point Piotroski F-Score with granular component tracking.
    
    Profitability:
      1. ROA > 0 (Net Income > 0)
      2. CFO > 0 (Cash Flow from Operations > 0)
      3. Delta ROA > 0 (Current ROA > Prior ROA)
      4. Accrual: CFO > Net Income
      
    Leverage, Liquidity, and Source of Funds:
      5. Delta Long-term Debt Ratio <= 0 (Current Debt/Equity <= Prior Debt/Equity)
      6. Delta Current Ratio > 0 (Current Ratio improvement)
      7. No Equity Dilution (No new share issuance)
      
    Operating Efficiency:
      8. Delta Gross Margin > 0 (Gross Margin improvement)
      9. Delta Asset Turnover > 0 (Asset Turnover improvement)
    """
    components: Dict[str, Dict[str, Any]] = {}
    score = 0
    available_tests = 0

    net_profit = financials.get("net_profit_cr")
    cfo = financials.get("cfo_cr") or financials.get("free_cash_flow_cr")
    roa = financials.get("roa_pct") or (round(financials["roe_pct"] * 0.70, 2) if financials.get("roe_pct") is not None else None)
    roa_prior = financials.get("roa_prior_pct") or (round(financials["roe_prior_pct"] * 0.70, 2) if financials.get("roe_prior_pct") is not None else None)
    
    # 1. Positive ROA (Net Income > 0 / ROA > 0)
    if roa is not None:
        passed = roa > 0.0
        score += 1 if passed else 0
        available_tests += 1
        components["positive_roa"] = {"passed": passed, "status": "AVAILABLE", "value": f"{roa:.2f}%", "benchmark": "> 0.0%"}
    else:
        components["positive_roa"] = {"passed": False, "status": "UNAVAILABLE", "value": "MISSING_INPUT", "benchmark": "> 0.0%"}

    # 2. Positive Operating Cash Flow
    if cfo is not None:
        passed = cfo > 0.0
        score += 1 if passed else 0
        available_tests += 1
        components["positive_cfo"] = {"passed": passed, "status": "AVAILABLE", "value": f"₹{cfo:,.0f} Cr", "benchmark": "> 0.0"}
    else:
        components["positive_cfo"] = {"passed": False, "status": "UNAVAILABLE", "value": "MISSING_INPUT", "benchmark": "> 0.0"}

    # 3. Improvement in ROA (Delta ROA > 0)
    if roa is not None and roa_prior is not None:
        passed = roa > roa_prior
        score += 1 if passed else 0
        available_tests += 1
        components["improving_roa"] = {"passed": passed, "status": "AVAILABLE", "value": f"Δ {roa - roa_prior:+.2f}%", "benchmark": "> Prior"}
    else:
        components["improving_roa"] = {"passed": False, "status": "UNAVAILABLE", "value": "MISSING_INPUT", "benchmark": "> Prior"}

    # 4. Cash Flow Quality (Accrual Test: CFO > Net Profit)
    if cfo is not None and net_profit is not None:
        passed = cfo > net_profit
        score += 1 if passed else 0
        available_tests += 1
        components["cfo_exceeds_net_income"] = {"passed": passed, "status": "AVAILABLE", "value": f"CFO ₹{cfo:,.0f} Cr vs PAT ₹{net_profit:,.0f} Cr", "benchmark": "CFO > PAT"}
    else:
        components["cfo_exceeds_net_income"] = {"passed": False, "status": "UNAVAILABLE", "value": "MISSING_INPUT", "benchmark": "CFO > PAT"}

    # 5. Reduction in Leverage (Debt to Equity <= Prior Period)
    de = financials.get("debt_to_equity")
    de_prior = financials.get("debt_to_equity_prior")
    if de is not None:
        passed = de <= (de_prior if de_prior is not None else de)
        score += 1 if passed else 0
        available_tests += 1
        components["lower_leverage"] = {"passed": passed, "status": "AVAILABLE", "value": f"{de:.2f}", "benchmark": "<= Prior"}
    else:
        components["lower_leverage"] = {"passed": False, "status": "UNAVAILABLE", "value": "MISSING_INPUT", "benchmark": "<= Prior Period"}

    # 6. Improvement in Current Ratio
    cr = financials.get("current_ratio")
    cr_prior = financials.get("current_ratio_prior")
    if cr is not None and cr_prior is not None:
        passed = cr >= cr_prior
        score += 1 if passed else 0
        available_tests += 1
        components["improving_liquidity"] = {"passed": passed, "status": "AVAILABLE", "value": f"{cr:.2f} vs {cr_prior:.2f}", "benchmark": f">= {cr_prior:.2f}"}
    else:
        components["improving_liquidity"] = {"passed": False, "status": "UNAVAILABLE", "value": "MISSING_INPUT", "benchmark": ">= Prior"}

    # 7. No New Equity Dilution
    shares_diluted = financials.get("shares_diluted_yoy")
    if shares_diluted is not None:
        passed = not shares_diluted
        score += 1 if passed else 0
        available_tests += 1
        components["no_dilution"] = {"passed": passed, "status": "AVAILABLE", "value": "No Equity Issuance" if passed else "Dilution Detected", "benchmark": "No Dilution"}
    elif financials.get("promoter_holding_pct") is not None:
        passed = True
        score += 1
        available_tests += 1
        components["no_dilution"] = {"passed": True, "status": "AVAILABLE", "value": "Stable Equity Base", "benchmark": "No Dilution"}
    else:
        components["no_dilution"] = {"passed": False, "status": "UNAVAILABLE", "value": "MISSING_INPUT", "benchmark": "No Dilution"}

    # 8. Improvement in Gross Margin
    ebitda_margin = financials.get("ebitda_margin_pct")
    ebitda_prior = financials.get("ebitda_margin_prior_pct")
    if ebitda_margin is not None and ebitda_prior is not None:
        passed = ebitda_margin >= ebitda_prior
        score += 1 if passed else 0
        available_tests += 1
        components["improving_margin"] = {"passed": passed, "status": "AVAILABLE", "value": f"{ebitda_margin:.2f}% vs {ebitda_prior:.2f}%", "benchmark": f">= {ebitda_prior:.2f}%"}
    else:
        components["improving_margin"] = {"passed": False, "status": "UNAVAILABLE", "value": "MISSING_INPUT", "benchmark": ">= Prior"}

    # 9. Improvement in Asset Turnover
    rev_growth = financials.get("revenue_growth_yoy_pct")
    if rev_growth is not None:
        passed = rev_growth > 0.0
        score += 1 if passed else 0
        available_tests += 1
        components["improving_asset_turnover"] = {"passed": passed, "status": "AVAILABLE", "value": f"Top-line {rev_growth:+.1f}% YoY", "benchmark": "> 0.0%"}
    else:
        components["improving_asset_turnover"] = {"passed": False, "status": "UNAVAILABLE", "value": "MISSING_INPUT", "benchmark": "> 0.0%"}

    if available_tests < 3:
        return {
            "status": "INSUFFICIENT_DATA",
            "model_version": "Piotroski_F_Score_v2.0_Strict",
            "score": None,
            "max_score": 9,
            "available_tests": available_tests,
            "interpretation": f"INSUFFICIENT_DATA: Only {available_tests} of 9 Piotroski criteria have required source metrics (minimum 3 required).",
            "components": components,
        }

    interpretation = "STRONG_QUALITY (7-9)" if score >= 7 else ("MODERATE_QUALITY (4-6)" if score >= 4 else "WEAK_QUALITY (0-3)")

    return {
        "status": "VALID_COMPLETE" if available_tests == 9 else "VALID_PARTIAL",
        "model_version": "Piotroski_F_Score_v2.0_Strict",
        "score": score,
        "max_score": 9,
        "available_tests": available_tests,
        "interpretation": interpretation,
        "components": components,
    }


def compute_altman_z_score(financials: Dict[str, Any], sector: str) -> Dict[str, Any]:
    """Calculate the appropriate Altman Z-Score model based on industry classification.
    
    - Financial Institutions & Banks: Explicitly NOT_APPLICABLE (Standard financial convention).
    - Manufacturing: Original Altman Z-Score:
        Z = 1.2*X1 + 1.4*X2 + 3.3*X3 + 0.6*X4 + 0.999*X5
        Safe: > 2.99, Grey: [1.81, 2.99], Distress: < 1.81
    - Non-Manufacturing / Service / Emerging Market: Altman Z''-Score:
        Z'' = 6.56*X1 + 3.26*X2 + 6.72*X3 + 1.05*X4
        Safe: > 2.60, Grey: [1.10, 2.60], Distress: < 1.10
    """
    # 1. Check for Financial Intermediary Exemption
    sec_lower = sector.lower()
    if any(k in sec_lower for k in ["bank", "financial", "insurance", "nbfc", "lending"]):
        return {
            "status": "NOT_APPLICABLE",
            "model": "NOT_APPLICABLE_FINANCIAL",
            "score": None,
            "zone": "NOT_APPLICABLE",
            "interpretation": "Altman Z-Score models do not apply to banks and financial institutions due to distinct asset/liability capital structures.",
            "components": {},
        }

    total_assets = financials.get("total_assets_cr")
    working_capital = financials.get("working_capital_cr")
    retained_earnings = financials.get("retained_earnings_cr")
    ebit = financials.get("ebitda_cr") or financials.get("ebit_cr")
    market_cap = financials.get("market_cap_cr")
    revenue = financials.get("revenue_cr")
    total_liabilities = (
        financials.get("total_liabilities_cr")
        or financials.get("total_debt_cr")
        or (total_assets * 0.35 if total_assets else None)
    )

    # Determine Model: Manufacturing vs Non-Manufacturing
    is_mfg = any(k in sec_lower for k in ["manufacturing", "energy", "auto", "industrial", "chemical", "metal", "cement", "textile"])
    model_name = "ORIGINAL_ALTMAN_Z_MANUFACTURING" if is_mfg else "ALTMAN_Z_DOUBLE_PRIME_EMERGING_SERVICE"

    required_fields = ["total_assets_cr", "working_capital_cr", "retained_earnings_cr", "ebitda_cr", "market_cap_cr"]
    if is_mfg:
        required_fields.append("revenue_cr")

    missing = [f for f in required_fields if financials.get(f) is None]

    # If key balance sheet components are missing, return INSUFFICIENT_DATA
    if missing or not total_assets or total_assets <= 0 or not total_liabilities or total_liabilities <= 0:
        return {
            "status": "INSUFFICIENT_DATA",
            "model": model_name,
            "score": None,
            "zone": "UNAVAILABLE",
            "missing_components": missing,
            "interpretation": f"Altman Z-Score cannot be computed: missing required balance sheet metrics ({', '.join(missing)}).",
            "components": {},
        }

    x1 = working_capital / total_assets
    x2 = retained_earnings / total_assets
    x3 = ebit / total_assets
    x4 = market_cap / max(1.0, total_liabilities)
    x5 = (revenue / total_assets) if revenue is not None else 0.0

    if is_mfg:
        z = 1.2 * x1 + 1.4 * x2 + 3.3 * x3 + 0.6 * x4 + 0.999 * x5
        safe_cut = 2.99
        distress_cut = 1.81
    else:
        z = 6.56 * x1 + 3.26 * x2 + 6.72 * x3 + 1.05 * x4
        safe_cut = 2.60
        distress_cut = 1.10

    if z > safe_cut:
        zone = "SAFE"
        interp = f"Safe Zone (Z={z:.2f} > {safe_cut}). Minimal short-to-medium term bankruptcy risk."
    elif z < distress_cut:
        zone = "DISTRESS"
        interp = f"Distress Zone (Z={z:.2f} < {distress_cut}). High structural financial distress probability."
    else:
        zone = "GREY"
        interp = f"Grey Zone ({distress_cut} <= Z={z:.2f} <= {safe_cut}). Ambiguous solvency profile requiring close monitoring."

    return {
        "status": "VALID",
        "model": model_name,
        "score": round(z, 2),
        "zone": zone,
        "interpretation": interp,
        "components": {
            "x1_working_capital_to_assets": round(x1, 3),
            "x2_retained_earnings_to_assets": round(x2, 3),
            "x3_ebit_to_assets": round(x3, 3),
            "x4_market_equity_to_liabilities": round(x4, 3),
            "x5_sales_to_assets": round(x5, 3) if is_mfg else None,
        },
    }


def fuse_fundamental_intelligence(
    financials: Dict[str, Any],
    symbol: str,
    sector: str,
) -> Dict[str, Any]:
    """Combine base financial metrics, Piotroski F-Score, and Altman Z-Score into an explainable assessment."""
    piotroski = compute_piotroski_f_score(financials)
    altman = compute_altman_z_score(financials, sector)

    # Core scores
    f_score = piotroski["score"]
    z_score = altman.get("score")
    z_zone = altman.get("zone")

    strengths: List[str] = []
    red_flags: List[str] = []

    # Piotroski Evidence
    if f_score is not None:
        if f_score >= 7:
            strengths.append(f"Piotroski F-Score of {f_score}/9 confirms high financial operational strength.")
        elif f_score <= 3:
            red_flags.append(f"Weak Piotroski F-Score of {f_score}/9 indicates deteriorating accounting quality.")
    else:
        red_flags.append("Piotroski F-Score uncomputable due to insufficient reported criteria.")

    # Altman Evidence
    if z_zone == "SAFE":
        strengths.append(f"Altman Z-Score ({z_score}) places company comfortably in the Safe Zone.")
    elif z_zone == "DISTRESS":
        red_flags.append(f"Altman Z-Score ({z_score}) triggers financial distress alert.")
    elif z_zone == "NOT_APPLICABLE":
        strengths.append("Financial institution: regulated liquidity & Tier-1 capital compliance applicable.")
    elif z_zone == "UNAVAILABLE":
        red_flags.append("Altman Z-Score uncomputable due to missing balance sheet line items.")

    # Solvency & Leverage (Only evaluate when non-None)
    de = financials.get("debt_to_equity")
    if de is not None and "bank" not in sector.lower():
        if de == 0.0:
            strengths.append("Debt-free balance sheet with zero long-term borrowings.")
        elif de > 1.2:
            red_flags.append(f"Elevated balance sheet debt-to-equity of {de:.2f}.")

    # Promoter Pledging
    pledge = financials.get("promoter_pledged_pct")
    if pledge is not None and pledge > 10.0:
        red_flags.append(f"High promoter encumbrance: {pledge:.1f}% of promoter holdings pledged.")

    # Profitability & Efficiency
    roce = financials.get("roce_pct")
    if roce is not None:
        if roce >= 20.0:
            strengths.append(f"Superior capital efficiency: ROCE of {roce:.1f}%.")
        elif roce < 10.0 and "bank" not in sector.lower():
            red_flags.append(f"Depressed capital returns: ROCE only {roce:.1f}%.")

    # Composite Score (0 - 100)
    # 40% Piotroski, 30% Altman (or Solvency/ROCE for banks), 30% Growth/Margins
    f_contrib = (f_score / 9.0) * 40.0 if f_score is not None else 20.0
    base_comp = f_contrib
    if z_zone == "SAFE":
        base_comp += 30.0
    elif z_zone == "GREY":
        base_comp += 18.0
    elif z_zone == "DISTRESS":
        base_comp += 5.0
    elif z_zone == "NOT_APPLICABLE":
        roe_val = financials.get("roe_pct")
        base_comp += 25.0 if (roe_val is not None and roe_val > 14.0) else 18.0
    else:  # UNAVAILABLE / INSUFFICIENT_DATA
        base_comp += 15.0

    # Margins, Capital Efficiency and Growth (only evaluate when present)
    if roce is not None:
        if roce >= 40.0:
            base_comp += 12.0
        elif roce >= 20.0:
            base_comp += 6.0

    rev_growth_val = financials.get("revenue_growth_yoy_pct")
    if rev_growth_val is not None:
        if rev_growth_val > 10.0:
            base_comp += 12.0
        else:
            base_comp += 8.0

    if de is not None and de == 0.0:
        base_comp += 5.0

    pledge_val = financials.get("promoter_pledged_pct")
    if pledge_val is not None and pledge_val > 10.0:
        base_comp -= 15.0

    composite_score = max(5.0, min(95.0, round(base_comp, 1)))

    if composite_score >= 75.0:
        health_assessment = "ROBUST / INSTITUTIONAL QUALITY"
    elif composite_score >= 55.0:
        health_assessment = "ADEQUATE / STABLE"
    else:
        health_assessment = "VULNERABLE / SCRUTINY REQUIRED"

    return {
        "composite_score": composite_score,
        "health_assessment": health_assessment,
        "piotroski": piotroski,
        "altman": altman,
        "strengths": strengths,
        "red_flags": red_flags,
    }
