"""Cross-Layer Intelligence Fusion Engine for ECHO Intelligence.

Combines structured evidence from Technical, News, Fundamental, Sector, Macro,
and Historical Analogue subsystems into an explainable, non-linear fused synthesis.
"""

import logging
from typing import Dict, List, Tuple, Any, Optional
from backend.app.intelligence.schemas import (
    IntelligenceEvidence,
    AnalyticalLayer,
    DirectionalStance,
)
from backend.app.intelligence.contradiction_engine import (
    CrossLayerContradictionDetector,
    StructuredContradiction,
)

logger = logging.getLogger(__name__)


class CrossLayerFusionEngine:
    """Fuses multi-layered market evidence, detects contradictions, and derives composite conviction."""

    def __init__(self):
        self.contradiction_detector = CrossLayerContradictionDetector()

    def fuse_evidence(
        self,
        evidence_list: List[IntelligenceEvidence],
        symbol: str,
        reference_price: float,
        structured_contradictions: Optional[List[StructuredContradiction]] = None,
    ) -> Dict[str, Any]:
        """Synthesize all available analytical layers into a cohesive verdict."""
        if not evidence_list:
            return {
                "overall_directional_bias": DirectionalStance.INSUFFICIENT_EVIDENCE,
                "composite_conviction": 0.0,
                "fusion_rationale": "Zero analytical evidence available for fusion.",
                "layer_contributions": {},
                "agreements": [],
                "contradictions": [],
                "invalidation_criteria": ["Insufficient market data to establish baseline"],
            }

        # 1. Tally weighted directional scores
        total_effective_weight = 0.0
        weighted_score_sum = 0.0
        layer_contributions: Dict[str, float] = {}

        bullish_layers: List[str] = []
        bearish_layers: List[str] = []
        neutral_layers: List[str] = []

        for ev in evidence_list:
            # Effective weight combines layer priority and confidence
            eff_weight = ev.weight * ev.confidence
            weighted_score_sum += ev.score * eff_weight
            total_effective_weight += eff_weight

            layer_name = ev.layer.value if hasattr(ev.layer, "value") else str(ev.layer)
            layer_contributions[layer_name] = round(ev.score * ev.confidence, 3)

            if ev.direction == DirectionalStance.BULLISH:
                bullish_layers.append(layer_name)
            elif ev.direction == DirectionalStance.BEARISH:
                bearish_layers.append(layer_name)
            else:
                neutral_layers.append(layer_name)

        fused_score = (weighted_score_sum / total_effective_weight) if total_effective_weight > 0 else 0.0
        fused_score = max(-1.0, min(1.0, fused_score))

        # 2. Detect Cross-Layer Contradictions & Agreements
        agreements: List[str] = []
        contradictions: List[str] = []

        if len(bullish_layers) >= 2:
            agreements.append(f"Bullish alignment across {', '.join(bullish_layers)} layers.")
        if len(bearish_layers) >= 2:
            agreements.append(f"Bearish alignment across {', '.join(bearish_layers)} layers.")

        # Check for direct contradictions (e.g. Technical Bullish vs Fundamental/News Bearish)
        if "technical" in bullish_layers and "fundamental" in bearish_layers:
            contradictions.append("Technical breakout conflicts with deteriorating fundamental health / high leverage.")
        if "technical" in bullish_layers and "news" in bearish_layers:
            contradictions.append("Upward price structure contradicts recent negative regulatory filings or news events.")
        if "technical" in bearish_layers and "fundamental" in bullish_layers:
            contradictions.append("Downward price momentum contrasts with robust underlying profitability and ROCE.")
        if "sector" in bearish_layers and "technical" in bullish_layers:
            contradictions.append("Stock technical strength is diverging from a lagging or declining broader sector.")

        # Ingest structured cross-layer contradictions
        if structured_contradictions:
            for sc in structured_contradictions:
                contradictions.append(f"[{sc.severity.value}] {sc.category}: {sc.conflicting_evidence}")
            contradiction_penalty = self.contradiction_detector.calculate_penalty(structured_contradictions)
        else:
            contradiction_penalty = 0.85 if contradictions else 1.0

        adjusted_score = fused_score * contradiction_penalty

        if adjusted_score >= 0.20 and len(bullish_layers) >= len(bearish_layers):
            overall_stance = DirectionalStance.BULLISH
        elif adjusted_score <= -0.20 and len(bearish_layers) >= len(bullish_layers):
            overall_stance = DirectionalStance.BEARISH
        else:
            overall_stance = DirectionalStance.NEUTRAL

        # Composite Conviction (0 to 100)
        # Accounts for score magnitude, confidence, and agreement
        agreement_ratio = (
            max(len(bullish_layers), len(bearish_layers)) / len(evidence_list)
            if evidence_list else 0.5
        )
        raw_conviction = (abs(adjusted_score) * 60.0) + (agreement_ratio * 30.0) + 10.0
        composite_conviction = round(max(5.0, min(95.0, raw_conviction)), 1)

        # 4. Formulate Transparent Invalidation Criteria
        invalidation_criteria: List[str] = []
        if overall_stance == DirectionalStance.BULLISH:
            invalidation_criteria.append("Daily close falling below 20-day SMA on above-average volume.")
            invalidation_criteria.append("Reversal in sector momentum dropping below Nifty benchmark.")
            if "news" in bearish_layers:
                invalidation_criteria.append("Material escalation of adverse news disclosures.")
        elif overall_stance == DirectionalStance.BEARISH:
            invalidation_criteria.append("Decisive reclaim of 50-day SMA with expanding trading volume.")
            invalidation_criteria.append("Positive surprise in forthcoming corporate disclosures.")
        else:
            invalidation_criteria.append("Breakout above 20-day high or breakdown below 20-day low.")

        # 5. Granular Conviction & Risk Breakdown (WP5 Criteria)
        tech_ev = next((e for e in evidence_list if e.layer == AnalyticalLayer.TECHNICAL), None)
        fund_ev = next((e for e in evidence_list if e.layer == AnalyticalLayer.FUNDAMENTAL), None)
        macro_ev = next((e for e in evidence_list if e.layer == AnalyticalLayer.MACRO), None)
        analogue_ev = next((e for e in evidence_list if e.layer == AnalyticalLayer.ANALOGUE), None)

        tech_conviction = round(max(0.0, min(100.0, abs(tech_ev.score) * 100.0 if tech_ev else 50.0)), 1)
        fund_conviction = round(max(0.0, min(100.0, (fund_ev.details.get("health_score", 50.0) if fund_ev else 50.0))), 1)
        
        # Event Risk
        has_critical_contra = bool(structured_contradictions and any(sc.severity == "CRITICAL" for sc in structured_contradictions))
        event_risk_score = 75.0 if has_critical_contra else (45.0 if contradictions else 15.0)

        # Macro Risk
        vix_val = macro_ev.details.get("india_vix", 14.5) if macro_ev else 14.5
        macro_risk_score = round(min(100.0, max(10.0, (vix_val / 30.0) * 100.0)), 1)

        # Analogue Support
        analogue_sim = analogue_ev.confidence if analogue_ev else 0.5
        analogue_support_score = round(analogue_sim * 100.0, 1)

        # Contradiction Severity Classification
        if has_critical_contra:
            max_severity = "CRITICAL"
        elif any("HIGH" in c for c in contradictions):
            max_severity = "HIGH"
        elif any("MEDIUM" in c for c in contradictions):
            max_severity = "MEDIUM"
        elif contradictions:
            max_severity = "LOW"
        else:
            max_severity = "NONE"

        # Overall Evidence Strength (Weighted Confidence)
        overall_evidence_strength = round(
            sum(e.confidence * e.weight for e in evidence_list) / max(0.1, sum(e.weight for e in evidence_list)) * 100.0,
            1
        )

        # Expected Attractiveness Score (EAS, 0-100)
        # Fuses directional conviction, technical momentum, fundamental strength, discounted by risk
        directional_component = (fused_score + 1.0) * 35.0  # 0 to 70
        quality_component = (fund_conviction / 100.0) * 20.0  # 0 to 20
        momentum_component = (tech_conviction / 100.0) * 10.0  # 0 to 10
        raw_eas = (directional_component + quality_component + momentum_component) * contradiction_penalty
        risk_discount = 1.0 - (event_risk_score / 300.0)  # Up to 33% discount for extreme event risk
        eas_final = round(max(5.0, min(95.0, raw_eas * risk_discount)), 1)

        # 6. Synthesize Explainable Rationale
        supporting_summaries = [
            f"{e.layer.value.upper()}: {e.summary}"
            for e in evidence_list
            if (overall_stance == DirectionalStance.BULLISH and e.direction == DirectionalStance.BULLISH)
            or (overall_stance == DirectionalStance.BEARISH and e.direction == DirectionalStance.BEARISH)
        ]

        if overall_stance == DirectionalStance.BULLISH:
            rationale = (
                f"Confluent bullish posture ({composite_conviction}/100 conviction, EAS {eas_final}). "
                f"Supported by {', '.join(bullish_layers)}. "
            )
            if contradictions:
                rationale += f"Caution advised due to friction: {contradictions[0]} "
        elif overall_stance == DirectionalStance.BEARISH:
            rationale = (
                f"Defensive/bearish posture ({composite_conviction}/100 conviction, EAS {eas_final}). "
                f"Downward pressure reinforced by {', '.join(bearish_layers)}. "
            )
            if contradictions:
                rationale += f"Note: {contradictions[0]} "
        else:
            rationale = (
                f"Neutral equilibrium / consolidation stance ({composite_conviction}/100 conviction, EAS {eas_final}). "
                "Evidence across technical indicators, sector flows, and fundamentals exhibits balanced forces. "
                "Capital preservation / abstention recommended until directional breakout confirms."
            )

        return {
            "overall_directional_bias": overall_stance,
            "composite_conviction": composite_conviction,
            "expected_attractiveness_score": eas_final,
            "technical_conviction": tech_conviction,
            "fundamental_conviction": fund_conviction,
            "event_risk": event_risk_score,
            "macro_risk": macro_risk_score,
            "analogue_support": analogue_support_score,
            "contradiction_severity": max_severity,
            "overall_evidence_strength": overall_evidence_strength,
            "fusion_rationale": rationale,
            "layer_contributions": layer_contributions,
            "agreements": agreements,
            "contradictions": contradictions,
            "invalidation_criteria": invalidation_criteria,
            "fused_score": round(adjusted_score, 4),
        }
