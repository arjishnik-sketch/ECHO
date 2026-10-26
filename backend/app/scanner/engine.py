"""Deterministic Market Scanner condition evaluation and composite ranking engine."""

import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple, Any
import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from backend.app.models.instrument import Instrument
from backend.app.models.candle import OHLCVCandle
from backend.app.services.candle_service import get_instrument_candles
from backend.app.indicators.engine import (
    LiveIndicatorEngine,
    calculate_sma,
    calculate_rsi,
    calculate_macd,
    calculate_atr,
    calculate_relative_volume,
)
from backend.app.schemas.scanner import ScannerConditionsPayload
from backend.app.analogue.service import search_analogues

logger = logging.getLogger(__name__)


def evaluate_instrument_conditions(
    db: Session,
    instrument: Instrument,
    timeframe: str = "1d",
    conditions: Optional[ScannerConditionsPayload] = None,
    provider_code: Optional[str] = None,
    as_of: Optional[datetime] = None,
) -> Optional[Dict[str, Any]]:
    """Evaluate an instrument against configurable scan conditions.
    
    Returns a dictionary of matched conditions, indicator evidence, and composite score,
    or None if the instrument fails the filter or has insufficient history.
    """
    # 1. Fetch historical candles for indicators
    candles_resp = get_instrument_candles(
        db=db,
        instrument_id=instrument.id,
        timeframe=timeframe,
        limit=250,
        provider_code=provider_code,
    )
    candles = candles_resp.candles
    if not candles:
        return None

    # Convert candles to sorted DataFrame
    records = [
        {
            "timestamp": c.timestamp,
            "open": float(c.open),
            "high": float(c.high),
            "low": float(c.low),
            "close": float(c.close),
            "volume": int(c.volume),
            "source_type": getattr(c, "source_type", "HISTORICAL"),
        }
        for c in candles
    ]
    df = pd.DataFrame(records).sort_values("timestamp").reset_index(drop=True)

    if as_of:
        as_of_utc = as_of if as_of.tzinfo else as_of.replace(tzinfo=timezone.utc)
        df = df[df["timestamp"] <= as_of_utc].reset_index(drop=True)

    if len(df) < 50:
        # Minimum 50 bars required for standard technical indicators (e.g. SMA50, ATR14)
        return None

    # Validate data integrity: discard if any NaN/zero prices in recent bars
    recent_df = df.iloc[-50:]
    if (recent_df["close"] <= 0).any() or recent_df["close"].isna().any():
        logger.warning(f"Malformed or zero prices detected for {instrument.symbol}; excluding from scan.")
        return None

    close_series = df["close"].astype(float)
    high_series = df["high"].astype(float)
    low_series = df["low"].astype(float)
    vol_series = df["volume"].astype(float)

    # 2. Compute Indicators
    sma_20 = calculate_sma(close_series, 20)
    sma_50 = calculate_sma(close_series, 50)
    sma_200 = calculate_sma(close_series, 200) if len(df) >= 200 else pd.Series(np.nan, index=df.index)

    rsi_14 = calculate_rsi(close_series, 14)
    macd_line, macd_signal, macd_hist = calculate_macd(close_series, 12, 26, 9)
    atr_14 = calculate_atr(df, 14)
    rel_vol_20 = calculate_relative_volume(vol_series, 20)

    # Latest completed bar index
    curr_idx = len(df) - 1
    prev_idx = curr_idx - 1

    curr_close = close_series.iloc[curr_idx]
    prev_close = close_series.iloc[prev_idx]
    change_pct = ((curr_close - prev_close) / prev_close) * 100.0 if prev_close > 0 else 0.0

    curr_sma20 = float(sma_20.iloc[curr_idx]) if not np.isnan(sma_20.iloc[curr_idx]) else None
    curr_sma50 = float(sma_50.iloc[curr_idx]) if not np.isnan(sma_50.iloc[curr_idx]) else None
    curr_sma200 = float(sma_200.iloc[curr_idx]) if not np.isnan(sma_200.iloc[curr_idx]) else None

    prev_sma50 = float(sma_50.iloc[prev_idx]) if not np.isnan(sma_50.iloc[prev_idx]) else None
    prev_sma200 = float(sma_200.iloc[prev_idx]) if not np.isnan(sma_200.iloc[prev_idx]) else None

    curr_rsi = float(rsi_14.iloc[curr_idx]) if not np.isnan(rsi_14.iloc[curr_idx]) else None
    prev_rsi = float(rsi_14.iloc[prev_idx]) if not np.isnan(rsi_14.iloc[prev_idx]) else None

    curr_macd = float(macd_line.iloc[curr_idx]) if not np.isnan(macd_line.iloc[curr_idx]) else None
    curr_signal = float(macd_signal.iloc[curr_idx]) if not np.isnan(macd_signal.iloc[curr_idx]) else None
    curr_hist = float(macd_hist.iloc[curr_idx]) if not np.isnan(macd_hist.iloc[curr_idx]) else None
    prev_macd = float(macd_line.iloc[prev_idx]) if not np.isnan(macd_line.iloc[prev_idx]) else None
    prev_signal = float(macd_signal.iloc[prev_idx]) if not np.isnan(macd_signal.iloc[prev_idx]) else None
    prev_hist = float(macd_hist.iloc[prev_idx]) if not np.isnan(macd_hist.iloc[prev_idx]) else None

    curr_atr = float(atr_14.iloc[curr_idx]) if not np.isnan(atr_14.iloc[curr_idx]) else None
    curr_rvol = float(rel_vol_20.iloc[curr_idx]) if not np.isnan(rel_vol_20.iloc[curr_idx]) else 1.0

    # Breakout levels calculated strictly from prior bars excluding the current bar
    prior_20_high = float(high_series.iloc[curr_idx - 20:curr_idx].max()) if curr_idx >= 20 else None
    prior_20_low = float(low_series.iloc[curr_idx - 20:curr_idx].min()) if curr_idx >= 20 else None
    prior_50_high = float(high_series.iloc[curr_idx - 50:curr_idx].max()) if curr_idx >= 50 else None
    prior_50_low = float(low_series.iloc[curr_idx - 50:curr_idx].min()) if curr_idx >= 50 else None

    # Volatility baseline (rolling 50-bar ATR average)
    atr_baseline = float(atr_14.iloc[curr_idx - 50:curr_idx].mean()) if curr_idx >= 50 and not np.isnan(atr_14.iloc[curr_idx - 50:curr_idx].mean()) else curr_atr

    # 3. Check Scan Conditions
    matched_tags: List[str] = []
    condition_scores: float = 0.0
    passed_all_filters = True

    conds = conditions or ScannerConditionsPayload()

    # --- Trend Filtering ---
    if conds.trend:
        t = conds.trend
        if t.above_sma20:
            if curr_sma20 and curr_close > curr_sma20:
                matched_tags.append("ABOVE_SMA20")
                condition_scores += 5.0
            else:
                passed_all_filters = False

        if t.above_sma50:
            if curr_sma50 and curr_close > curr_sma50:
                matched_tags.append("ABOVE_SMA50")
                condition_scores += 10.0
            else:
                passed_all_filters = False

        if t.above_sma200:
            if curr_sma200 and curr_close > curr_sma200:
                matched_tags.append("ABOVE_SMA200")
                condition_scores += 15.0
            else:
                passed_all_filters = False

        if t.golden_cross:
            if curr_sma50 and curr_sma200 and prev_sma50 and prev_sma200:
                if prev_sma50 < prev_sma200 and curr_sma50 >= curr_sma200:
                    matched_tags.append("GOLDEN_CROSS")
                    condition_scores += 25.0
                else:
                    passed_all_filters = False
            else:
                passed_all_filters = False

        if t.death_cross:
            if curr_sma50 and curr_sma200 and prev_sma50 and prev_sma200:
                if prev_sma50 > prev_sma200 and curr_sma50 <= curr_sma200:
                    matched_tags.append("DEATH_CROSS")
                    condition_scores += 25.0
                else:
                    passed_all_filters = False
            else:
                passed_all_filters = False

        if t.bullish_alignment:
            if curr_sma20 and curr_sma50 and curr_sma200 and (curr_close > curr_sma20 > curr_sma50 > curr_sma200):
                matched_tags.append("BULLISH_ALIGNMENT")
                condition_scores += 20.0
            else:
                passed_all_filters = False

        if t.bearish_alignment:
            if curr_sma20 and curr_sma50 and curr_sma200 and (curr_close < curr_sma20 < curr_sma50 < curr_sma200):
                matched_tags.append("BEARISH_ALIGNMENT")
                condition_scores += 20.0
            else:
                passed_all_filters = False

    # --- Momentum Filtering ---
    if conds.momentum and passed_all_filters:
        m = conds.momentum
        if m.rsi_oversold is not None:
            if curr_rsi and curr_rsi <= m.rsi_oversold:
                matched_tags.append("RSI_OVERSOLD")
                condition_scores += 15.0
            else:
                passed_all_filters = False

        if m.rsi_overbought is not None:
            if curr_rsi and curr_rsi >= m.rsi_overbought:
                matched_tags.append("RSI_OVERBOUGHT")
                condition_scores += 15.0
            else:
                passed_all_filters = False

        if m.rsi_bullish_cross_50:
            if curr_rsi and prev_rsi and (prev_rsi < 50.0 and curr_rsi >= 50.0):
                matched_tags.append("RSI_CROSS_50_BULL")
                condition_scores += 15.0
            else:
                passed_all_filters = False

        if m.rsi_bearish_cross_50:
            if curr_rsi and prev_rsi and (prev_rsi > 50.0 and curr_rsi <= 50.0):
                matched_tags.append("RSI_CROSS_50_BEAR")
                condition_scores += 15.0
            else:
                passed_all_filters = False

        if m.macd_bullish_cross:
            if curr_macd is not None and curr_signal is not None and prev_macd is not None and prev_signal is not None:
                if prev_macd < prev_signal and curr_macd >= curr_signal:
                    matched_tags.append("MACD_BULLISH_CROSS")
                    condition_scores += 20.0
                else:
                    passed_all_filters = False
            else:
                passed_all_filters = False

        if m.macd_bearish_cross:
            if curr_macd is not None and curr_signal is not None and prev_macd is not None and prev_signal is not None:
                if prev_macd > prev_signal and curr_macd <= curr_signal:
                    matched_tags.append("MACD_BEARISH_CROSS")
                    condition_scores += 20.0
                else:
                    passed_all_filters = False
            else:
                passed_all_filters = False

        if m.macd_hist_expanding:
            if curr_hist is not None and prev_hist is not None and abs(curr_hist) > abs(prev_hist) and (curr_hist * prev_hist >= 0):
                matched_tags.append("MACD_HIST_EXPANDING")
                condition_scores += 10.0
            else:
                passed_all_filters = False

    # --- Volume Filtering ---
    if conds.volume and passed_all_filters:
        v = conds.volume
        if v.min_relative_volume is not None:
            if curr_rvol >= v.min_relative_volume:
                matched_tags.append("ELEVATED_VOLUME")
                condition_scores += 15.0
            else:
                passed_all_filters = False

        if v.max_relative_volume is not None:
            if curr_rvol <= v.max_relative_volume:
                matched_tags.append("DRY_UP_VOLUME")
                condition_scores += 10.0
            else:
                passed_all_filters = False

        if v.volume_spike_threshold is not None:
            if curr_rvol >= v.volume_spike_threshold:
                matched_tags.append("VOLUME_SPIKE")
                condition_scores += 25.0
            else:
                passed_all_filters = False

    # --- Volatility Filtering ---
    if conds.volatility and passed_all_filters:
        vol = conds.volatility
        if vol.volatility_expansion:
            if curr_atr and atr_baseline and curr_atr > 1.25 * atr_baseline:
                matched_tags.append("VOLATILITY_EXPANSION")
                condition_scores += 15.0
            else:
                passed_all_filters = False

        if vol.volatility_compression:
            if curr_atr and atr_baseline and curr_atr < 0.75 * atr_baseline:
                matched_tags.append("VOLATILITY_COMPRESSION")
                condition_scores += 15.0
            else:
                passed_all_filters = False

    # --- Breakout Filtering ---
    if conds.breakout and passed_all_filters:
        b = conds.breakout
        if b.breakout_20d_high:
            if prior_20_high and curr_close > prior_20_high:
                matched_tags.append("BREAKOUT_20D_HIGH")
                condition_scores += 25.0
            else:
                passed_all_filters = False

        if b.breakdown_20d_low:
            if prior_20_low and curr_close < prior_20_low:
                matched_tags.append("BREAKDOWN_20D_LOW")
                condition_scores += 25.0
            else:
                passed_all_filters = False

        if b.breakout_50d_high:
            if prior_50_high and curr_close > prior_50_high:
                matched_tags.append("BREAKOUT_50D_HIGH")
                condition_scores += 30.0
            else:
                passed_all_filters = False

        if b.breakdown_50d_low:
            if prior_50_low and curr_close < prior_50_low:
                matched_tags.append("BREAKDOWN_50D_LOW")
                condition_scores += 30.0
            else:
                passed_all_filters = False

    # If any mandatory condition failed, exit early
    if not passed_all_filters:
        return None

    # --- ECHO Analogue Verification (Optional) ---
    analogue_count = 0
    analogue_top_sim = None
    analogue_forward_exp = None

    if conds.analogue and conds.analogue.require_analogues:
        try:
            search_res, forecast_res, _ = search_analogues(
                db=db,
                instrument_id=instrument.id,
                timeframe=timeframe,
                as_of=as_of,
                min_similarity=conds.analogue.min_similarity,
                top_k=10,
            )
            analogue_count = search_res.independent_matches_count
            if analogue_count < conds.analogue.min_matches:
                return None  # Insufficient analogue matches

            if search_res.matches:
                analogue_top_sim = float(search_res.matches[0].similarity_score)

            if forecast_res.horizons:
                # 5-day horizon expectation
                h5 = next((h for h in forecast_res.horizons if h.horizon_bars == 5), forecast_res.horizons[0])
                analogue_forward_exp = float(h5.mean_return)

                # Check direction confluence if requested
                if conds.analogue.confluence_direction == "bullish" and (analogue_forward_exp <= 0 or h5.win_rate < 0.55):
                    return None
                elif conds.analogue.confluence_direction == "bearish" and (analogue_forward_exp >= 0 or h5.win_rate > 0.45):
                    return None

            matched_tags.append(f"ANALOGUE_CONFIRMED_{analogue_count}")
            condition_scores += 20.0
        except Exception as exc:
            logger.debug(f"Analogue verification skipped for {instrument.symbol}: {exc}")
            return None

    # Default matching if no specific conditions were provided: auto-tag active state
    if not matched_tags:
        if curr_sma20 and curr_close > curr_sma20:
            matched_tags.append("ABOVE_SMA20")
            condition_scores += 5.0
        if curr_rsi and curr_rsi > 50:
            matched_tags.append("MOMENTUM_POSITIVE")
            condition_scores += 5.0
        if curr_rvol >= 1.2:
            matched_tags.append("ACTIVE_VOLUME")
            condition_scores += 5.0

    # Ensure composite score is bounded in [0.0, 100.0]
    final_score = min(100.0, round(condition_scores, 2))

    return {
        "instrument_id": instrument.id,
        "symbol": instrument.symbol,
        "exchange_code": instrument.exchange_code,
        "timeframe": timeframe,
        "observation_timestamp": df["timestamp"].iloc[curr_idx].to_pydatetime(),
        "close_price": float(curr_close),
        "change_percent": round(float(change_pct), 4),
        "matched_conditions": matched_tags,
        "indicator_values": {
            "sma_20": curr_sma20,
            "sma_50": curr_sma50,
            "sma_200": curr_sma200,
            "rsi_14": curr_rsi,
            "macd_line": curr_macd,
            "macd_signal": curr_signal,
            "macd_hist": curr_hist,
            "atr_14": curr_atr,
            "relative_volume_20": curr_rvol,
            "prior_20d_high": prior_20_high,
            "prior_20d_low": prior_20_low,
            "prior_50d_high": prior_50_high,
            "prior_50d_low": prior_50_low,
        },
        "composite_score": final_score,
        "analogue_matches_count": analogue_count,
        "analogue_top_similarity": analogue_top_sim,
        "analogue_forward_expectation": analogue_forward_exp,
        "provider_source": candles_resp.metadata.provider_source,
        "feed_mode": candles_resp.metadata.data_freshness.upper(),
    }
