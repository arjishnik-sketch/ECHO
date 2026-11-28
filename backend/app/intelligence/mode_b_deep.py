"""Mode B — Deep Stock Intelligence Engine for ECHO Intelligence.

Conducts comprehensive, multi-layered investigations of user-selected Indian equities,
fusing Technical, News, Fundamental, Sector, Macro, and Historical Analogue evidence.
"""

import logging
import math
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from backend.app.models.instrument import Instrument
from backend.app.services.candle_service import get_instrument_candles
from backend.app.indicators.engine import (
    calculate_sma,
    calculate_ema,
    calculate_rsi,
    calculate_macd,
    calculate_atr,
    calculate_relative_volume,
)
from backend.app.indicators.multi_timeframe import (
    evaluate_multi_timeframe_alignment,
    compute_volume_profile,
    resample_to_weekly,
)
from backend.app.analogue.service import search_analogues, get_research_envelopes

from backend.app.intelligence.schemas import (
    ModeBDeepIntelligenceReport,
    IntelligenceEvidence,
    AnalyticalLayer,
    DirectionalStance,
    VolatilityRegime,
)
from backend.app.intelligence.news_engine import DeepNewsIntelligenceEngine
from backend.app.intelligence.disclosure_engine import CorporateDisclosureEngine
from backend.app.intelligence.fundamental_engine import FundamentalIntelligenceEngine
from backend.app.intelligence.macro_sector_engine import MacroSectorIntelligenceEngine
from backend.app.intelligence.probabilistic_engine import (
    generate_multi_horizon_distribution,
    generate_scenarios,
)
from backend.app.intelligence.fusion_engine import CrossLayerFusionEngine

logger = logging.getLogger(__name__)


