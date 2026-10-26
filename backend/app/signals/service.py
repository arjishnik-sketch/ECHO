"""Signal orchestration and universe evaluation service."""

import logging
from datetime import datetime, timezone
from typing import List, Optional
from sqlalchemy.orm import Session

from backend.app.models.instrument import Instrument
from backend.app.services.instrument_service import get_instrument_by_id
from backend.app.services.candle_service import get_instrument_candles
from backend.app.analysis.feature_extractor import extract_features_dataframe
from backend.app.analogue.service import search_analogues, _candles_to_dataframe
from backend.app.signals.engine import DeterministicSignalEngine
from backend.app.signals.schemas import SignalPayload, SignalListResponse, SignalDirection

logger = logging.getLogger(__name__)

_engine = DeterministicSignalEngine()


def get_instrument_signal(
    db: Session,
    instrument_id: int,
    timeframe: str = "1d",
    as_of: Optional[datetime] = None,
) -> SignalPayload:
    """Generate explainable deterministic signal for a single instrument."""
    inst = get_instrument_by_id(db, instrument_id)
    candles_res = get_instrument_candles(db, instrument_id, timeframe=timeframe, limit=500)
    df = _candles_to_dataframe(candles_res)

    if as_of:
        as_of_utc = as_of if as_of.tzinfo else as_of.replace(tzinfo=timezone.utc)
        df = df[df["timestamp"] <= as_of_utc].reset_index(drop=True)

    min_required = 50
    if len(df) < min_required:
        return _engine.evaluate(
            instrument_id=inst.id,
            symbol=inst.symbol,
            exchange_code=inst.exchange_code,
            timeframe=timeframe,
            df=df,
            features_df=None,
            data_source=candles_res.metadata.provider_source,
            data_freshness=candles_res.metadata.data_freshness,
        )

    _, features_df = extract_features_dataframe(df, min_bars=min_required)

    # Optional analogue forecast
    analogue_forecast_dict = None
    try:
        _, forecast_res, _ = search_analogues(
            db=db,
            instrument_id=inst.id,
            timeframe=timeframe,
            as_of=as_of,
            cross_instrument=False,
            min_similarity=0.55,
            top_k=15,
        )
        analogue_forecast_dict = forecast_res.model_dump()
    except Exception as exc:
        logger.warning(f"Could not retrieve analogue forecast for signal on {inst.symbol}: {exc}")

    return _engine.evaluate(
        instrument_id=inst.id,
        symbol=inst.symbol,
        exchange_code=inst.exchange_code,
        timeframe=timeframe,
        df=df,
        features_df=features_df,
        data_source=candles_res.metadata.provider_source,
        data_freshness=candles_res.metadata.data_freshness,
        analogue_forecast=analogue_forecast_dict,
    )


def get_universe_signals(
    db: Session,
    market: Optional[str] = None,
    direction: Optional[SignalDirection] = None,
    timeframe: str = "1d",
) -> SignalListResponse:
    """Evaluate signals across all active instruments in universe."""
    query = db.query(Instrument).filter(Instrument.is_active.is_(True))
    if market:
        query = query.filter(Instrument.exchange_code == market.upper())

    instruments = query.order_by(Instrument.id.asc()).all()

    signals: List[SignalPayload] = []
    for inst in instruments:
        try:
            sig = get_instrument_signal(db, inst.id, timeframe=timeframe)
            if direction and sig.direction != direction:
                continue
            signals.append(sig)
        except Exception as exc:
            logger.error(f"Error computing signal for {inst.symbol}: {exc}")

    return SignalListResponse(
        total=len(signals),
        items=signals,
    )
