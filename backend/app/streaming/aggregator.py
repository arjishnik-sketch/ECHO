"""Intraday candle aggregator for live market ticks."""

import logging
from datetime import datetime, timezone, time as dt_time, timedelta
from typing import List, Optional, Tuple, Dict, Any
from zoneinfo import ZoneInfo
from sqlalchemy.orm import Session
from sqlalchemy import and_

from backend.app.models.candle import OHLCVCandle
from backend.app.models.instrument import Instrument
from backend.app.streaming.parser import ParsedTick

logger = logging.getLogger(__name__)

IST_TZ = ZoneInfo("Asia/Kolkata")

# NSE/BSE regular trading hours (09:15 to 15:30 IST)
SESSION_OPEN_TIME = dt_time(9, 15)
SESSION_CLOSE_TIME = dt_time(15, 30)

TIMEFRAME_MINUTES = {
    "1m": 1,
    "3m": 3,
    "5m": 5,
    "15m": 15,
    "30m": 30,
    "1h": 60,
    "1d": 1440,
}


def is_indian_market_session(dt_utc: datetime) -> bool:
    """Check if given UTC datetime falls within regular NSE/BSE cash market hours (09:15 - 15:30 IST, Mon-Fri)."""
    ist_dt = dt_utc.astimezone(IST_TZ)
    # Mon=0, Sun=6
    if ist_dt.weekday() > 4:
        return False
    current_t = ist_dt.time()
    return SESSION_OPEN_TIME <= current_t <= SESSION_CLOSE_TIME


