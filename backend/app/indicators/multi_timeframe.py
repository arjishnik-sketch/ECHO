"""Multi-Timeframe Intelligence & Rolling Volume Profile Engine for ECHO.

Provides calendar-correct weekly aggregation, multi-timeframe trend alignment,
and a 60-trading-day Volume Profile with Point of Control (POC), Value Area (VAH/VAL),
and High/Low Volume Nodes.
"""

import logging
from typing import Dict, List, Optional, Any, Tuple
import numpy as np
import pandas as pd

from backend.app.indicators.engine import (
    calculate_sma,
    calculate_ema,
    calculate_rsi,
    calculate_macd,
    calculate_atr,
    calculate_relative_volume,
)

logger = logging.getLogger(__name__)


def resample_to_weekly(daily_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate daily OHLCV candles into calendar weekly candles (Monday-Friday).
    
    Ensures daily and intraday records are never erroneously intermingled.
    Returns DataFrame sorted chronologically with weekly OHLCV and end-of-week timestamp.
    """
    if daily_df.empty or len(daily_df) < 5:
        return pd.DataFrame(columns=["timestamp", "open", "high", "low", "close", "volume"])

    df = daily_df.copy()
    if not pd.api.types.is_datetime64_any_dtype(df["timestamp"]):
        df["timestamp"] = pd.to_datetime(df["timestamp"])

    df = df.sort_values("timestamp").reset_index(drop=True)
    df.set_index("timestamp", inplace=True)

    # Resample to weekly using Friday anchor ('W-FRI')
    weekly = df.resample("W-FRI").agg({
        "open": "first",
        "high": "max",
        "low": "min",
        "close": "last",
        "volume": "sum",
    }).dropna().reset_index()

    return weekly


def compute_weekly_indicators(weekly_df: pd.DataFrame) -> Dict[str, Any]:
    """Compute verified technical indicators on aggregated weekly candles."""
    if weekly_df.empty or len(weekly_df) < 10:
        return {
            "status": "INSUFFICIENT_HISTORY",
            "weekly_bars": len(weekly_df),
            "indicators": {},
        }

    close = weekly_df["close"].astype(float)
    high = weekly_df["high"].astype(float)
    low = weekly_df["low"].astype(float)
    vol = weekly_df["volume"].astype(float)
    n = len(weekly_df)
    last_idx = n - 1

    sma10 = calculate_sma(close, 10)
    sma20 = calculate_sma(close, 20) if n >= 20 else pd.Series(np.nan, index=close.index)
    sma40 = calculate_sma(close, 40) if n >= 40 else pd.Series(np.nan, index=close.index)

    ema10 = calculate_ema(close, 10)
    ema20 = calculate_ema(close, 20) if n >= 20 else pd.Series(np.nan, index=close.index)

    rsi14 = calculate_rsi(close, 14) if n >= 15 else pd.Series(np.nan, index=close.index)
    macd_l, macd_s, macd_h = calculate_macd(close, 12, 26, 9) if n >= 35 else (
        pd.Series(np.nan, index=close.index),
        pd.Series(np.nan, index=close.index),
        pd.Series(np.nan, index=close.index),
    )
    atr14 = calculate_atr(weekly_df, 14) if n >= 15 else pd.Series(np.nan, index=close.index)

    # Volume trend: 5-week average vs 20-week average
    vol_sma5 = vol.rolling(5).mean()
    vol_sma20 = vol.rolling(20).mean() if n >= 20 else vol.rolling(5).mean()

    curr_close = float(close.iloc[last_idx])
    v_sma10 = float(sma10.iloc[last_idx]) if not np.isnan(sma10.iloc[last_idx]) else None
    v_sma20 = float(sma20.iloc[last_idx]) if not np.isnan(sma20.iloc[last_idx]) else None
    v_sma40 = float(sma40.iloc[last_idx]) if not np.isnan(sma40.iloc[last_idx]) else None
    v_ema10 = float(ema10.iloc[last_idx]) if not np.isnan(ema10.iloc[last_idx]) else None
    v_ema20 = float(ema20.iloc[last_idx]) if not np.isnan(ema20.iloc[last_idx]) else None
    v_rsi = float(rsi14.iloc[last_idx]) if not np.isnan(rsi14.iloc[last_idx]) else 50.0
    v_macd = float(macd_l.iloc[last_idx]) if not np.isnan(macd_l.iloc[last_idx]) else 0.0
    v_signal = float(macd_s.iloc[last_idx]) if not np.isnan(macd_s.iloc[last_idx]) else 0.0
    v_hist = float(macd_h.iloc[last_idx]) if not np.isnan(macd_h.iloc[last_idx]) else 0.0
    v_atr = float(atr14.iloc[last_idx]) if not np.isnan(atr14.iloc[last_idx]) else None

    # Trend classification
    bullish_votes = 0
    bearish_votes = 0
    if v_sma10 and curr_close > v_sma10:
        bullish_votes += 1
    elif v_sma10:
        bearish_votes += 1

    if v_sma20 and curr_close > v_sma20:
        bullish_votes += 1
    elif v_sma20:
        bearish_votes += 1

    if v_rsi > 55.0:
        bullish_votes += 1
    elif v_rsi < 45.0:
        bearish_votes += 1

    if v_hist > 0.0:
        bullish_votes += 1
    elif v_hist < 0.0:
        bearish_votes += 1

    if bullish_votes >= 3:
        weekly_trend = "BULLISH"
    elif bearish_votes >= 3:
        weekly_trend = "BEARISH"
    else:
        weekly_trend = "NEUTRAL"

    return {
        "status": "VALID",
        "weekly_bars": n,
        "last_weekly_close": curr_close,
        "weekly_trend": weekly_trend,
        "sma10": v_sma10,
        "sma20": v_sma20,
        "sma40": v_sma40,
        "ema10": v_ema10,
        "ema20": v_ema20,
        "rsi14": round(v_rsi, 2),
        "macd_line": round(v_macd, 4),
        "macd_signal": round(v_signal, 4),
        "macd_hist": round(v_hist, 4),
        "atr14": round(v_atr, 2) if v_atr else None,
        "volume_trend_bullish": bool(vol_sma5.iloc[last_idx] > vol_sma20.iloc[last_idx]),
    }


def compute_volume_profile(
    df: pd.DataFrame,
    lookback_bars: int = 60,
    num_bins: int = 50,
    value_area_pct: float = 0.70,
) -> Dict[str, Any]:
    """Calculate rolling 60-trading-day Volume Profile.
    
    Identifies:
    - Point of Control (POC): Price level of highest traded volume
    - Value Area High (VAH) & Value Area Low (VAL): 70% volume bracket around POC
    - High-Volume Nodes (HVNs) & Low-Volume Nodes (LVNs)
    - Price acceptance vs rejection relative to Value Area.
    """
    if df.empty or len(df) < 10:
        return {
            "status": "INSUFFICIENT_DATA",
            "reason": f"Need at least 10 bars for Volume Profile, found {len(df)}",
        }

    # Slice to lookback window (default 60 bars) without lookahead
    slice_df = df.tail(lookback_bars).copy()
    highs = slice_df["high"].astype(float)
    lows = slice_df["low"].astype(float)
    closes = slice_df["close"].astype(float)
    volumes = slice_df["volume"].astype(float)

    current_price = float(closes.iloc[-1])
    min_price = float(lows.min())
    max_price = float(highs.max())

    if max_price <= min_price or volumes.sum() <= 0:
        return {
            "status": "INVALID_PRICE_RANGE",
            "reason": "Price range zero or volume invalid",
        }

    # Bin construction
    bin_edges = np.linspace(min_price, max_price, num_bins + 1)
    bin_centers = (bin_edges[:-1] + bin_edges[1:]) / 2.0
    bin_volumes = np.zeros(num_bins, dtype=float)

    # Distribute bar volumes across price bins covered by each bar
    for _, row in slice_df.iterrows():
        b_high = float(row["high"])
        b_low = float(row["low"])
        b_vol = float(row["volume"])
        if b_vol <= 0:
            continue

        # Find intersecting bins
        idx_low = np.clip(np.searchsorted(bin_edges, b_low, side="right") - 1, 0, num_bins - 1)
        idx_high = np.clip(np.searchsorted(bin_edges, b_high, side="left"), 0, num_bins - 1)
        if idx_high < idx_low:
            idx_high = idx_low

        covered_bins = idx_high - idx_low + 1
        vol_per_bin = b_vol / max(1, covered_bins)
        bin_volumes[idx_low : idx_high + 1] += vol_per_bin

    total_volume = float(np.sum(bin_volumes))
    if total_volume <= 0:
        return {"status": "ZERO_VOLUME", "reason": "No volume accumulated in window"}

    # 1. Point of Control (POC)
    poc_idx = int(np.argmax(bin_volumes))
    poc_price = float(bin_centers[poc_idx])

    # 2. Value Area Calculation (70% total volume radiating from POC)
    target_va_volume = total_volume * value_area_pct
    va_volume = float(bin_volumes[poc_idx])
    va_lower_idx = poc_idx
    va_upper_idx = poc_idx

    while va_volume < target_va_volume and (va_lower_idx > 0 or va_upper_idx < num_bins - 1):
        next_lower_vol = float(bin_volumes[va_lower_idx - 1]) if va_lower_idx > 0 else -1.0
        next_upper_vol = float(bin_volumes[va_upper_idx + 1]) if va_upper_idx < num_bins - 1 else -1.0

        if next_upper_vol >= next_lower_vol and next_upper_vol >= 0:
            va_upper_idx += 1
            va_volume += next_upper_vol
        elif next_lower_vol >= 0:
            va_lower_idx -= 1
            va_volume += next_lower_vol
        else:
            break

    val_price = float(bin_centers[va_lower_idx])
    vah_price = float(bin_centers[va_upper_idx])
    actual_va_pct = round((va_volume / total_volume) * 100.0, 2)

    # 3. Detect HVNs and LVNs
    hvn_prices = [round(poc_price, 2)]
    lvn_prices = []
    mean_vol = np.mean(bin_volumes)

    for i in range(1, num_bins - 1):
        is_peak = (bin_volumes[i] >= bin_volumes[i - 1] and bin_volumes[i] > bin_volumes[i + 1]) or (
            bin_volumes[i] > bin_volumes[i - 1] and bin_volumes[i] >= bin_volumes[i + 1]
        )
        is_trough = (bin_volumes[i] <= bin_volumes[i - 1] and bin_volumes[i] < bin_volumes[i + 1]) or (
            bin_volumes[i] < bin_volumes[i - 1] and bin_volumes[i] <= bin_volumes[i + 1]
        )
        if is_peak and bin_volumes[i] > mean_vol * 1.2:
            price = round(float(bin_centers[i]), 2)
            if price not in hvn_prices:
                hvn_prices.append(price)
        elif is_trough and bin_volumes[i] < mean_vol * 0.8:
            lvn_prices.append(round(float(bin_centers[i]), 2))

    # 4. Price Acceptance / Rejection Status
    if current_price > vah_price:
        acceptance_status = "ABOVE_VALUE_AREA"
    elif current_price < val_price:
        acceptance_status = "BELOW_VALUE_AREA"
    elif abs(current_price - poc_price) / poc_price < 0.0075:
        acceptance_status = "AT_POC"
    else:
        acceptance_status = "INSIDE_VALUE_AREA"

    return {
        "status": "VALID",
        "lookback_bars": len(slice_df),
        "poc_price": round(poc_price, 2),
        "vah_price": round(vah_price, 2),
        "val_price": round(val_price, 2),
        "value_area_volume_pct": actual_va_pct,
        "current_price": round(current_price, 2),
        "acceptance_status": acceptance_status,
        "high_volume_nodes": hvn_prices[:5],
        "low_volume_nodes": lvn_prices[:5],
        "profile_range_low": round(min_price, 2),
        "profile_range_high": round(max_price, 2),
    }


def evaluate_multi_timeframe_alignment(
    daily_df: pd.DataFrame,
    intraday_df: Optional[pd.DataFrame] = None,
) -> Dict[str, Any]:
    """Perform holistic multi-timeframe trend alignment, cross-confirmations, and contradiction detection."""
    if daily_df.empty or len(daily_df) < 20:
        return {
            "alignment_status": "INSUFFICIENT_DATA",
            "conviction_modifier": 0.5,
            "weekly": {},
            "daily": {},
            "volume_profile": {},
            "contradictions": ["Insufficient daily bars to establish multi-timeframe baseline."],
            "agreements": [],
        }

    # 1. Weekly Analysis
    weekly_df = resample_to_weekly(daily_df)
    weekly_info = compute_weekly_indicators(weekly_df)

    # 2. Daily Analysis
    close = daily_df["close"].astype(float)
    high = daily_df["high"].astype(float)
    low = daily_df["low"].astype(float)
    vol = daily_df["volume"].astype(float)
    n_daily = len(daily_df)
    last_idx = n_daily - 1
    curr_close = float(close.iloc[last_idx])

    d_sma20 = calculate_sma(close, 20)
    d_sma50 = calculate_sma(close, 50) if n_daily >= 50 else pd.Series(np.nan, index=close.index)
    d_rsi = calculate_rsi(close, 14)
    d_macd_l, d_macd_s, d_macd_h = calculate_macd(close, 12, 26, 9)

    v_d_sma20 = float(d_sma20.iloc[last_idx]) if not np.isnan(d_sma20.iloc[last_idx]) else curr_close
    v_d_sma50 = float(d_sma50.iloc[last_idx]) if not np.isnan(d_sma50.iloc[last_idx]) else None
    v_d_rsi = float(d_rsi.iloc[last_idx]) if not np.isnan(d_rsi.iloc[last_idx]) else 50.0
    v_d_hist = float(d_macd_h.iloc[last_idx]) if not np.isnan(d_macd_h.iloc[last_idx]) else 0.0

    d_bullish_votes = 0
    d_bearish_votes = 0
    if curr_close > v_d_sma20:
        d_bullish_votes += 1
    else:
        d_bearish_votes += 1

    if v_d_sma50 and curr_close > v_d_sma50:
        d_bullish_votes += 1
    elif v_d_sma50:
        d_bearish_votes += 1

    if v_d_rsi > 55.0:
        d_bullish_votes += 1
    elif v_d_rsi < 45.0:
        d_bearish_votes += 1

    if v_d_hist > 0:
        d_bullish_votes += 1
    elif v_d_hist < 0:
        d_bearish_votes += 1

    daily_trend = "BULLISH" if d_bullish_votes >= 3 else ("BEARISH" if d_bearish_votes >= 3 else "NEUTRAL")

    # 3. Volume Profile Analysis (60-day)
    vp = compute_volume_profile(daily_df, lookback_bars=60)

    # 4. Multi-Timeframe Alignment & Contradictions
    agreements: List[str] = []
    contradictions: List[str] = []

    weekly_trend = weekly_info.get("weekly_trend", "NEUTRAL")

    if weekly_trend == daily_trend and weekly_trend in ["BULLISH", "BEARISH"]:
        agreements.append(f"Full trend alignment: Weekly ({weekly_trend}) confirms Daily ({daily_trend}).")
        alignment_status = f"FULL_{weekly_trend}"
        conviction_modifier = 1.0
    elif daily_trend == "BULLISH" and weekly_trend == "BEARISH":
        contradictions.append("Daily bullish bounce contradicts prevailing weekly downtrend (counter-trend risk).")
        alignment_status = "CONTRADICTORY"
        conviction_modifier = 0.55
    elif daily_trend == "BEARISH" and weekly_trend == "BULLISH":
        contradictions.append("Daily pullback into higher-timeframe weekly uptrend (potential dip or distribution).")
        alignment_status = "CONTRADICTORY"
        conviction_modifier = 0.65
    else:
        agreements.append(f"Partial alignment: Weekly is {weekly_trend}, Daily is {daily_trend}.")
        alignment_status = f"PARTIAL_{daily_trend}" if daily_trend != "NEUTRAL" else "NEUTRAL"
        conviction_modifier = 0.80

    # Volume profile checks
    if vp.get("status") == "VALID":
        acc = vp.get("acceptance_status")
        poc = vp.get("poc_price")
        vah = vp.get("vah_price")
        val = vp.get("val_price")

        if daily_trend == "BULLISH" and acc == "ABOVE_VALUE_AREA":
            agreements.append(f"Price accepted above 60-day Value Area High (₹{vah}), indicating institutional accumulation.")
        elif daily_trend == "BULLISH" and acc == "BELOW_VALUE_AREA":
            contradictions.append(f"Daily bullish signal is trapped below 60-day Value Area Low (₹{val}); overhead resistance heavy.")
            conviction_modifier *= 0.85
        elif daily_trend == "BEARISH" and acc == "BELOW_VALUE_AREA":
            agreements.append(f"Price accepted below 60-day Value Area Low (₹{val}), confirming breakdown momentum.")
        elif daily_trend == "BEARISH" and acc == "ABOVE_VALUE_AREA":
            contradictions.append(f"Daily bearish signal is trading above 60-day Value Area High (₹{vah}); selling against structural support.")
            conviction_modifier *= 0.85

    return {
        "alignment_status": alignment_status,
        "conviction_modifier": round(conviction_modifier, 2),
        "weekly": weekly_info,
        "daily": {
            "trend": daily_trend,
            "sma20": round(v_d_sma20, 2),
            "sma50": round(v_d_sma50, 2) if v_d_sma50 else None,
            "rsi14": round(v_d_rsi, 2),
            "macd_hist": round(v_d_hist, 4),
        },
        "volume_profile": vp,
        "agreements": agreements,
        "contradictions": contradictions,
    }
