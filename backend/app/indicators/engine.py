"""Live indicator engine computing verified technical indicators from OHLCV data."""

import logging
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any, Tuple
import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from backend.app.models.instrument import Instrument
from backend.app.models.candle import OHLCVCandle
from backend.app.schemas.provider import FeedStatus
from backend.app.schemas.streaming import LiveIndicatorRead
from backend.app.core.errors import ResourceNotFoundException

logger = logging.getLogger(__name__)


def calculate_sma(series: pd.Series, period: int) -> pd.Series:
    """Calculate Simple Moving Average over `period` bars.
    
    Returns NaN for bars before the warm-up period.
    """
    if len(series) < period:
        return pd.Series(np.nan, index=series.index)
    return series.rolling(window=period, min_periods=period).mean()


def calculate_ema(series: pd.Series, period: int) -> pd.Series:
    """Calculate Exponential Moving Average over `period` bars with standard alpha = 2 / (period + 1).
    
    Initial seed value is the SMA of the first `period` bars.
    """
    if len(series) < period:
        return pd.Series(np.nan, index=series.index)
    # pandas ewm with adjust=False matches standard technical analysis EMA formula
    return series.ewm(span=period, adjust=False, min_periods=period).mean()


def calculate_rsi(close_series: pd.Series, period: int = 14) -> pd.Series:
    """Calculate Relative Strength Index (RSI) using Wilder's exponential smoothing.
    
    Formula:
      RS = Average Gain / Average Loss
      RSI = 100 - (100 / (1 + RS))
    Requires at least period + 1 bars.
    """
    if len(close_series) <= period:
        return pd.Series(np.nan, index=close_series.index)

    delta = close_series.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)

    # Wilder's smoothing is equivalent to ewm with alpha = 1 / period
    avg_gain = gain.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()

    rs = avg_gain / avg_loss
    rsi = 100.0 - (100.0 / (1.0 + rs))

    # Boundary conditions
    rsi[avg_loss == 0] = 100.0
    rsi[(avg_gain == 0) & (avg_loss == 0)] = 50.0

    return rsi


def calculate_macd(
    close_series: pd.Series,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> Tuple[pd.Series, pd.Series, pd.Series]:
    """Calculate Moving Average Convergence Divergence (MACD).
    
    MACD Line = EMA(fast) - EMA(slow)
    Signal Line = EMA(MACD Line, signal)
    Histogram = MACD Line - Signal Line
    Requires at least slow + signal bars for full warm-up.
    """
    min_required = slow + signal
    if len(close_series) < min_required:
        empty = pd.Series(np.nan, index=close_series.index)
        return empty, empty, empty

    ema_fast = calculate_ema(close_series, fast)
    ema_slow = calculate_ema(close_series, slow)
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False, min_periods=signal).mean()
    histogram = macd_line - signal_line

    return macd_line, signal_line, histogram


def calculate_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """Calculate Average True Range (ATR) over `period` bars.
    
    TR = max(High - Low, |High - Close_prev|, |Low - Close_prev|)
    ATR = Wilder's smoothing or rolling mean of TR.
    """
    if len(df) < period + 1:
        return pd.Series(np.nan, index=df.index)

    h = df["high"].astype(float)
    l = df["low"].astype(float)
    c_prev = df["close"].shift(1).astype(float)

    tr1 = h - l
    tr2 = (h - c_prev).abs()
    tr3 = (l - c_prev).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

    # Wilder's smoothing for ATR
    atr = tr.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    return atr


