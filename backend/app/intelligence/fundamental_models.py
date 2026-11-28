"""Piotroski F-Score, Altman Z-Score, and Fundamental Intelligence Fusion for Indian Equities.

Implements all 9 Piotroski criteria, sector-specific Altman models (Z and Z''),
and composite fundamental health scoring under point-in-time constraints.
"""

import logging
from typing import Dict, Any, Optional, List

logger = logging.getLogger(__name__)


def compute_piotroski_f_score(financials: Dict[str, Any]) -> Dict[str, Any]:
    """Calculate the standard 9-point Piotroski F-Score using authentic financial statements.
    
    Strict standards enforced (no heuristic substitutions):
    Profitability:
      1. Positive ROA: Net Income / Total Assets > 0 (or reported roa_pct > 0). No ROE * 0.70 multiplier.
      2. Positive CFO: Cash Flow from Operations > 0. Never substitute Free Cash Flow.
      3. Delta ROA: Current ROA > Prior ROA. Both periods must be reported.
      4. Accrual Quality: CFO > Net Income.
      
    Leverage, Liquidity, and Source of Funds:
      5. Delta Leverage: Current Debt/Equity < Prior Debt/Equity. Both periods must be reported; no self-comparison.
      6. Delta Current Ratio: Current Ratio > Prior Current Ratio. Both periods must be reported.
      7. No Equity Dilution: Shares Outstanding Current <= Prior (or shares_diluted_yoy is False). No promoter holding proxy.
      
    Operating Efficiency:
      8. Delta Gross Margin: Gross Margin Current > Prior. Never substitute EBITDA margin.
      9. Delta Asset Turnover: Asset Turnover Current > Prior (Revenue / Total Assets). Never substitute revenue growth.
      
    Rule: Standard F-Score is ONLY produced when all 9 components are evaluable with genuine data.
    When incomplete, score=None and status="INSUFFICIENT_DATA".
    """
    components: Dict[str, Dict[str, Any]] = {}
    score = 0
    available_tests = 0

    net_profit = financials.get("net_profit_cr")
    total_assets = financials.get("total_assets_cr")
    net_profit_prior = financials.get("net_profit_prior_cr")
    total_assets_prior = financials.get("total_assets_prior_cr")

    # 1. Positive ROA (Net Income / Total Assets > 0)
    roa = financials.get("roa_pct")
    if roa is None and net_profit is not None and total_assets is not None and total_assets > 0:
        roa = (net_profit / total_assets) * 100.0

    if roa is not None:
        passed = roa > 0.0
        score += 1 if passed else 0
        available_tests += 1
        components["positive_roa"] = {"passed": passed, "status": "AVAILABLE", "value": f"{roa:.2f}%", "benchmark": "> 0.0%"}
    else:
        components["positive_roa"] = {"passed": False, "status": "UNAVAILABLE", "value": "MISSING_INPUT", "benchmark": "> 0.0%"}

    # 2. Positive Operating Cash Flow (CFO > 0) - Never substitute FCF
    cfo = financials.get("cfo_cr")
    if cfo is not None:
        passed = cfo > 0.0
        score += 1 if passed else 0
        available_tests += 1
        components["positive_cfo"] = {"passed": passed, "status": "AVAILABLE", "value": f"₹{cfo:,.0f} Cr", "benchmark": "> 0.0"}
    else:
        components["positive_cfo"] = {"passed": False, "status": "UNAVAILABLE", "value": "MISSING_INPUT", "benchmark": "> 0.0 (CFO)"}

    # 3. Improvement in ROA (Delta ROA > 0) - Both periods required
    roa_prior = financials.get("roa_prior_pct")
    if roa_prior is None and net_profit_prior is not None and total_assets_prior is not None and total_assets_prior > 0:
        roa_prior = (net_profit_prior / total_assets_prior) * 100.0

    if roa is not None and roa_prior is not None:
        passed = roa > roa_prior
        score += 1 if passed else 0
        available_tests += 1
        components["improving_roa"] = {"passed": passed, "status": "AVAILABLE", "value": f"Δ {roa - roa_prior:+.2f}%", "benchmark": "> Prior"}
    else:
        components["improving_roa"] = {"passed": False, "status": "UNAVAILABLE", "value": "MISSING_INPUT", "benchmark": "> Prior Period"}

    # 4. Cash Flow Quality (Accrual Test: CFO > Net Profit)
    if cfo is not None and net_profit is not None:
        passed = cfo > net_profit
        score += 1 if passed else 0
        available_tests += 1
        components["cfo_exceeds_net_income"] = {"passed": passed, "status": "AVAILABLE", "value": f"CFO ₹{cfo:,.0f} Cr vs PAT ₹{net_profit:,.0f} Cr", "benchmark": "CFO > PAT"}
    else:
        components["cfo_exceeds_net_income"] = {"passed": False, "status": "UNAVAILABLE", "value": "MISSING_INPUT", "benchmark": "CFO > PAT"}

    # 5. Reduction in Leverage (Current Debt/Equity < Prior Debt/Equity) - Strictly require prior
    de = financials.get("debt_to_equity") if financials.get("debt_to_equity") is not None else financials.get("long_term_debt_to_equity")
    de_prior = financials.get("debt_to_equity_prior") if financials.get("debt_to_equity_prior") is not None else financials.get("long_term_debt_to_equity_prior")
    if de is not None and de_prior is not None:
        passed = de <= de_prior
        score += 1 if passed else 0
        available_tests += 1
        components["lower_leverage"] = {"passed": passed, "status": "AVAILABLE", "value": f"{de:.2f} vs {de_prior:.2f}", "benchmark": "<= Prior"}
    else:
        components["lower_leverage"] = {"passed": False, "status": "UNAVAILABLE", "value": "MISSING_INPUT", "benchmark": "<= Prior Period"}

    # 6. Improvement in Current Ratio - Strictly require prior
    cr = financials.get("current_ratio")
    cr_prior = financials.get("current_ratio_prior")
    if cr is not None and cr_prior is not None:
        passed = cr >= cr_prior
        score += 1 if passed else 0
        available_tests += 1
        components["improving_liquidity"] = {"passed": passed, "status": "AVAILABLE", "value": f"{cr:.2f} vs {cr_prior:.2f}", "benchmark": f">= {cr_prior:.2f}"}
    else:
        components["improving_liquidity"] = {"passed": False, "status": "UNAVAILABLE", "value": "MISSING_INPUT", "benchmark": ">= Prior"}

    # 7. No New Equity Dilution - Requires genuine dilution data, never promoter holding proxy
    shares_diluted = financials.get("shares_diluted_yoy")
    shares_curr = financials.get("shares_outstanding_cr") or financials.get("shares_outstanding")
    shares_prior = financials.get("shares_outstanding_prior_cr") or financials.get("shares_outstanding_prior")
    if shares_diluted is not None:
        passed = not shares_diluted
        score += 1 if passed else 0
        available_tests += 1
        components["no_dilution"] = {"passed": passed, "status": "AVAILABLE", "value": "No Equity Issuance" if passed else "Dilution Detected", "benchmark": "No Dilution"}
    elif shares_curr is not None and shares_prior is not None:
        passed = shares_curr <= shares_prior
        score += 1 if passed else 0
        available_tests += 1
        components["no_dilution"] = {"passed": passed, "status": "AVAILABLE", "value": f"{shares_curr:.2f} vs {shares_prior:.2f}", "benchmark": "<= Prior"}
    else:
        components["no_dilution"] = {"passed": False, "status": "UNAVAILABLE", "value": "MISSING_INPUT", "benchmark": "No Dilution"}

    # 8. Improvement in Gross Margin - Never substitute EBITDA margin
    gm = financials.get("gross_margin_pct")
    gm_prior = financials.get("gross_margin_prior_pct")
    if gm is None:
        cogs = financials.get("cogs_cr")
        rev = financials.get("revenue_cr")
        if cogs is not None and rev is not None and rev > 0:
            gm = ((rev - cogs) / rev) * 100.0
    if gm_prior is None:
        cogs_prior = financials.get("cogs_prior_cr")
        rev_prior = financials.get("revenue_prior_cr")
        if cogs_prior is not None and rev_prior is not None and rev_prior > 0:
            gm_prior = ((rev_prior - cogs_prior) / rev_prior) * 100.0

    if gm is not None and gm_prior is not None:
        passed = gm >= gm_prior
        score += 1 if passed else 0
        available_tests += 1
        components["improving_margin"] = {"passed": passed, "status": "AVAILABLE", "value": f"{gm:.2f}% vs {gm_prior:.2f}%", "benchmark": f">= {gm_prior:.2f}%"}
    else:
        components["improving_margin"] = {"passed": False, "status": "UNAVAILABLE", "value": "MISSING_INPUT", "benchmark": ">= Prior Gross Margin"}

    # 9. Improvement in Asset Turnover - (Revenue / Total Assets), never revenue growth
    at = financials.get("asset_turnover")
    at_prior = financials.get("asset_turnover_prior")
    if at is None:
        rev = financials.get("revenue_cr")
        if rev is not None and total_assets is not None and total_assets > 0:
            at = rev / total_assets
    if at_prior is None:
        rev_prior = financials.get("revenue_prior_cr")
        if rev_prior is not None and total_assets_prior is not None and total_assets_prior > 0:
            at_prior = rev_prior / total_assets_prior

    if at is not None and at_prior is not None:
        passed = at >= at_prior
        score += 1 if passed else 0
        available_tests += 1
        components["improving_asset_turnover"] = {"passed": passed, "status": "AVAILABLE", "value": f"{at:.2f}x vs {at_prior:.2f}x", "benchmark": ">= Prior Turnover"}
    else:
        components["improving_asset_turnover"] = {"passed": False, "status": "UNAVAILABLE", "value": "MISSING_INPUT", "benchmark": ">= Prior Turnover"}

    missing_keys = [k for k, v in components.items() if v["status"] == "UNAVAILABLE"]

    # Strict rule: Standard F-Score is ONLY generated when all 9 signals are evaluable
    if available_tests < 9:
        return {
            "status": "INSUFFICIENT_DATA",
            "model_version": "Piotroski_F_Score_v3.0_StrictStandard",
            "score": None,
            "max_score": 9,
            "available_tests": available_tests,
            "missing_components": missing_keys,
            "interpretation": f"INSUFFICIENT_DATA: Only {available_tests} of 9 standard Piotroski criteria have required source metrics (9 required for standard F-Score).",
            "components": components,
        }

    interpretation = "STRONG_QUALITY (7-9)" if score >= 7 else ("MODERATE_QUALITY (4-6)" if score >= 4 else "WEAK_QUALITY (0-3)")

    return {
        "status": "VALID_COMPLETE",
        "model_version": "Piotroski_F_Score_v3.0_StrictStandard",
        "score": score,
        "max_score": 9,
        "available_tests": 9,
        "missing_components": [],
        "interpretation": interpretation,
        "components": components,
    }


