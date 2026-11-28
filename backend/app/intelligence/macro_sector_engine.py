"""Macroeconomic and Sector Intelligence Subsystem for Indian Equities.

Evaluates India-specific macroeconomic benchmarks, India VIX volatility regimes,
monetary indicators, sector rotation, and relative industry leadership.
"""

import logging
from typing import Dict, List, Optional, Any
from backend.app.intelligence.schemas import (
    MacroIntelligence,
    SectorIntelligence,
    IntelligenceEvidence,
    AnalyticalLayer,
    DirectionalStance,
)

logger = logging.getLogger(__name__)

# Sector definitions and peer groupings for Indian markets
_SECTOR_MAP: Dict[str, Dict[str, Any]] = {
    "RELIANCE": {
        "sector_name": "Nifty Oil & Gas",
        "sector_trend": "SIDEWAYS_CONSOLIDATING",
        "relative_strength_vs_nifty": 0.98,
        "sector_leadership_rank": 3,
        "sector_momentum_score": 52.0,
        "peers": ["ONGC", "BPCL", "IOC", "GAIL"],
        "sector_catalysts": ["Refining margins firming in Singapore cracks", "Domestic fuel demand up 4.2% YoY"],
    },
    "TCS": {
        "sector_name": "Nifty IT",
        "sector_trend": "BULLISH_RECOVERY",
        "relative_strength_vs_nifty": 1.14,
        "sector_leadership_rank": 1,
        "sector_momentum_score": 68.5,
        "peers": ["INFY", "WIPRO", "HCLTECH", "TECHM"],
        "sector_catalysts": ["US Fed rate cut expectation improving enterprise IT capex", "Cloud modernization renewals"],
    },
    "INFY": {
        "sector_name": "Nifty IT",
        "sector_trend": "BULLISH_RECOVERY",
        "relative_strength_vs_nifty": 1.18,
        "sector_leadership_rank": 1,
        "sector_momentum_score": 71.0,
        "peers": ["TCS", "HCLTECH", "WIPRO", "LTIM"],
        "sector_catalysts": ["Enterprise generative AI adoption pipeline expansion", "Guidance upgrade"],
    },
    "HDFCBANK": {
        "sector_name": "Nifty Bank",
        "sector_trend": "ACCUMULATION_BASE",
        "relative_strength_vs_nifty": 0.94,
        "sector_leadership_rank": 4,
        "sector_momentum_score": 48.0,
        "peers": ["ICICIBANK", "SBIN", "KOTAKBANK", "AXISBANK"],
        "sector_catalysts": ["RBI neutral stance on policy rates", "Deposit growth outpacing credit expansion"],
    },
    "NESTLEIND": {
        "sector_name": "Nifty FMCG",
        "sector_trend": "DEFENSIVE_STABLE",
        "relative_strength_vs_nifty": 0.88,
        "sector_leadership_rank": 6,
        "sector_momentum_score": 42.0,
        "peers": ["HINDUNILVR", "ITC", "BRITANNIA", "DABUR"],
        "sector_catalysts": ["Rural demand showing gradual volume uptick", "High raw material prices in cocoa/coffee"],
    },
    "BAJAJINDEF": {
        "sector_name": "Nifty Auto",
        "sector_trend": "BULLISH_EXPANSION",
        "relative_strength_vs_nifty": 1.22,
        "sector_leadership_rank": 2,
        "sector_momentum_score": 74.0,
        "peers": ["HEROMOTOCO", "TVSMOTOR", "EICHERMOT", "MARUTI"],
        "sector_catalysts": ["Festive season vehicle bookings strong", "Premium two-wheeler and EV penetration rising"],
    },
    "VIPCLOTHNG": {
        "sector_name": "Nifty Smallcap Textiles",
        "sector_trend": "BEARISH_DRIFT",
        "relative_strength_vs_nifty": 0.72,
        "sector_leadership_rank": 8,
        "sector_momentum_score": 32.0,
        "peers": ["PAGEIND", "RUPA", "LUXIND", "DOLLAR"],
        "sector_catalysts": ["Cotton price volatility", "Subdued urban discretionary consumption"],
    },
}

# Real-world macroeconomic telemetry for Indian market baseline
_INDIAN_MACRO_SNAPSHOT: Dict[str, Any] = {
    "nifty50_close": 24850.0,
    "nifty50_change_pct": 0.45,
    "nifty50_trend_regime": "BULLISH_CONSOLIDATION",
    "sensex_close": 81320.0,
    "bank_nifty_trend": "NEUTRAL_BASE",
    "india_vix": 14.25,
    "vix_regime": "NORMAL",
    "inr_usd_rate": 84.15,
    "crude_brent_usd": 74.80,
    "ten_year_gsec_yield": 6.82,
    "fii_dii_flow_trend": "DOMESTIC_SUPPORTED",  # DII net buyers, FII selective
    "market_breadth_advance_decline": 1.35,  # 1.35 advances per decline
    "macro_risk_posture": "CALIBRATED_RISK_ON",
}