def calculate_relative_volume(volume_series: pd.Series, window: int = 20) -> pd.Series:
    """Calculate Relative Volume against rolling baseline of prior bars excluding current bar.
    
    Formula: volume_t / mean(volume_{t-window} ... volume_{t-1})
    """
    if len(volume_series) <= window:
        return pd.Series(np.nan, index=volume_series.index)

    baseline = volume_series.shift(1).rolling(window=window, min_periods=window // 2).mean()
    rel_vol = pd.Series(np.nan, index=volume_series.index)
    valid = (baseline > 0) & (~volume_series.isna())
    rel_vol[valid] = volume_series[valid] / baseline[valid]
    return rel_vol


def calculate_intraday_vwap(df: pd.DataFrame) -> pd.Series:
    """Calculate Volume Weighted Average Price (VWAP) reset daily per session.
    
    VWAP = cumsum(Typical Price * Volume) / cumsum(Volume)
    Typical Price = (High + Low + Close) / 3
    """
    if df.empty or "volume" not in df.columns:
        return pd.Series(np.nan, index=df.index)

    ts = pd.to_datetime(df["timestamp"])
    h = df["high"].astype(float)
    l = df["low"].astype(float)
    c = df["close"].astype(float)
    v = df["volume"].astype(float)

    typical_price = (h + l + c) / 3.0
    tp_vol = typical_price * v

    # Group by session date
    session_dates = ts.dt.date

    cum_tp_vol = tp_vol.groupby(session_dates).cumsum()
    cum_vol = v.groupby(session_dates).cumsum()

    vwap = pd.Series(np.nan, index=df.index)
    valid = cum_vol > 0
    vwap[valid] = cum_tp_vol[valid] / cum_vol[valid]
    return vwap


class LiveIndicatorEngine:
    """Calculates and serves verified technical indicators from stored candles and live ticks."""

    @staticmethod
    def compute_indicators(
        db: Session,
        instrument_id: int,
        timeframe: str = "1d",
        lookback_bars: int = 300,
        provider_override: Optional[str] = None,
    ) -> LiveIndicatorRead:
        """Compute all supported indicators for an instrument and timeframe."""
        inst = db.query(Instrument).filter(Instrument.id == instrument_id).first()
        if not inst:
            raise ResourceNotFoundException("Instrument", instrument_id)

        # Retrieve candles ordered ascending (finalized only for indicators to avoid lookahead/partial-bar bias)
        candles = (
            db.query(OHLCVCandle)
            .filter(
                OHLCVCandle.instrument_id == instrument_id,
                OHLCVCandle.timeframe == timeframe,
                OHLCVCandle.is_final.is_(True),
            )
            .order_by(OHLCVCandle.timestamp.asc())
            .all()
        )

        now_utc = datetime.now(timezone.utc)
        calculation_ts = now_utc

        if not candles:
            return LiveIndicatorRead(
                instrument_id=inst.id,
                symbol=inst.symbol,
                exchange_code=inst.exchange_code,
                timeframe=timeframe,
                calculation_timestamp=calculation_ts,
                source_timestamp=None,
                provider="none",
                feed_status=FeedStatus.UNAVAILABLE,
                warmup_status={"available_bars": 0},
                notes="No historical or live candlestick data available for this instrument.",
            )

        # Convert to pandas DataFrame
        records = [
            {
                "timestamp": c.timestamp,
                "open": float(c.open),
                "high": float(c.high),
                "low": float(c.low),
                "close": float(c.close),
                "volume": int(c.volume),
                "is_final": c.is_final,
                "source_type": getattr(c, "source_type", "HISTORICAL"),
            }
            for c in candles
        ]
        df = pd.DataFrame(records)

        # Limit to lookback_bars for processing efficiency
        if len(df) > lookback_bars:
            df = df.iloc[-lookback_bars:].reset_index(drop=True)

        close = df["close"].astype(float)
        vol = df["volume"].astype(float)
        n_bars = len(df)
        last_row = df.iloc[-1]
        source_ts = last_row["timestamp"]
        last_source_type = last_row["source_type"]

        # Feed mode determination
        latency_sec = (now_utc - source_ts).total_seconds()
        if last_source_type == "LIVE_AGGREGATED":
            feed_mode = FeedStatus.REAL_TIME if latency_sec <= 120.0 else FeedStatus.STALE
            active_provider = provider_override or "samco"
        elif last_source_type == "DELAYED":
            feed_mode = FeedStatus.DELAYED
            active_provider = "yfinance"
        else:
            feed_mode = FeedStatus.HISTORICAL
            active_provider = inst.data_source.name if inst.data_source else "yfinance"

        # Calculate indicators
        sma_20_series = calculate_sma(close, 20)
        sma_50_series = calculate_sma(close, 50)
        sma_200_series = calculate_sma(close, 200)

        ema_12_series = calculate_ema(close, 12)
        ema_26_series = calculate_ema(close, 26)
        ema_50_series = calculate_ema(close, 50)

        rsi_14_series = calculate_rsi(close, 14)
        macd_line_s, macd_sig_s, macd_hist_s = calculate_macd(close, fast=12, slow=26, signal=9)
        atr_14_series = calculate_atr(df, 14)
        rel_vol_series = calculate_relative_volume(vol, 20)

        # VWAP (applicable for intraday: 1m, 5m, 15m, 30m, 1h)
        is_intraday = timeframe.lower() in ("1m", "3m", "5m", "15m", "30m", "1h")
        vwap_series = calculate_intraday_vwap(df) if is_intraday else pd.Series(np.nan, index=df.index)

        def safe_last(s: pd.Series) -> Optional[float]:
            if s.empty:
                return None
            val = s.iloc[-1]
            if pd.isna(val) or np.isinf(val):
                return None
            return round(float(val), 4)

        # Build warmup status map
        warmup = {
            "sma_20": n_bars >= 20,
            "sma_50": n_bars >= 50,
            "sma_200": n_bars >= 200,
            "ema_12": n_bars >= 12,
            "ema_26": n_bars >= 26,
            "ema_50": n_bars >= 50,
            "rsi_14": n_bars >= 15,
            "macd": n_bars >= 35,
            "atr_14": n_bars >= 15,
            "relative_volume_20": n_bars >= 21,
            "vwap": is_intraday and (n_bars >= 1),
        }

        notes_list = []
        if not all(warmup.values()):
            unwarmed = [k for k, v in warmup.items() if not v and k != "vwap"]
            if unwarmed:
                notes_list.append(f"Warm-up incomplete for: {', '.join(unwarmed)} ({n_bars} bars available)")

        if provider_override and provider_override.lower() == "samco" and last_source_type != "LIVE_AGGREGATED":
            notes_list.append("Candles sourced from historical storage; Samco live stream not active.")

        notes = " • ".join(notes_list) if notes_list else None

        return LiveIndicatorRead(
            instrument_id=inst.id,
            symbol=inst.symbol,
            exchange_code=inst.exchange_code,
            timeframe=timeframe,
            calculation_timestamp=calculation_ts,
            source_timestamp=source_ts,
            provider=active_provider,
            feed_status=feed_mode,
            sma_20=safe_last(sma_20_series),
            sma_50=safe_last(sma_50_series),
            sma_200=safe_last(sma_200_series),
            ema_12=safe_last(ema_12_series),
            ema_26=safe_last(ema_26_series),
            ema_50=safe_last(ema_50_series),
            rsi_14=safe_last(rsi_14_series),
            macd_line=safe_last(macd_line_s),
            macd_signal=safe_last(macd_sig_s),
            macd_hist=safe_last(macd_hist_s),
            atr_14=safe_last(atr_14_series),
            relative_volume_20=safe_last(rel_vol_series),
            vwap=safe_last(vwap_series) if is_intraday else None,
            warmup_status=warmup,
            notes=notes,
        )
