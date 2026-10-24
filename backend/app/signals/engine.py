"""Versioned Deterministic Market Signal Engine for ECHO Intelligence."""

import logging
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
import numpy as np
import pandas as pd

from backend.app.signals.schemas import (
    SignalDirection,
    EvidenceComponent,
    SignalPayload,
)

logger = logging.getLogger(__name__)

RULE_VERSION = "v1.0.0"


class DeterministicSignalEngine:
    """Evaluates multi-factor market state and historical analogue evidence to generate
    deterministic, explainable signals without heuristic probability fabrication.
    """

    def __init__(self, rule_version: str = RULE_VERSION):
        self.rule_version = rule_version

    def evaluate(
        self,
        instrument_id: int,
        symbol: str,
        exchange_code: str,
        timeframe: str,
        df: pd.DataFrame,
        features_df: pd.DataFrame,
        data_source: str = "Yahoo Finance",
        data_freshness: str = "delayed_15m",
        analogue_forecast: Optional[Dict[str, Any]] = None,
    ) -> SignalPayload:
        """Run deterministic multi-factor signal synthesis."""
        now_utc = datetime.now(timezone.utc)
        signal_id = f"sig-{instrument_id}-{now_utc.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}"

        # 1. Gate: Quality and Historical Depth
        min_required = 50
        if df is None or len(df) < min_required or features_df is None or len(features_df) < min_required:
            return SignalPayload(
                signal_id=signal_id,
                instrument_id=instrument_id,
                symbol=symbol,
                exchange_code=exchange_code,
                timeframe=timeframe,
                generation_timestamp=now_utc,
                direction=SignalDirection.INSUFFICIENT_EVIDENCE,
                rule_version=self.rule_version,
                data_source=data_source,
                data_freshness=data_freshness,
                rationale=(
                    f"Insufficient historical data: {len(df) if df is not None else 0} bars available, "
                    f"minimum {min_required} required for reliable moving average and volatility feature estimation."
                ),
                evidence_components=[],
                analogue_summary=None,
                invalidation_conditions="N/A: Historical depth prerequisite not satisfied.",
                expiry_bars=0,
                risk_assumptions={"fee_bps": 10, "slippage_bps": 5},
            )

        last_idx = len(df) - 1
        last_row = df.iloc[last_idx]
        feat_row = features_df.iloc[last_idx]

        close = float(last_row["close"])
        timestamp = df["timestamp"].iloc[last_idx].to_pydatetime()

        # 2. Evidence: Trend
        dist_sma20 = feat_row.get("dist_sma20")
        dist_sma50 = feat_row.get("dist_sma50")
        sma_ribbon = feat_row.get("sma_ribbon_20_50")

        trend_score = 0.0
        trend_notes = []
        if pd.notna(dist_sma20) and pd.notna(dist_sma50):
            dist_20_val = float(dist_sma20)
            dist_50_val = float(dist_sma50)
            if dist_20_val > 0 and dist_50_val > 0:
                trend_score = 1.0 if dist_20_val > dist_50_val else 0.6
                trend_notes.append(f"Price above SMA20 (+{dist_20_val*100:.1f}%) and SMA50 (+{dist_50_val*100:.1f}%)")
            elif dist_20_val < 0 and dist_50_val < 0:
                trend_score = -1.0 if dist_20_val < dist_50_val else -0.6
                trend_notes.append(f"Price below SMA20 ({dist_20_val*100:.1f}%) and SMA50 ({dist_50_val*100:.1f}%)")
            else:
                trend_score = 0.0
                trend_notes.append(f"Mixed trend: Price between SMA20 ({dist_20_val*100:.1f}%) and SMA50 ({dist_50_val*100:.1f}%)")
        else:
            trend_notes.append("Moving average indicators unavailable.")

        trend_comp = EvidenceComponent(
            category="Trend Structure",
            score=round(trend_score, 2),
            assessment="Bullish Alignment" if trend_score > 0.4 else ("Bearish Alignment" if trend_score < -0.4 else "Neutral / Mixed"),
            details={
                "dist_sma20": round(float(dist_sma20), 4) if pd.notna(dist_sma20) else None,
                "dist_sma50": round(float(dist_sma50), 4) if pd.notna(dist_sma50) else None,
                "notes": "; ".join(trend_notes),
            },
        )

        # 3. Evidence: Momentum
        r1 = float(feat_row.get("ret_1", 0.0)) if pd.notna(feat_row.get("ret_1")) else 0.0
        r3 = float(feat_row.get("ret_3", 0.0)) if pd.notna(feat_row.get("ret_3")) else 0.0
        r5 = float(feat_row.get("ret_5", 0.0)) if pd.notna(feat_row.get("ret_5")) else 0.0
        r10 = float(feat_row.get("ret_10", 0.0)) if pd.notna(feat_row.get("ret_10")) else 0.0

        mom_score = 0.0
        if r1 > 0 and r3 > 0 and r5 > 0:
            mom_score = 1.0 if r10 > 0 else 0.7
        elif r1 < 0 and r3 < 0 and r5 < 0:
            mom_score = -1.0 if r10 < 0 else -0.7
        else:
            mom_score = np.clip((r1 * 2 + r3 * 1.5 + r5) * 10, -1.0, 1.0)

        mom_comp = EvidenceComponent(
            category="Momentum",
            score=round(float(mom_score), 2),
            assessment="Positive Multi-Bar Momentum" if mom_score > 0.3 else ("Negative Multi-Bar Momentum" if mom_score < -0.3 else "Neutral Momentum"),
            details={"ret_1": round(r1, 4), "ret_3": round(r3, 4), "ret_5": round(r5, 4), "ret_10": round(r10, 4)},
        )

        # 4. Evidence: Relative Volume & Surprise
        rel_vol = float(feat_row.get("rel_volume", 1.0)) if pd.notna(feat_row.get("rel_volume")) else 1.0
        vol_surprise = float(feat_row.get("volume_surprise", 0.0)) if pd.notna(feat_row.get("volume_surprise")) else 0.0

        vol_score = 0.0
        if rel_vol > 1.3 or vol_surprise > 1.0:
            # Volume confirms current price momentum
            vol_score = 0.8 if r1 >= 0 else -0.8
            vol_assessment = "Elevated Volume Confirmation"
        elif rel_vol < 0.7:
            vol_score = 0.0
            vol_assessment = "Low Volume / Institutional Indecision"
        else:
            vol_score = 0.2 if r1 >= 0 else -0.2
            vol_assessment = "Normal Baseline Volume"

        vol_comp = EvidenceComponent(
            category="Volume Profile",
            score=round(vol_score, 2),
            assessment=vol_assessment,
            details={"rel_volume": round(rel_vol, 2), "volume_surprise": round(vol_surprise, 2)},
        )

        # 5. Evidence: Volatility & ATR Movement
        volatility = float(feat_row.get("volatility", 0.0)) if pd.notna(feat_row.get("volatility")) else 0.0
        atr = float(feat_row.get("atr", 0.0)) if pd.notna(feat_row.get("atr")) else 0.0
        atr_norm_range = float(feat_row.get("atr_norm_range", 1.0)) if pd.notna(feat_row.get("atr_norm_range")) else 1.0

        vol_comp_regime = EvidenceComponent(
            category="Volatility Regime",
            score=0.0,  # Volatility acts as a sizing/risk governor rather than pure directional push
            assessment="Normal Volatility" if 0.7 <= atr_norm_range <= 1.5 else ("Range Expansion" if atr_norm_range > 1.5 else "Volatility Compression"),
            details={"volatility_20": round(volatility, 4), "atr": round(atr, 2), "atr_norm_range": round(atr_norm_range, 2)},
        )

        # 6. Evidence: Historical Analogue Confluence
        analogue_score = 0.0
        analogue_assessment = "No Historical Analogues Evaluated"
        analogue_summary_dict = None

        if analogue_forecast and "horizons" in analogue_forecast:
            h5 = analogue_forecast["horizons"].get("5")
            if h5 and h5.get("sample_size", 0) >= 3:
                pos_frac = h5.get("positive_outcome_fraction", 0.5)
                med_ret = h5.get("median_return", 0.0)
                analogue_summary_dict = {
                    "sample_size": h5["sample_size"],
                    "positive_outcome_fraction": pos_frac,
                    "median_return_5": med_ret,
                    "wilson_ci": h5.get("positive_outcome_ci_95"),
                }

                if pos_frac >= 0.65 and med_ret > 0:
                    analogue_score = 1.0
                    analogue_assessment = f"Strong Analogue Support: {pos_frac*100:.0f}% Historical Win Rate (N={h5['sample_size']})"
                elif pos_frac <= 0.35 and med_ret < 0:
                    analogue_score = -1.0
                    analogue_assessment = f"Bearish Analogue Pattern: Only {pos_frac*100:.0f}% Historical Win Rate (N={h5['sample_size']})"
                else:
                    analogue_score = 0.0
                    analogue_assessment = f"Balanced Historical Outcomes: {pos_frac*100:.0f}% Positive Fraction (N={h5['sample_size']})"
            else:
                analogue_assessment = "Insufficient Analogue Sample Size (< 3 Independent Matches)"

        analogue_comp = EvidenceComponent(
            category="Historical Analogue Evidence",
            score=round(analogue_score, 2),
            assessment=analogue_assessment,
            details=analogue_summary_dict or {},
        )

        # 7. Confluence Synthesis
        # Weighted combination: Trend (1.5), Momentum (1.2), Volume (1.0), Analogue (1.5)
        total_weight = 1.5 + 1.2 + 1.0 + 1.5
        aggregate_confluence = (
            trend_score * 1.5 +
            mom_score * 1.2 +
            vol_score * 1.0 +
            analogue_score * 1.5
        ) / total_weight

        # Guardrails: Never force directional signal if trend and momentum conflict or analogue is opposite
        is_conflicting = (trend_score > 0.4 and mom_score < -0.4) or (trend_score < -0.4 and mom_score > 0.4)
        if analogue_score != 0.0:
            if (trend_score > 0 and analogue_score < -0.5) or (trend_score < 0 and analogue_score > 0.5):
                is_conflicting = True

        if is_conflicting:
            direction = SignalDirection.NEUTRAL
            rationale = "Conflicting multi-factor evidence: Trend and momentum or historical analogues are divergent. Directional exposure not justified."
        elif aggregate_confluence >= 0.40:
            direction = SignalDirection.BULLISH
            rationale = f"Confluent bullish alignment: Upward trend structure reinforced by positive momentum ({r5*100:+.1f}%) and supportive historical analogue distributions."
        elif aggregate_confluence <= -0.40:
            direction = SignalDirection.BEARISH
            rationale = f"Confluent bearish alignment: Downward trend structure reinforced by negative momentum ({r5*100:+.1f}%) and unfavorable historical analogue patterns."
        else:
            direction = SignalDirection.NEUTRAL
            rationale = "Neutral equilibrium: Market features exhibit balanced consolidation without dominant directional persistence."

        # 8. Invalidation Conditions & Risk Bounds
        sma20_val = close * (1.0 - (dist_sma20 or 0.0))
        atr_unit = atr if atr > 0 else (close * 0.015)

        if direction == SignalDirection.BULLISH:
            invalidation = f"Invalidated if price closes below SMA20 ({sma20_val:.2f}) or drops > 1.5x ATR ({close - 1.5*atr_unit:.2f})."
        elif direction == SignalDirection.BEARISH:
            invalidation = f"Invalidated if price closes above SMA20 ({sma20_val:.2f}) or rises > 1.5x ATR ({close + 1.5*atr_unit:.2f})."
        else:
            invalidation = f"Invalidated on confirmed breakout beyond current 5-bar envelope [{(close - atr_unit):.2f} - {(close + atr_unit):.2f}]."

        evidence_list = [trend_comp, mom_comp, vol_comp, vol_comp_regime, analogue_comp]

        return SignalPayload(
            signal_id=signal_id,
            instrument_id=instrument_id,
            symbol=symbol,
            exchange_code=exchange_code,
            timeframe=timeframe,
            generation_timestamp=timestamp,
            direction=direction,
            rule_version=self.rule_version,
            data_source=data_source,
            data_freshness=data_freshness,
            rationale=rationale,
            evidence_components=evidence_list,
            analogue_summary=analogue_summary_dict,
            invalidation_conditions=invalidation,
            expiry_bars=5,
            risk_assumptions={
                "fee_bps": 10,
                "slippage_bps": 5,
                "atr_risk_unit": round(atr_unit, 4),
            },
        )
