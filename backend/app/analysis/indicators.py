"""Mathematical indicator and feature calculation library for ECHO Intelligence."""

import logging
from typing import List, Optional, Tuple
import numpy as np
import pandas as pd

from backend.app.core.errors import InvalidCandleDataException, InsufficientHistoryException

logger = logging.getLogger(__name__)


def validate_ohlcv_dataframe(df: pd.DataFrame, min_bars: int = 1) -> pd.DataFrame:
    """Validate DataFrame integrity, column names, timestamp ordering, and price consistency."""
    required_cols = {"timestamp", "open", "high", "low", "close", "volume"}
    missing = required_cols - set(df.columns)
    if missing:
        raise InvalidCandleDataException(f"DataFrame is missing required columns: {missing}")

    if len(df) < min_bars:
        raise InsufficientHistoryException("OHLCV", len(df), min_bars)

    # Sort strictly by timestamp ascending
    df_sorted = df.sort_values("timestamp").reset_index(drop=True).copy()

    # Verify no strictly negative prices
    price_cols = ["open", "high", "low", "close"]
    for col in price_cols:
        if (df_sorted[col] <= 0).any():
            raise InvalidCandleDataException(f"Non-positive prices found in column '{col}'")

    # Verify High >= Low consistency
    invalid_ranges = df_sorted[df_sorted["high"] < df_sorted["low"]]
    if not invalid_ranges.empty:
        raise InvalidCandleDataException(
            f"Found {len(invalid_ranges)} candle(s) where High < Low.",
            details={"timestamps": invalid_ranges["timestamp"].head(3).tolist()},
        )

    return df_sorted


def compute_multi_window_returns(
    df: pd.DataFrame,
    windows: Tuple[int, ...] = (1, 3, 5, 10, 20),
) -> pd.DataFrame:
    """Compute percentage price returns over multiple lookback horizons.
    
    Returns are scale-invariant: (close_t - close_{t-w}) / close_{t-w}.
    """
    out = pd.DataFrame(index=df.index)
    close = df["close"].astype(float)

    for w in windows:
        # Avoid division by zero
        prev = close.shift(w)
        ret = (close - prev) / prev
        out[f"ret_{w}"] = ret

    return out