def compute_altman_z_score(financials: Dict[str, Any], sector: str) -> Dict[str, Any]:
    """Calculate the appropriate Altman Z-Score model based on industry classification.
    
    Strict standards enforced:
    - Banks & Financial Institutions: NOT_APPLICABLE (Standard financial convention due to regulated capital structures).
    - Actual EBIT must be provided (never substitute EBITDA).
    - Actual Total Liabilities must be provided (never substitute total debt or fabricate as 35% of assets).
    - Working Capital must be provided or derived strictly from reported Current Assets - Current Liabilities.
    - If required inputs are missing, returns status="INSUFFICIENT_DATA", score=None, zone="UNAVAILABLE".
    
    Models:
    - Manufacturing: Original Altman Z-Score (1968):
        Z = 1.2*X1 + 1.4*X2 + 3.3*X3 + 0.6*X4 + 0.999*X5
        Safe: > 2.99, Grey: [1.81, 2.99], Distress: < 1.81
    - Non-Manufacturing / Service / Emerging Market: Altman Z''-Score (1993):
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
    
    # Working capital: require explicit working capital or derive strictly from CA - CL
    working_capital = financials.get("working_capital_cr")
    if working_capital is None:
        ca = financials.get("current_assets_cr")
        cl = financials.get("current_liabilities_cr")
        if ca is not None and cl is not None:
            working_capital = ca - cl

    retained_earnings = financials.get("retained_earnings_cr")
    # Strict EBIT: require actual ebit_cr or operating_profit_cr. Never substitute EBITDA.
    ebit = financials.get("ebit_cr") or financials.get("operating_profit_cr")
    market_cap = financials.get("market_cap_cr")
    revenue = financials.get("revenue_cr")
    # Strict Total Liabilities: require actual total liabilities. Never substitute debt or 35% assumption.
    total_liabilities = financials.get("total_liabilities_cr")

    # Determine Model: Manufacturing vs Non-Manufacturing
    is_mfg = any(k in sec_lower for k in ["manufacturing", "energy", "auto", "industrial", "chemical", "metal", "cement", "textile"])
    model_name = "ORIGINAL_ALTMAN_Z_MANUFACTURING" if is_mfg else "ALTMAN_Z_DOUBLE_PRIME_EMERGING_SERVICE"

    missing = []
    if total_assets is None or total_assets <= 0:
        missing.append("total_assets_cr")
    if working_capital is None:
        missing.append("working_capital_cr")
    if retained_earnings is None:
        missing.append("retained_earnings_cr")
    if ebit is None:
        missing.append("ebit_cr")
    if market_cap is None:
        missing.append("market_cap_cr")
    if total_liabilities is None or total_liabilities <= 0:
        missing.append("total_liabilities_cr")
    if is_mfg and (revenue is None or revenue <= 0):
        missing.append("revenue_cr")

    # If key balance sheet components are missing, return INSUFFICIENT_DATA
    if missing:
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
    x4 = market_cap / total_liabilities
    x5 = (revenue / total_assets) if is_mfg else 0.0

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
            "x1_working_capital_to_assets": round(x1, 4),
            "x2_retained_earnings_to_assets": round(x2, 4),
            "x3_ebit_to_assets": round(x3, 4),
            "x4_market_equity_to_liabilities": round(x4, 4),
            "x5_sales_to_assets": round(x5, 4) if is_mfg else None,
        },
    }


def fuse_fundamental_intelligence(
    financials: Dict[str, Any],
    symbol: str,
    sector: str,
) -> Dict[str, Any]:
    """Combine base financial metrics, Piotroski F-Score, and Altman Z-Score into an explainable assessment.
    
    Strict standards enforced:
    - Minimum coverage threshold: requires at least 2 evaluable financial pillars.
    - If minimum coverage is not met, composite_score=None and health_assessment='INSUFFICIENT_DATA_FOR_ASSESSMENT'.
    - No default neutral 50 score is ever manufactured.
    """
    piotroski = compute_piotroski_f_score(financials)
    altman = compute_altman_z_score(financials, sector)

    # Core scores
    f_score = piotroski["score"]
    z_score = altman.get("score")
    z_zone = altman.get("zone")

    strengths: List[str] = []
    red_flags: List[str] = []

    # Check evaluable pillars
    evaluable_pillars = 0
    if f_score is not None:
        evaluable_pillars += 1
    if z_score is not None or z_zone == "NOT_APPLICABLE":
        evaluable_pillars += 1
    de = financials.get("debt_to_equity")
    if de is not None:
        evaluable_pillars += 1
    roce = financials.get("roce_pct")
    roe = financials.get("roe_pct")
    if roce is not None or roe is not None:
        evaluable_pillars += 1

    # Strict coverage threshold: minimum 2 evaluable pillars
    if evaluable_pillars < 2:
        return {
            "composite_score": None,
            "health_assessment": "INSUFFICIENT_DATA_FOR_ASSESSMENT",
            "evaluable_pillars": evaluable_pillars,
            "coverage_reason": "Minimum data coverage threshold not met: requires at least 2 evaluable financial pillars.",
            "piotroski": piotroski,
            "altman": altman,
            "strengths": strengths,
            "red_flags": red_flags,
        }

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

    # Solvency & Leverage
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
    if roce is not None:
        if roce >= 20.0:
            strengths.append(f"Superior capital efficiency: ROCE of {roce:.1f}%.")
        elif roce < 10.0 and "bank" not in sector.lower():
            red_flags.append(f"Depressed capital returns: ROCE only {roce:.1f}%.")

    # Weighted composite score over actually available components (no manufactured defaults)
    weighted_sum = 0.0
    total_weight = 0.0

    # 1. Piotroski Pillar (Weight 0.35)
    if f_score is not None:
        f_val = (f_score / 9.0) * 100.0
        weighted_sum += f_val * 0.35
        total_weight += 0.35

    # 2. Altman Solvency Pillar (Weight 0.30)
    if z_zone in ("SAFE", "GREY", "DISTRESS"):
        z_val = 90.0 if z_zone == "SAFE" else (55.0 if z_zone == "GREY" else 20.0)
        weighted_sum += z_val * 0.30
        total_weight += 0.30
    elif z_zone == "NOT_APPLICABLE":  # Bank capital adequacy proxy
        bank_val = 80.0 if (roe is not None and roe > 14.0) else 60.0
        weighted_sum += bank_val * 0.30
        total_weight += 0.30

    # 3. Leverage / Debt Pillar (Weight 0.15)
    if de is not None and "bank" not in sector.lower():
        de_val = 95.0 if de == 0.0 else (80.0 if de <= 0.5 else (60.0 if de <= 1.0 else 30.0))
        weighted_sum += de_val * 0.15
        total_weight += 0.15

    # 4. Capital Efficiency & Growth Pillar (Weight 0.20)
    eff_scores = []
    if roce is not None:
        eff_scores.append(90.0 if roce >= 25.0 else (75.0 if roce >= 15.0 else (55.0 if roce >= 10.0 else 30.0)))
    rev_growth = financials.get("revenue_growth_yoy_pct")
    if rev_growth is not None:
        eff_scores.append(85.0 if rev_growth > 12.0 else (70.0 if rev_growth > 5.0 else 45.0))
    if eff_scores:
        avg_eff = sum(eff_scores) / len(eff_scores)
        weighted_sum += avg_eff * 0.20
        total_weight += 0.20

    if total_weight > 0.0:
        base_score = weighted_sum / total_weight
        if pledge is not None and pledge > 10.0:
            base_score -= 15.0
        composite_score = max(5.0, min(95.0, round(base_score, 1)))
    else:
        composite_score = None

    if composite_score is not None:
        if composite_score >= 75.0:
            health_assessment = "ROBUST / INSTITUTIONAL QUALITY"
        elif composite_score >= 55.0:
            health_assessment = "ADEQUATE / STABLE"
        else:
            health_assessment = "VULNERABLE / SCRUTINY REQUIRED"
    else:
        health_assessment = "INSUFFICIENT_DATA_FOR_ASSESSMENT"

    return {
        "composite_score": composite_score,
        "health_assessment": health_assessment,
        "evaluable_pillars": evaluable_pillars,
        "piotroski": piotroski,
        "altman": altman,
        "strengths": strengths,
        "red_flags": red_flags,
    }