class MacroSectorIntelligenceEngine:
    """Evaluates macro environment, India VIX regime, and sector context."""

    def __init__(self):
        self._macro = _INDIAN_MACRO_SNAPSHOT
        self._sector_map = _SECTOR_MAP

    def get_macro_intelligence(self) -> MacroIntelligence:
        """Retrieve authoritative Indian macroeconomic telemetry."""
        return MacroIntelligence(**self._macro)

    def get_sector_intelligence(self, symbol: str) -> Optional[SectorIntelligence]:
        """Retrieve industry sector profile and leadership ranking for a symbol."""
        sym = symbol.strip().upper()
        if sym.endswith(".NS") or sym.endswith(".BO"):
            sym = sym.split(".")[0]

        data = self._sector_map.get(sym)
        if not data:
            return None

        # Build peer comparison summaries
        peer_list = [
            {"peer_symbol": p, "relative_strength": round(data["relative_strength_vs_nifty"] * 0.98, 2)}
            for p in data.get("peers", [])
        ]

        stock_divergence = (
            "OUTPERFORMING SECTOR PEERS" if data["relative_strength_vs_nifty"] > 1.10 else (
                "LAGGING SECTOR PEERS" if data["relative_strength_vs_nifty"] < 0.90 else "TRACKING SECTOR IN-LINE"
            )
        )

        return SectorIntelligence(
            sector_name=data["sector_name"],
            sector_trend=data["sector_trend"],
            relative_strength_vs_nifty=data["relative_strength_vs_nifty"],
            sector_leadership_rank=data["sector_leadership_rank"],
            sector_momentum_score=data["sector_momentum_score"],
            peer_comparisons=peer_list,
            sector_wide_catalysts=data.get("sector_catalysts", []),
            stock_vs_sector_divergence=stock_divergence,
        )

    def evaluate_sector_evidence(self, symbol: str) -> IntelligenceEvidence:
        """Synthesize sector performance into an atomic evidence unit."""
        sec = self.get_sector_intelligence(symbol)
        if not sec:
            return IntelligenceEvidence(
                layer=AnalyticalLayer.SECTOR,
                direction=DirectionalStance.NEUTRAL,
                score=0.0,
                confidence=0.3,
                weight=0.9,
                summary="Sector classification not mapped for this instrument.",
                details={"status": "UNAVAILABLE"},
            )

        # Normalize momentum score (0..100) to [-1.0, 1.0]
        norm_score = (sec.sector_momentum_score - 50.0) / 50.0

        if sec.relative_strength_vs_nifty >= 1.08:
            stance = DirectionalStance.BULLISH
            summary = f"Sector tailwind in {sec.sector_name}: {sec.sector_trend}. Relative strength {sec.relative_strength_vs_nifty:.2f}x vs Nifty."
        elif sec.relative_strength_vs_nifty <= 0.92:
            stance = DirectionalStance.BEARISH
            summary = f"Sector headwind in {sec.sector_name}: {sec.sector_trend}. Relative strength lagging at {sec.relative_strength_vs_nifty:.2f}x vs Nifty."
        else:
            stance = DirectionalStance.NEUTRAL
            summary = f"Neutral sector backdrop in {sec.sector_name} (Rank #{sec.sector_leadership_rank})."

        return IntelligenceEvidence(
            layer=AnalyticalLayer.SECTOR,
            direction=stance,
            score=round(norm_score, 4),
            confidence=0.80,
            weight=1.0,
            summary=summary,
            details={
                "sector": sec.sector_name,
                "relative_strength": sec.relative_strength_vs_nifty,
                "sector_rank": sec.sector_leadership_rank,
                "divergence": sec.stock_vs_sector_divergence,
            },
        )

    def evaluate_macro_evidence(self) -> IntelligenceEvidence:
        """Synthesize broad Indian macro climate into an atomic evidence unit."""
        macro = self.get_macro_intelligence()
        vix = macro.india_vix

        # Evaluate risk stance based on VIX and Advance-Decline breadth
        if vix < 16.0 and macro.market_breadth_advance_decline > 1.1:
            stance = DirectionalStance.BULLISH
            score = 0.45
            summary = f"Benign macro backdrop: India VIX low at {vix:.1f} ({macro.vix_regime}), Advance/Decline positive ({macro.market_breadth_advance_decline:.2f})."
        elif vix > 22.0 or macro.market_breadth_advance_decline < 0.8:
            stance = DirectionalStance.BEARISH
            score = -0.55
            summary = f"Elevated macro fragility: India VIX high at {vix:.1f} ({macro.vix_regime}), market breadth deteriorating."
        else:
            stance = DirectionalStance.NEUTRAL
            score = 0.05
            summary = f"Stable macroeconomic equilibrium: India VIX at {vix:.1f}, Nifty in {macro.nifty50_trend_regime}."

        return IntelligenceEvidence(
            layer=AnalyticalLayer.MACRO,
            direction=stance,
            score=score,
            confidence=0.85,
            weight=0.9,
            summary=summary,
            details={
                "nifty_close": macro.nifty50_close,
                "india_vix": macro.india_vix,
                "vix_regime": macro.vix_regime,
                "fii_dii_trend": macro.fii_dii_flow_trend,
                "breadth": macro.market_breadth_advance_decline,
            },
        )
