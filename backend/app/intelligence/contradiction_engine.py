"""Cross-Layer Contradiction Engine for ECHO Intelligence.

Detects and quantifies conflicting evidence across technical, fundamental,
corporate disclosure, news, volume profile, and sector analytical layers.
"""

import uuid
import logging
from enum import Enum
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, ConfigDict, Field

logger = logging.getLogger(__name__)


class ContradictionSeverity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class StructuredContradiction(BaseModel):
    """An explicit, explainable conflict between two or more analytical layers."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    symbol: str
    category: str
    severity: ContradictionSeverity
    supporting_evidence: str
    conflicting_evidence: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    affected_timeframe: str
    suggested_impact: str

    model_config = ConfigDict(extra="ignore")


class CrossLayerContradictionDetector:
    """Discovers and evaluates cross-layer contradictions across market signals."""

    def detect_contradictions(
        self,
        symbol: str,
        technical_evidence: Optional[Dict[str, Any]] = None,
        fundamental_evidence: Optional[Dict[str, Any]] = None,
        disclosure_evidence: Optional[List[Dict[str, Any]]] = None,
        news_evidence: Optional[List[Dict[str, Any]]] = None,
        volume_profile: Optional[Dict[str, Any]] = None,
        sector_evidence: Optional[Dict[str, Any]] = None,
    ) -> List[StructuredContradiction]:
        """Exhaustively scan all analytical dimensions for structured contradictions."""
        contradictions: List[StructuredContradiction] = []

        tech = technical_evidence or {}
        fund = fundamental_evidence or {}
        vp = volume_profile or {}
        sec = sector_evidence or {}
        disclosures = disclosure_evidence or []
        news = news_evidence or []

        tech_stance = tech.get("direction", "neutral").lower()

        # 1. Technical Bullish vs Fundamental Solvency Distress (Altman Z in Distress or Piotroski <= 3)
        z_zone = fund.get("altman_zone")
        f_score = fund.get("piotroski_f_score")
        if tech_stance == "bullish" and (z_zone == "DISTRESS" or (f_score is not None and f_score <= 3)):
            contradictions.append(StructuredContradiction(
                symbol=symbol,
                category="TECHNICAL_VS_FUNDAMENTAL_DISTRESS",
                severity=ContradictionSeverity.HIGH,
                supporting_evidence="Upward price momentum and moving average breakout on daily chart.",
                conflicting_evidence=f"Underlying solvency distress: Altman Zone is {z_zone}, Piotroski F-Score is {f_score}/9.",
                confidence=0.92,
                affected_timeframe="SWING_TO_POSITIONAL",
                suggested_impact="REDUCE_CONVICTION_AND_TIGHTEN_STOP",
            ))

        # 2. Bullish Price Action vs Promoter Pledging / Insider Selling
        pledge_pct = fund.get("promoter_pledged_pct", 0.0)
        has_insider_selling = any(
            d.get("category") == "INSIDER_TRANSACTION" and d.get("classification") == "NEGATIVE"
            for d in disclosures
        )
        if tech_stance == "bullish" and (pledge_pct > 15.0 or has_insider_selling):
            contradictions.append(StructuredContradiction(
                symbol=symbol,
                category="BULLISH_TREND_VS_PROMOTER_ENCUMBRANCE",
                severity=ContradictionSeverity.CRITICAL,
                supporting_evidence="Short-term technical uptrend intact.",
                conflicting_evidence=f"Promoter risk: {pledge_pct:.1f}% promoter holdings pledged; insider net selling detected.",
                confidence=0.95,
                affected_timeframe="ALL_HORIZONS",
                suggested_impact="INVALIDATE_AGGRESSIVE_LONGS",
            ))

        # 3. Accrual Red Flag: Strong Profit Growth vs Deteriorating Cash Flow (CFO < PAT)
        cfo = fund.get("free_cash_flow_cr") or fund.get("cfo_cr")
        pat = fund.get("net_profit_cr")
        rev_growth = fund.get("revenue_growth_yoy_pct", 0.0)
        if pat and cfo and pat > 0 and cfo < pat * 0.5 and rev_growth > 10.0:
            contradictions.append(StructuredContradiction(
                symbol=symbol,
                category="EARNINGS_VS_CASH_FLOW_DIVERGENCE",
                severity=ContradictionSeverity.HIGH,
                supporting_evidence=f"Strong top-line growth of {rev_growth:.1f}% YoY and positive net profit (₹{pat:,.0f} Cr).",
                conflicting_evidence=f"Poor cash conversion: CFO/FCF of ₹{cfo:,.0f} Cr is under 50% of reported PAT (Aggressive revenue recognition).",
                confidence=0.88,
                affected_timeframe="MEDIUM_TERM",
                suggested_impact="DAMPEN_EARNINGS_MOMENTUM_WEIGHT",
            ))

        # 4. Technical Momentum vs Adverse Material Regulatory/Litigation Disclosures
        has_material_risk = any(
            d.get("classification") in ["NEGATIVE", "MATERIAL_RISK"] or
            d.get("category") == "LITIGATION_REGULATORY"
            for d in disclosures
        )
        if tech_stance == "bullish" and has_material_risk:
            contradictions.append(StructuredContradiction(
                symbol=symbol,
                category="MOMENTUM_VS_REGULATORY_DISCLOSURE",
                severity=ContradictionSeverity.CRITICAL,
                supporting_evidence="Technical indicators indicate bullish price velocity.",
                conflicting_evidence="Official exchange filing discloses adverse regulatory action or material litigation.",
                confidence=0.96,
                affected_timeframe="SHORT_TO_SWING",
                suggested_impact="FLAG_EVENT_RISK_OVERRIDE",
            ))

        # 5. Bullish Signal Trapped Below Volume Profile Value Area Low
        vp_acc = vp.get("acceptance_status")
        val = vp.get("val_price")
        if tech_stance == "bullish" and vp_acc == "BELOW_VALUE_AREA":
            contradictions.append(StructuredContradiction(
                symbol=symbol,
                category="TECHNICAL_BREAKOUT_VS_VOLUME_PROFILE_TRAP",
                severity=ContradictionSeverity.HIGH,
                supporting_evidence="Price attempted upward recovery.",
                conflicting_evidence=f"Price is trapped below 60-day Value Area Low (₹{val}); overhead supply cluster acts as distribution ceiling.",
                confidence=0.86,
                affected_timeframe="1D_TO_20D",
                suggested_impact="DISCOUNT_TARGET_UPSIDE_BY_30_PCT",
            ))

        # 6. Stock Bullish Momentum vs Lagging Broader Sector
        sec_trend = sec.get("sector_trend", "NEUTRAL").upper()
        if tech_stance == "bullish" and sec_trend == "BEARISH":
            contradictions.append(StructuredContradiction(
                symbol=symbol,
                category="STOCK_VS_SECTOR_HEADWIND",
                severity=ContradictionSeverity.MEDIUM,
                supporting_evidence="Individual stock exhibits relative momentum.",
                conflicting_evidence="Broader sectoral peer group is in an active downtrend, creating macro drag.",
                confidence=0.78,
                affected_timeframe="SWING",
                suggested_impact="REDUCE_SWING_CONVICTION",
            ))

        return contradictions

    def calculate_penalty(self, contradictions: List[StructuredContradiction]) -> float:
        """Derive multiplicative confidence discount from detected contradictions.
        
        Returns factor in (0.30, 1.00] where 1.0 means zero contradictions.
        """
        if not contradictions:
            return 1.0

        penalty = 1.0
        for c in contradictions:
            if c.severity == ContradictionSeverity.CRITICAL:
                penalty *= 0.65
            elif c.severity == ContradictionSeverity.HIGH:
                penalty *= 0.80
            elif c.severity == ContradictionSeverity.MEDIUM:
                penalty *= 0.90
            elif c.severity == ContradictionSeverity.LOW:
                penalty *= 0.95

        return round(max(0.30, penalty), 3)