def compute_relative_volume(
    df: pd.DataFrame,
    window: int = 20,
) -> pd.Series:
    """Compute volume relative to rolling baseline.
    
    Formula: volume_t / mean(volume_{t-window} ... volume_{t-1}).
    Shifting by 1 ensures baseline reflects prior history without current bar leakage.
    Returns NaN if baseline volume is zero or unavailable.
    """
    vol = df["volume"].astype(float)
    # Rolling mean of past `window` bars excluding current bar
    baseline = vol.shift(1).rolling(window=window, min_periods=window // 2).mean()

    # Zero or missing baseline produces NaN, not zero
    rel_vol = pd.Series(np.nan, index=df.index, name="rel_volume")
    valid_mask = (baseline > 0) & (~vol.isna())
    rel_vol[valid_mask] = vol[valid_mask] / baseline[valid_mask]

    return rel_vol


def compute_volume_surprise(
    df: pd.DataFrame,
    window: int = 20,
) -> pd.Series:
    """Standardized volume surprise (Z-score) relative to rolling history.
    
    Formula: (volume_t - mean_V) / std_V.
    """
    vol = df["volume"].astype(float)
    rolling_mean = vol.shift(1).rolling(window=window, min_periods=window // 2).mean()
    rolling_std = vol.shift(1).rolling(window=window, min_periods=window // 2).std(ddof=1)

    surprise = pd.Series(np.nan, index=df.index, name="volume_surprise")
    valid_mask = (rolling_std > 0) & (~rolling_mean.isna()) & (~vol.isna())
    surprise[valid_mask] = (vol[valid_mask] - rolling_mean[valid_mask]) / rolling_std[valid_mask]

    return surprise


def compute_rolling_volatility(
    df: pd.DataFrame,
    window: int = 20,
) -> pd.Series:
    """Compute rolling standard deviation of 1-bar log returns.
    
    Formula: std(ln(close_t / close_{t-1})) over `window` periods.
    """
    close = df["close"].astype(float)
    log_ret = np.log(close / close.shift(1))
    vol = log_ret.rolling(window=window, min_periods=window // 2).std(ddof=1)
    vol.name = "volatility"
    return vol


def compute_candle_ratios(df: pd.DataFrame) -> pd.DataFrame:
    """Compute candle body, upper wick, and lower wick ratios normalized by bar range.
    
    Body ratio: |close - open| / (high - low)
    Upper wick ratio: (high - max(open, close)) / (high - low)
    Lower wick ratio: (min(open, close) - low) / (high - low)
    """
    o = df["open"].astype(float)
    h = df["high"].astype(float)
    l = df["low"].astype(float)
    c = df["close"].astype(float)

    total_range = h - l
    out = pd.DataFrame(index=df.index)

    # Initialize with NaNs
    out["body_ratio"] = np.nan
    out["upper_wick_ratio"] = np.nan
    out["lower_wick_ratio"] = np.nan

    valid_range = total_range > 0

    body = np.abs(c - o)
    upper_wick = h - np.maximum(o, c)
    lower_wick = np.minimum(o, c) - l

    out.loc[valid_range, "body_ratio"] = np.clip(body[valid_range] / total_range[valid_range], 0.0, 1.0)
    out.loc[valid_range, "upper_wick_ratio"] = np.clip(upper_wick[valid_range] / total_range[valid_range], 0.0, 1.0)
    out.loc[valid_range, "lower_wick_ratio"] = np.clip(lower_wick[valid_range] / total_range[valid_range], 0.0, 1.0)

    # Zero range candle (Doji with flat high=low)
    flat_mask = total_range == 0
    out.loc[flat_mask, "body_ratio"] = 0.0
    out.loc[flat_mask, "upper_wick_ratio"] = 0.0
    out.loc[flat_mask, "lower_wick_ratio"] = 0.0

    return out


def compute_moving_average_relationships(
    df: pd.DataFrame,
    windows: Tuple[int, ...] = (20, 50, 200),
) -> pd.DataFrame:
    """Compute percentage distances between closing price and simple moving averages,
    as well as MA slope/ribbon relationship.
    """
    close = df["close"].astype(float)
    out = pd.DataFrame(index=df.index)

    smas = {}
    for w in windows:
        if len(df) >= w:
            sma = close.rolling(window=w, min_periods=w).mean()
            smas[w] = sma
            out[f"dist_sma{w}"] = (close - sma) / sma
        else:
            out[f"dist_sma{w}"] = np.nan

    # Ribbon between shortest and intermediate MA if both present
    if 20 in smas and 50 in smas:
        out["sma_ribbon_20_50"] = (smas[20] - smas[50]) / smas[50]
    else:
        out["sma_ribbon_20_50"] = np.nan

    return out


def compute_atr(
    df: pd.DataFrame,
    period: int = 14,
) -> pd.Series:
    """Calculate Average True Range (ATR) over `period` bars.
    
    TR = max(high - low, |high - close_{t-1}|, |low - close_{t-1}|).
    """
    h = df["high"].astype(float)
    l = df["low"].astype(float)
    c_prev = df["close"].shift(1).astype(float)

    tr1 = h - l
    tr2 = (h - c_prev).abs()
    tr3 = (l - c_prev).abs()

    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = tr.rolling(window=period, min_periods=period).mean()
    atr.name = "atr"
    return atr


def compute_atr_normalized_movement(
    df: pd.DataFrame,
    period: int = 14,
) -> pd.DataFrame:
    """Express price movement in units of instrument-specific volatility (ATR).
    
    ATR-normalized bar range: (high - low) / ATR.
    ATR-normalized 1-bar return: (close_t - close_{t-1}) / ATR.
    ATR-normalized 5-bar return: (close_t - close_{t-5}) / ATR.
    """
    atr = compute_atr(df, period=period)
    h = df["high"].astype(float)
    l = df["low"].astype(float)
    c = df["close"].astype(float)

    out = pd.DataFrame(index=df.index)
    valid_atr = (atr > 0) & (~atr.isna())

    out["atr_norm_range"] = np.nan
    out["atr_norm_ret_1"] = np.nan
    out["atr_norm_ret_5"] = np.nan

    out.loc[valid_atr, "atr_norm_range"] = (h[valid_atr] - l[valid_atr]) / atr[valid_atr]
    out.loc[valid_atr, "atr_norm_ret_1"] = (c[valid_atr] - c.shift(1)[valid_atr]) / atr[valid_atr]
    out.loc[valid_atr, "atr_norm_ret_5"] = (c[valid_atr] - c.shift(5)[valid_atr]) / atr[valid_atr]

    return out


def compute_intraday_time_of_day_volume(
    df: pd.DataFrame,
    min_days: int = 3,
) -> pd.Series:
    """Adjust volume for recurring time-of-day profile if intraday timestamps exist.
    
    If daily/weekly data (all bars at 00:00:00), returns standard relative volume.
    """
    ts = pd.to_datetime(df["timestamp"])
    unique_times = ts.dt.time.nunique()

    # If daily or only 1 timestamp per day, fallback to regular relative volume
    if unique_times <= 1:
        return compute_relative_volume(df, window=20)

    # Intraday: compute mean volume for each distinct time slot
    time_key = ts.dt.time
    vol = df["volume"].astype(float)

    # Compute rolling or global mean volume per time bucket
    grouped = df.groupby(time_key)["volume"]
    mean_by_time = grouped.transform("mean")

    tod_vol = pd.Series(np.nan, index=df.index, name="intraday_rel_volume")
    valid = (mean_by_time > 0) & (~vol.isna())
    tod_vol[valid] = vol[valid] / mean_by_time[valid]
    return tod_vol


def compute_broad_market_context(
    stock_df: pd.DataFrame,
    market_df: Optional[pd.DataFrame] = None,
    window: int = 5,
) -> pd.DataFrame:
    """Compute broad-market context and relative strength if benchmark series is available.
    
    If market_df is None or empty, returns empty DataFrame with NaN features.
    """
    out = pd.DataFrame(index=stock_df.index)
    out["mkt_ret_5"] = np.nan
    out["mkt_rel_ret_5"] = np.nan

    if market_df is None or market_df.empty:
        return out

    # Align on timestamp
    mkt = market_df[["timestamp", "close"]].copy()
    mkt["timestamp"] = pd.to_datetime(mkt["timestamp"])
    stock_ts = pd.to_datetime(stock_df["timestamp"])

    merged = pd.merge_asof(
        pd.DataFrame({"timestamp": stock_ts, "stock_close": stock_df["close"].astype(float)}),
        mkt.rename(columns={"close": "mkt_close"}),
        on="timestamp",
        direction="backward",  # Strictly backward to guarantee zero lookahead from future benchmark bars
        tolerance=pd.Timedelta("1d"),
    )

    mkt_ret_5 = (merged["mkt_close"] - merged["mkt_close"].shift(window)) / merged["mkt_close"].shift(window)
    stock_ret_5 = (merged["stock_close"] - merged["stock_close"].shift(window)) / merged["stock_close"].shift(window)

    out["mkt_ret_5"] = mkt_ret_5.values
    out["mkt_rel_ret_5"] = (stock_ret_5 - mkt_ret_5).values
    return out