class ModeBDeepIntelligenceEngine:
    """Orchestrates comprehensive multi-layered deep investigations of Indian stocks."""

    def __init__(self):
        self.news_engine = DeepNewsIntelligenceEngine()
        self.disclosure_engine = CorporateDisclosureEngine()
        self.fundamental_engine = FundamentalIntelligenceEngine()
        self.macro_sector_engine = MacroSectorIntelligenceEngine()
        self.fusion_engine = CrossLayerFusionEngine()

    def conduct_deep_investigation(
        self,
        db: Session,
        instrument: Instrument,
        as_of: Optional[datetime] = None,
        provider_code: Optional[str] = None,
    ) -> ModeBDeepIntelligenceReport:
        """Execute exhaustive investigation across all analytical layers."""
        if getattr(instrument, "is_synthetic", False) or "TEST" in instrument.symbol.upper():
            raise ValueError(f"Synthetic instrument {instrument.symbol} is excluded from production deep intelligence investigations.")

        symbol = instrument.symbol
        exchange = instrument.exchange_code

        # -------------------------------------------------------------
        # 1. Fetch & Validate Multi-Timeframe Candles (B2 Technical)
        # -------------------------------------------------------------
        daily_resp = get_instrument_candles(
            db=db,
            instrument_id=instrument.id,
            timeframe="1d",
            limit=250,
            provider_code=provider_code,
        )
        daily_candles = daily_resp.candles
        if not daily_candles:
            raise ValueError(f"No daily candle data available for {symbol}:{exchange}")

        records = [
            {
                "timestamp": c.timestamp,
                "open": float(c.open),
                "high": float(c.high),
                "low": float(c.low),
                "close": float(c.close),
                "volume": int(c.volume),
            }
            for c in daily_candles
        ]
        df = pd.DataFrame(records).sort_values("timestamp").reset_index(drop=True)

        if as_of:
            as_of_utc = as_of if as_of.tzinfo else as_of.replace(tzinfo=timezone.utc)
            df = df[df["timestamp"] <= as_of_utc].reset_index(drop=True)

        if len(df) < 20:
            raise ValueError(f"Insufficient historical bars ({len(df)}) for {symbol}. Minimum 20 required.")

        close_series = df["close"].astype(float)
        high_series = df["high"].astype(float)
        low_series = df["low"].astype(float)
        vol_series = df["volume"].astype(float)

        curr_idx = len(df) - 1
        curr_close = float(close_series.iloc[curr_idx])
        curr_time = df["timestamp"].iloc[curr_idx]

        # Technical Indicators
        sma_20 = calculate_sma(close_series, 20)
        sma_50 = calculate_sma(close_series, 50) if len(df) >= 50 else pd.Series(np.nan, index=df.index)
        sma_200 = calculate_sma(close_series, 200) if len(df) >= 200 else pd.Series(np.nan, index=df.index)
        ema_20 = calculate_ema(close_series, 20)

        rsi_14 = calculate_rsi(close_series, 14)
        macd_line, macd_signal, macd_hist = calculate_macd(close_series, 12, 26, 9)
        atr_14 = calculate_atr(df, 14)
        rel_vol = calculate_relative_volume(vol_series, 20)

        v_sma20 = float(sma_20.iloc[curr_idx]) if not np.isnan(sma_20.iloc[curr_idx]) else curr_close
        v_sma50 = float(sma_50.iloc[curr_idx]) if not np.isnan(sma_50.iloc[curr_idx]) else None
        v_sma200 = float(sma_200.iloc[curr_idx]) if not np.isnan(sma_200.iloc[curr_idx]) else None
        v_rsi = float(rsi_14.iloc[curr_idx]) if not np.isnan(rsi_14.iloc[curr_idx]) else 50.0
        v_macd = float(macd_line.iloc[curr_idx]) if not np.isnan(macd_line.iloc[curr_idx]) else 0.0
        v_signal = float(macd_signal.iloc[curr_idx]) if not np.isnan(macd_signal.iloc[curr_idx]) else 0.0
        v_atr = float(atr_14.iloc[curr_idx]) if not np.isnan(atr_14.iloc[curr_idx]) else (curr_close * 0.02)
        v_rvol = float(rel_vol.iloc[curr_idx]) if not np.isnan(rel_vol.iloc[curr_idx]) else 1.0

        # Support & Resistance Pivots (Rolling 20-day & 50-day extremes)
        p20_high = float(high_series.iloc[max(0, curr_idx - 20):curr_idx].max()) if curr_idx >= 5 else curr_close * 1.05
        p20_low = float(low_series.iloc[max(0, curr_idx - 20):curr_idx].min()) if curr_idx >= 5 else curr_close * 0.95
        p50_high = float(high_series.iloc[max(0, curr_idx - 50):curr_idx].max()) if curr_idx >= 50 else p20_high
        p50_low = float(low_series.iloc[max(0, curr_idx - 50):curr_idx].min()) if curr_idx >= 50 else p20_low

        # Volatility Regime
        annual_vol = (v_atr / curr_close) * math.sqrt(252) if curr_close > 0 else 0.25
        if annual_vol < 0.18:
            vol_regime = VolatilityRegime.LOW
        elif annual_vol < 0.28:
            vol_regime = VolatilityRegime.NORMAL
        elif annual_vol < 0.40:
            vol_regime = VolatilityRegime.EXPANDING
        else:
            vol_regime = VolatilityRegime.EXTREME

        # Candlestick Pattern Detection (Latest bar)
        open_curr = float(df["open"].iloc[curr_idx])
        high_curr = float(df["high"].iloc[curr_idx])
        low_curr = float(df["low"].iloc[curr_idx])
        body = abs(curr_close - open_curr)
        candle_range = max(0.01, high_curr - low_curr)

        detected_patterns: List[str] = []
        if (curr_close > open_curr) and (body / candle_range > 0.65) and (curr_close > p20_high * 0.99):
            detected_patterns.append("BULLISH_EXPANSION_BAR")
        elif (curr_close < open_curr) and (body / candle_range > 0.65) and (curr_close < p20_low * 1.01):
            detected_patterns.append("BEARISH_EXPANSION_BAR")
        if (high_curr - max(open_curr, curr_close)) > 2.0 * body and (curr_close > open_curr):
            detected_patterns.append("SHOOTING_STAR_PINBAR")
        elif (min(open_curr, curr_close) - low_curr) > 2.0 * body:
            detected_patterns.append("HAMMER_PINBAR")

        # Technical Evidence Synthesis
        tech_score = 0.0
        tech_signals: List[str] = []
        if curr_close > v_sma20:
            tech_score += 0.25
            tech_signals.append("Close > 20d SMA")
        else:
            tech_score -= 0.25
            tech_signals.append("Close < 20d SMA")

        if v_sma50 and curr_close > v_sma50:
            tech_score += 0.25
            tech_signals.append("Close > 50d SMA")
        elif v_sma50:
            tech_score -= 0.25
            tech_signals.append("Close < 50d SMA")

        if v_rsi > 55.0:
            tech_score += 0.20
            tech_signals.append(f"RSI Bullish ({v_rsi:.1f})")
        elif v_rsi < 45.0:
            tech_score -= 0.20
            tech_signals.append(f"RSI Bearish ({v_rsi:.1f})")

        if v_macd > v_signal:
            tech_score += 0.20
            tech_signals.append("MACD Line > Signal")
        else:
            tech_score -= 0.20
            tech_signals.append("MACD Line < Signal")

        if v_rvol >= 1.5:
            tech_signals.append(f"Above Average Volume ({v_rvol:.1f}x)")

        # Multi-Timeframe Alignment & Rolling 60-day Volume Profile
        mtf_data = evaluate_multi_timeframe_alignment(df)
        weekly_trend = mtf_data.get("weekly", {}).get("weekly_trend", "NEUTRAL")
        vp_data = mtf_data.get("volume_profile", {})
        vp_status = vp_data.get("acceptance_status", "UNKNOWN")

        tech_signals.append(f"Weekly Trend: {weekly_trend}")
        if vp_data.get("status") == "VALID":
            tech_signals.append(f"VP POC: ₹{vp_data.get('poc_price')} ({vp_status})")

        # Modulate technical score by MTF conviction modifier
        conv_mod = mtf_data.get("conviction_modifier", 1.0)
        tech_score = tech_score * conv_mod
        tech_score = max(-1.0, min(1.0, tech_score))
        tech_stance = (
            DirectionalStance.BULLISH if tech_score >= 0.20 else (
                DirectionalStance.BEARISH if tech_score <= -0.20 else DirectionalStance.NEUTRAL
            )
        )

        tech_evidence = IntelligenceEvidence(
            layer=AnalyticalLayer.TECHNICAL,
            direction=tech_stance,
            score=round(tech_score, 4),
            confidence=round(0.85 * conv_mod, 2),
            weight=1.2,
            summary=f"Technical structure is {tech_stance.value.upper()}: {', '.join(tech_signals[:4])}.",
            details={
                "close": curr_close,
                "sma_20": v_sma20,
                "sma_50": v_sma50,
                "sma_200": v_sma200,
                "rsi_14": round(v_rsi, 2),
                "atr_14": round(v_atr, 2),
                "relative_vol_20": round(v_rvol, 2),
                "support_level": round(p20_low, 2),
                "resistance_level": round(p20_high, 2),
                "patterns": detected_patterns,
                "multi_timeframe_alignment": mtf_data.get("alignment_status"),
                "weekly_trend": weekly_trend,
                "volume_profile": vp_data,
                "mtf_contradictions": mtf_data.get("contradictions", []),
                "mtf_agreements": mtf_data.get("agreements", []),
            },
        )

        # -------------------------------------------------------------
        # 2. Subsystem Evidence Gathering (News, Fundamentals, Macro, Sector, Analogue)
        # -------------------------------------------------------------
        news_evidence = self.news_engine.evaluate_news_evidence(symbol=symbol, as_of=as_of)
        news_items = self.news_engine.get_news_for_instrument(symbol=symbol, as_of=as_of, lookback_days=180)

        fund_evidence = self.fundamental_engine.evaluate_fundamental_evidence(symbol=symbol)
        fund_profile = self.fundamental_engine.get_fundamentals(symbol=symbol)

        sec_evidence = self.macro_sector_engine.evaluate_sector_evidence(symbol=symbol)
        sec_profile = self.macro_sector_engine.get_sector_intelligence(symbol=symbol)

        macro_evidence = self.macro_sector_engine.evaluate_macro_evidence()
        macro_profile = self.macro_sector_engine.get_macro_intelligence()

        # Historical Analogue Matching
        analogue_evidence_obj = None
        analogue_summary_dict = {}
        try:
            analogues_result, forecast_result, _ = search_analogues(
                db=db,
                instrument_id=instrument.id,
                timeframe="1d",
                top_k=10,
                as_of=as_of,
            )
            top_matches = analogues_result.matches
            if top_matches:
                avg_sim = float(np.mean([m.similarity_score for m in top_matches]))
                best_ts = top_matches[0].window_end_timestamp
                analogue_summary_dict = {
                    "total_matches": len(top_matches),
                    "average_similarity": round(avg_sim, 3),
                    "best_match_date": best_ts.isoformat() if hasattr(best_ts, "isoformat") else str(best_ts),
                    "best_similarity": round(top_matches[0].similarity_score, 3),
                }
                analogue_score = 0.3 if tech_stance == DirectionalStance.BULLISH else -0.3
                analogue_evidence_obj = IntelligenceEvidence(
                    layer=AnalyticalLayer.ANALOGUE,
                    direction=tech_stance,
                    score=analogue_score,
                    confidence=min(0.9, avg_sim),
                    weight=1.0,
                    summary=f"Found {len(top_matches)} historical analogues with mean similarity {avg_sim:.1%}.",
                    details=analogue_summary_dict,
                )
        except Exception as exc:
            logger.warning(f"Analogue search encountered non-critical error: {exc}")
            analogue_summary_dict = {"status": "UNAVAILABLE", "error": str(exc)}

        if not analogue_evidence_obj:
            analogue_evidence_obj = IntelligenceEvidence(
                layer=AnalyticalLayer.ANALOGUE,
                direction=DirectionalStance.NEUTRAL,
                score=0.0,
                confidence=0.3,
                weight=0.5,
                summary="Insufficient historical analogue candidate density.",
                details={"status": "LOW_DENSITY"},
            )

        # -------------------------------------------------------------
        # 3. Cross-Layer Evidence Fusion
        # -------------------------------------------------------------
        all_evidence = [
            tech_evidence,
            news_evidence,
            fund_evidence,
            sec_evidence,
            macro_evidence,
            analogue_evidence_obj,
        ]

        fusion_verdict = self.fusion_engine.fuse_evidence(
            evidence_list=all_evidence,
            symbol=symbol,
            reference_price=curr_close,
        )

        # Merge Multi-Timeframe and Volume Profile contradictions & agreements
        for c in mtf_data.get("contradictions", []):
            if c not in fusion_verdict["contradictions"]:
                fusion_verdict["contradictions"].append(c)
        for a in mtf_data.get("agreements", []):
            if a not in fusion_verdict["agreements"]:
                fusion_verdict["agreements"].append(a)

        overall_bias = fusion_verdict["overall_directional_bias"]
        composite_conviction = fusion_verdict["composite_conviction"]
        fusion_rationale = fusion_verdict["fusion_rationale"]

        # Corporate Disclosures
        disclosures = self.disclosure_engine.get_disclosures_point_in_time(symbol, as_of=as_of)

        # -------------------------------------------------------------
        # 4. Multi-Horizon Probabilistic Target Distributions (WP6 Horizons)
        # -------------------------------------------------------------
        horizons = ["1d", "3d", "5d", "10d", "20d", "60d"]
        multi_horizon_map: Dict[str, Any] = {}

        for h in horizons:
            dist = generate_multi_horizon_distribution(
                reference_price=curr_close,
                horizon=h,
                expected_return_pct=fusion_verdict.get("fused_score", 0.0) * 8.0,
                annual_volatility=annual_vol,
                sample_size=max(50, len(df)),
            )
            multi_horizon_map[h] = dist

        # Scenarios
        scenarios = generate_scenarios(
            reference_price=curr_close,
            horizon="20d",
            directional_bias=overall_bias.value,
            annual_volatility=annual_vol,
            key_catalysts=[tech_evidence.summary, news_evidence.summary],
            contradictions=fusion_verdict.get("contradictions", []),
        )

        return ModeBDeepIntelligenceReport(
            instrument_id=instrument.id,
            symbol=symbol,
            exchange=exchange,
            name=instrument.name,
            sector=sec_profile.sector_name if sec_profile else getattr(instrument, "asset_type", "equity"),
            as_of=curr_time if isinstance(curr_time, datetime) else datetime.now(timezone.utc),
            reference_price=curr_close,
            data_provenance=daily_resp.metadata.provider_source if hasattr(daily_resp, "metadata") else "PostgreSQL / Cache",
            overall_directional_bias=overall_bias,
            composite_conviction=composite_conviction,
            fusion_rationale=fusion_rationale,
            layer_contributions=fusion_verdict["layer_contributions"],
            agreements=fusion_verdict["agreements"],
            contradictions=fusion_verdict["contradictions"],
            invalidation_criteria=fusion_verdict["invalidation_criteria"],
            multi_horizon_forecasts=multi_horizon_map,
            scenarios=scenarios,
            technical_intelligence=tech_evidence.details,
            news_intelligence={
                "evidence": news_evidence.model_dump(),
                "recent_articles": [item.model_dump() for item in news_items[:5]],
                "corporate_disclosures": [item.model_dump() for item in disclosures[:5]],
            },
            fundamental_intelligence=fund_profile,
            sector_intelligence=sec_profile,
            macro_intelligence=macro_profile,
            historical_analogue_intelligence=analogue_summary_dict,
            data_quality_rating="HIGH_PRECISION_POST_SETTLEMENT" if len(df) >= 200 else "ADEQUATE",
            calibration_status="THEORETICAL_MODEL_ESTIMATE" if len(df) < 200 else "HISTORICAL_ESTIMATE_UNVALIDATED",
        )
