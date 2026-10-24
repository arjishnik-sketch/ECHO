"""Candlestick storage and retrieval service."""

import math
import logging
from datetime import datetime, timezone
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert

from backend.app.models.instrument import Instrument
from backend.app.models.candle import OHLCVCandle
from backend.app.schemas.candle import CandleData, CandlesResponse, CandleResponseMetadata
from backend.app.core.errors import ResourceNotFoundException
from backend.app.core.config import settings
from backend.app.providers.factory import get_data_provider

logger = logging.getLogger(__name__)


def get_cached_candles(
    db: Session,
    instrument_id: int,
    timeframe: str,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    limit: int = 500,
    final_only: bool = True,
) -> List[OHLCVCandle]:
    """Retrieve persisted candles from PostgreSQL, excluding incomplete bars by default."""
    q = (
        db.query(OHLCVCandle)
        .filter(
            OHLCVCandle.instrument_id == instrument_id,
            OHLCVCandle.timeframe == timeframe,
        )
    )
    if final_only:
        q = q.filter(OHLCVCandle.is_final.is_(True))
    if start_date:
        q = q.filter(OHLCVCandle.timestamp >= start_date)
    if end_date:
        q = q.filter(OHLCVCandle.timestamp <= end_date)

    return q.order_by(OHLCVCandle.timestamp.asc()).limit(limit).all()


def is_valid_candle(c: CandleData) -> bool:
    """Verify mathematical invariants and valid numerical ranges for a candle."""
    if c is None:
        return False
    prices = [c.open, c.high, c.low, c.close]
    for p in prices:
        if p is None or math.isnan(p) or math.isinf(p) or p <= 0:
            return False
    if c.high < c.low or c.high < c.open or c.high < c.close or c.low > c.open or c.low > c.close:
        return False
    if c.volume is None or c.volume < 0:
        return False
    return True


def upsert_candles(
    db: Session,
    instrument_id: int,
    timeframe: str,
    candles: List[CandleData],
    exchange_timezone: Optional[str] = None,
) -> int:
    """Store candles in PostgreSQL, validating invariants and deduplicating on (instrument_id, timeframe, timestamp)."""
    if not candles:
        return 0

    records = []
    for c in candles:
        if not is_valid_candle(c):
            logger.warning(
                f"Skipping invalid candle for inst {instrument_id} at {getattr(c, 'timestamp', 'unknown')}: "
                f"O={c.open}, H={c.high}, L={c.low}, C={c.close}, V={c.volume}"
            )
            continue

        records.append({
            "instrument_id": instrument_id,
            "timeframe": timeframe,
            "timestamp": c.timestamp,
            "open": c.open,
            "high": c.high,
            "low": c.low,
            "close": c.close,
            "volume": c.volume,
            "adjusted_close": c.adjusted_close if c.adjusted_close is not None and not math.isnan(c.adjusted_close) else None,
            "is_final": True,
            "exchange_timezone": exchange_timezone,
        })

    if not records:
        return 0

    # Use PostgreSQL INSERT ... ON CONFLICT DO UPDATE
    stmt = insert(OHLCVCandle).values(records)
    stmt = stmt.on_conflict_do_update(
        constraint="uq_candle_inst_tf_ts",
        set_={
            "open": stmt.excluded.open,
            "high": stmt.excluded.high,
            "low": stmt.excluded.low,
            "close": stmt.excluded.close,
            "volume": stmt.excluded.volume,
            "adjusted_close": stmt.excluded.adjusted_close,
            "is_final": stmt.excluded.is_final,
        },
    )
    db.execute(stmt)
    db.commit()
    return len(records)