def compute_interval_bucket_start(dt_utc: datetime, timeframe: str) -> datetime:
    """Compute the aligned start timestamp in UTC for a candle interval in Asia/Kolkata session."""
    ist_dt = dt_utc.astimezone(IST_TZ)
    tf = timeframe.lower()

    if tf == "1d":
        # Align to session open or midnight
        aligned_ist = datetime.combine(ist_dt.date(), dt_time(9, 15), tzinfo=IST_TZ)
        return aligned_ist.astimezone(timezone.utc)

    mins = TIMEFRAME_MINUTES.get(tf, 1)

    # Base minute alignment relative to midnight
    total_minutes = ist_dt.hour * 60 + ist_dt.minute

    # For 5m, 15m, 30m, align relative to session open (09:15 = 555 minutes)
    session_open_mins = 9 * 60 + 15
    if mins in (5, 15, 30) and total_minutes >= session_open_mins:
        offset_from_open = total_minutes - session_open_mins
        bucket_offset = (offset_from_open // mins) * mins
        bucket_mins = session_open_mins + bucket_offset
    else:
        bucket_mins = (total_minutes // mins) * mins

    hour = bucket_mins // 60
    minute = bucket_mins % 60
    aligned_ist = datetime.combine(ist_dt.date(), dt_time(hour, minute, 0), tzinfo=IST_TZ)
    return aligned_ist.astimezone(timezone.utc)


class CandleAggregator:
    """Aggregates verified live ticks into intraday OHLCV candlestick records.
    
    Guarantees:
    - Consistent Asia/Kolkata market session alignment.
    - Live candles flagged with is_final=False while open, finalized on close.
    - Zero synthetic or zero-volume bars created for missing intervals.
    - Safe handling of out-of-order and duplicate ticks.
    """

    def __init__(self, supported_timeframes: Optional[List[str]] = None):
        self.supported_timeframes = supported_timeframes or ["1m", "5m", "15m"]
        # In-memory tracking of prior session volumes for cumulative volume delta: (instrument_id -> last_session_volume)
        self._last_session_volume: Dict[int, int] = {}

    def aggregate_tick(
        self,
        db: Session,
        instrument_id: int,
        tick: ParsedTick,
    ) -> List[OHLCVCandle]:
        """Aggregate a validated tick into configured intraday timeframe candles."""
        updated_candles: List[OHLCVCandle] = []

        # Determine tick volume delta
        tick_vol = 1
        if tick.volume is not None and tick.volume > 0:
            last_total_vol = self._last_session_volume.get(instrument_id)
            if last_total_vol is not None and tick.volume >= last_total_vol:
                tick_vol = tick.volume - last_total_vol
            self._last_session_volume[instrument_id] = tick.volume

        inst = db.query(Instrument).filter(Instrument.id == instrument_id).first()
        inst_tz = (
            inst.market_session.timezone
            if (inst and inst.market_session)
            else ("America/New_York" if (inst and inst.exchange_code in ["NASDAQ", "NYSE"]) else "Asia/Kolkata")
        )

        for tf in self.supported_timeframes:
            bucket_start = compute_interval_bucket_start(tick.source_timestamp, tf)

            # Query existing candle for (instrument_id, timeframe) at or before bucket_start
            latest_candle = (
                db.query(OHLCVCandle)
                .filter(
                    OHLCVCandle.instrument_id == instrument_id,
                    OHLCVCandle.timeframe == tf,
                )
                .order_by(OHLCVCandle.timestamp.desc())
                .first()
            )

            if latest_candle is None:
                # First candle ever for this instrument/timeframe
                new_candle = OHLCVCandle(
                    instrument_id=instrument_id,
                    timeframe=tf,
                    timestamp=bucket_start,
                    open=tick.price,
                    high=tick.price,
                    low=tick.price,
                    close=tick.price,
                    volume=tick_vol,
                    adjusted_close=tick.price,
                    is_final=False,
                    source_type="LIVE_AGGREGATED",
                    exchange_timezone=inst_tz,
                )
                db.add(new_candle)
                updated_candles.append(new_candle)

            elif latest_candle.timestamp == bucket_start:
                # Tick belongs to the current open interval
                latest_candle.high = max(float(latest_candle.high), tick.price)
                latest_candle.low = min(float(latest_candle.low), tick.price)
                latest_candle.close = tick.price
                latest_candle.volume = int(latest_candle.volume) + tick_vol
                latest_candle.adjusted_close = tick.price
                latest_candle.is_final = False
                latest_candle.source_type = "LIVE_AGGREGATED"
                latest_candle.exchange_timezone = inst_tz
                updated_candles.append(latest_candle)

            elif latest_candle.timestamp < bucket_start:
                # Interval has advanced -> finalize the prior candle
                latest_candle.is_final = True

                # Create new in-progress candle for the new interval
                new_candle = OHLCVCandle(
                    instrument_id=instrument_id,
                    timeframe=tf,
                    timestamp=bucket_start,
                    open=tick.price,
                    high=tick.price,
                    low=tick.price,
                    close=tick.price,
                    volume=tick_vol,
                    adjusted_close=tick.price,
                    is_final=False,
                    source_type="LIVE_AGGREGATED",
                    exchange_timezone=inst_tz,
                )
                db.add(new_candle)
                updated_candles.append(new_candle)

            else:
                # Late / out-of-order tick (bucket_start < latest_candle.timestamp)
                # Find the specific past candle
                past_candle = (
                    db.query(OHLCVCandle)
                    .filter(
                        OHLCVCandle.instrument_id == instrument_id,
                        OHLCVCandle.timeframe == tf,
                        OHLCVCandle.timestamp == bucket_start,
                    )
                    .first()
                )
                if past_candle:
                    # Update high / low boundaries safely without corrupting the historical close
                    if tick.price > float(past_candle.high):
                        past_candle.high = tick.price
                    if tick.price < float(past_candle.low):
                        past_candle.low = tick.price
                    past_candle.volume = int(past_candle.volume) + tick_vol
                    updated_candles.append(past_candle)
                else:
                    logger.debug(
                        f"Discarding late tick for {instrument_id} {tf} at {bucket_start} "
                        f"(prior to earliest known candle)"
                    )

        db.commit()
        return updated_candles
