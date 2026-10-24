"""Candlestick storage and retrieval service."""

import logging
from datetime import datetime, timezone
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert

from backend.app.models.instrument import Instrument
from backend.app.models.candle import OHLCVCandle
from backend.app.schemas.candle import CandleData, CandlesResponse, CandleResponseMetadata
from backend.app.core.errors import ResourceNotFoundException
from backend.app.providers.factory import get_data_provider

logger = logging.getLogger(__name__)


def get_cached_candles(
    db: Session,
    instrument_id: int,
    timeframe: str,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    limit: int = 500,
) -> List[OHLCVCandle]:
    """Retrieve persisted candles from PostgreSQL."""
    q = (
        db.query(OHLCVCandle)
        .filter(
            OHLCVCandle.instrument_id == instrument_id,
            OHLCVCandle.timeframe == timeframe,
        )
    )
    if start_date:
        q = q.filter(OHLCVCandle.timestamp >= start_date)
    if end_date:
        q = q.filter(OHLCVCandle.timestamp <= end_date)

    return q.order_by(OHLCVCandle.timestamp.asc()).limit(limit).all()


def upsert_candles(
    db: Session,
    instrument_id: int,
    timeframe: str,
    candles: List[CandleData],
    exchange_timezone: Optional[str] = None,
) -> int:
    """Store candles in PostgreSQL, deduplicating on (instrument_id, timeframe, timestamp)."""
    if not candles:
        return 0

    inserted_count = 0
    records = []
    for c in candles:
        records.append({
            "instrument_id": instrument_id,
            "timeframe": timeframe,
            "timestamp": c.timestamp,
            "open": c.open,
            "high": c.high,
            "low": c.low,
            "close": c.close,
            "volume": c.volume,
            "adjusted_close": c.adjusted_close,
            "is_final": True,
            "exchange_timezone": exchange_timezone,
        })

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
) -> CandlesResponse:
    """Retrieve candles for an instrument, querying provider if cache is empty."""
    inst = db.query(Instrument).filter(Instrument.id == instrument_id).first()
    if not inst:
        raise ResourceNotFoundException("Instrument", instrument_id)

    # 1. Check local cache
    cached = get_cached_candles(db, instrument_id, timeframe, start_date, end_date, limit)

    # 2. If empty or insufficient count, fetch from provider
    provider = get_data_provider()
    provider_info = provider.get_provider_info()

    if not cached or len(cached) < min(limit, 100):
        logger.info(f"Fetching real market data for {inst.provider_ticker} ({timeframe}) from {provider_info.provider_id}")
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
            cached = get_cached_candles(db, instrument_id, timeframe, start_date, end_date, limit)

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
            data_freshness=provider_info.data_freshness.value,
            is_live_feed=False,
            freshness_explanation=provider_info.freshness_explanation,
            provider_source=provider_info.name,
            start_date=candle_items[0].timestamp if candle_items else None,
            end_date=candle_items[-1].timestamp if candle_items else None,
        ),
        candles=candle_items,
    )