def get_instrument_candles(
    db: Session,
    instrument_id: int,
    timeframe: str = "1d",
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    limit: int = 500,
    provider_code: Optional[str] = None,
    final_only: bool = True,
) -> CandlesResponse:
    """Retrieve candles for an instrument, querying provider if cache is empty."""
    inst = db.query(Instrument).filter(Instrument.id == instrument_id).first()
    if not inst:
        raise ResourceNotFoundException("Instrument", instrument_id)

    # 1. Check local cache
    cached = get_cached_candles(db, instrument_id, timeframe, start_date, end_date, limit, final_only=final_only)

    # 2. Determine requested provider and handle global symbol boundaries
    target_code = (provider_code or settings.ECHO_DATA_PROVIDER).lower()
    provider = get_data_provider(target_code)
    provider_info = provider.get_provider_info()

    provider_source = provider_info.name
    freshness_explanation = provider_info.freshness_explanation
    data_freshness = provider_info.data_freshness.value

    # Check if target provider supports this instrument's exchange
    if target_code == "samco" and inst.exchange_code.upper() not in ["NSE", "BSE"]:
        logger.info(
            f"Samco does not support global exchange '{inst.exchange_code}'. "
            f"Routing {inst.symbol} cleanly to Yahoo Finance."
        )
        provider = get_data_provider("yfinance")
        provider_info = provider.get_provider_info()
        provider_source = f"Yahoo Finance (Global Fallback for {inst.exchange_code})"
        freshness_explanation = (
            f"Samco Trade API only supports NSE and BSE cash equities. "
            f"Global symbol {inst.symbol} ({inst.exchange_code}) was cleanly routed to Yahoo Finance research fallback."
        )
        data_freshness = provider_info.data_freshness.value
    elif target_code == "samco" and not provider_info.capabilities.realtime_streaming:
        # Samco credentials missing
        if not cached:
            logger.info("Samco credentials missing; falling back to Yahoo Finance for historical candles.")
            provider = get_data_provider("yfinance")
            provider_info = provider.get_provider_info()
            provider_source = "Yahoo Finance (Credentials Missing Fallback)"
            freshness_explanation = (
                "Samco Trade API credentials are not configured in environment. "
                "Historical candles were cleanly loaded from Yahoo Finance research fallback."
            )
            data_freshness = provider_info.data_freshness.value

    if not cached or len(cached) < min(limit, 100):
        logger.info(f"Fetching real market data for {inst.provider_ticker} ({timeframe}) from {provider_info.provider_id}")
        try:
            fresh_candles = provider.get_historical_candles(
                symbol=inst.symbol,
                exchange=inst.exchange_code,
                timeframe=timeframe,
                start_date=start_date,
                end_date=end_date,
                limit=limit,
            )
            if fresh_candles:
                timezone_name = inst.market_session.timezone if inst.market_session else "UTC"
                upsert_candles(db, inst.id, timeframe, fresh_candles, exchange_timezone=timezone_name)
                cached = get_cached_candles(db, instrument_id, timeframe, start_date, end_date, limit, final_only=final_only)
        except Exception as exc:
            logger.warning(f"Provider {provider_info.provider_id} candle fetch failed for {inst.symbol}: {exc}")
            if not cached:
                # If target provider failed, attempt yfinance fallback as safety
                if target_code != "yfinance":
                    try:
                        fallback_prov = get_data_provider("yfinance")
                        fresh_candles = fallback_prov.get_historical_candles(
                            symbol=inst.symbol,
                            exchange=inst.exchange_code,
                            timeframe=timeframe,
                            start_date=start_date,
                            end_date=end_date,
                            limit=limit,
                        )
                        if fresh_candles:
                            timezone_name = inst.market_session.timezone if inst.market_session else "UTC"
                            upsert_candles(db, inst.id, timeframe, fresh_candles, exchange_timezone=timezone_name)
                            cached = get_cached_candles(db, instrument_id, timeframe, start_date, end_date, limit, final_only=final_only)
                            provider_source = "Yahoo Finance (Fallback)"
                            freshness_explanation = f"Primary provider failed ({exc}); historical data loaded via Yahoo Finance fallback."
                    except Exception as fb_exc:
                        logger.error(f"Fallback candle fetch also failed: {fb_exc}")

    # 3. Format response
    candle_items = [
        CandleData(
            timestamp=c.timestamp,
            open=float(c.open),
            high=float(c.high),
            low=float(c.low),
            close=float(c.close),
            volume=int(c.volume),
            adjusted_close=float(c.adjusted_close) if c.adjusted_close is not None else None,
        )
        for c in cached
    ]

    return CandlesResponse(
        metadata=CandleResponseMetadata(
            instrument_id=inst.id,
            symbol=inst.symbol,
            exchange=inst.exchange_code,
            timeframe=timeframe,
            total_candles=len(candle_items),
            data_freshness=data_freshness,
            is_live_feed=False,
            freshness_explanation=freshness_explanation,
            provider_source=provider_source,
            start_date=candle_items[0].timestamp if candle_items else None,
            end_date=candle_items[-1].timestamp if candle_items else None,
        ),
        candles=candle_items,
    )
