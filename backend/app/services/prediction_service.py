"""Prospective prediction generation and ledger persistence service."""

import hashlib
import json
import logging
import uuid
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Tuple, Any
import numpy as np
import pandas as pd
from sqlalchemy.orm import Session
from zoneinfo import ZoneInfo

from backend.app.core.errors import EchoException, ResourceNotFoundException
from backend.app.models.instrument import Instrument
from backend.app.models.candle import OHLCVCandle
from backend.app.models.prediction_ledger import PredictionRecord
from backend.app.schemas.prediction_ledger import (
    PredictionCreateRequest,
    PredictionBatchCreateRequest,
    PredictionRead,
    PredictionListResponse,
)
from backend.app.services.candle_service import get_instrument_candles, get_cached_candles
from backend.app.services.instrument_service import get_instrument_by_id
from backend.app.analogue.service import _candles_to_dataframe, search_analogues
from backend.app.signals.service import get_instrument_signal
from backend.app.signals.schemas import SignalDirection

logger = logging.getLogger(__name__)


class UnsupportedHorizonException(EchoException):
    """Raised when an instrument does not have requisite data resolution for a requested horizon."""
    def __init__(self, symbol: str, horizon: str, reason: str):
        super().__init__(
            message=f"Horizon '{horizon}' cannot be scheduled for {symbol}: {reason}",
            code="UNSUPPORTED_HORIZON",
            status_code=400,
            details={"symbol": symbol, "horizon": horizon, "reason": reason},
        )


def make_json_serializable(obj: Any) -> Any:
    """Recursively convert datetime objects, tuples, and numpy types to standard JSON-safe structures."""
    return json.loads(json.dumps(obj, default=str))


def compute_input_data_hash(df: pd.DataFrame) -> str:
    """Generate deterministic SHA-256 hash of the exact input OHLCV series.
    
    Guarantees immutable cryptographic auditability of data available at forecast time.
    """
    cols = ["timestamp", "open", "high", "low", "close", "volume"]
    sub = df[cols].tail(50).copy()
    sub["timestamp"] = sub["timestamp"].astype(str)
    serialized = json.dumps(sub.to_dict(orient="records"), sort_keys=True)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def calculate_horizon_time_windows(
    input_ts: datetime,
    horizon: str,
    market_timezone_name: str = "Asia/Kolkata",
) -> Tuple[datetime, datetime, datetime]:
    """Calculate prospective time windows (start, end, earliest evaluation).
    
    Returns:
        (forecast_window_start, forecast_window_end, earliest_evaluation_time)
    """
    # Normalize to UTC
    start_utc = input_ts if input_ts.tzinfo else input_ts.replace(tzinfo=timezone.utc)

    if horizon == "15m":
        end_utc = start_utc + timedelta(minutes=15)
        # 5 minute data delivery delay buffer
        earliest_eval = end_utc + timedelta(minutes=5)
    elif horizon == "1h":
        end_utc = start_utc + timedelta(hours=1)
        # 15 minute delivery buffer
        earliest_eval = end_utc + timedelta(minutes=15)
    elif horizon == "1d":
        # Next calendar/trading day forward window
        end_utc = start_utc + timedelta(days=1)
        # Evaluation is eligible after the session close of that day + 30 min buffer
        earliest_eval = end_utc + timedelta(hours=2)
    else:
        # Default fallback
        end_utc = start_utc + timedelta(days=1)
        earliest_eval = end_utc + timedelta(hours=1)

    return start_utc, end_utc, earliest_eval


def create_prospective_prediction(
    db: Session,
    request: PredictionCreateRequest,
    created_by: str = "analyst",
) -> PredictionRecord:
    """Generate and record a prospective prediction into the immutable ledger."""
    # 1. Resolve Instrument
    if request.instrument_id:
        inst = db.query(Instrument).filter(Instrument.id == request.instrument_id).first()
    elif request.symbol:
        q = db.query(Instrument).filter(Instrument.symbol == request.symbol.upper())
        if request.exchange:
            q = q.filter(Instrument.exchange_code == request.exchange.upper())
        inst = q.first()
    else:
        raise EchoException("Must provide instrument_id or symbol to create prediction", code="INVALID_INPUT", status_code=400)

    if not inst:
        raise ResourceNotFoundException("Instrument", request.instrument_id or request.symbol)

    # 1b. Reject Synthetic Instruments from Prospective Prediction Ledger
    if getattr(inst, "is_synthetic", False) or "TEST" in inst.symbol.upper():
        raise EchoException(
            f"Synthetic instrument {inst.symbol} is excluded from prospective prediction generation",
            code="SYNTHETIC_INSTRUMENT_EXCLUDED",
            status_code=400,
        )

    # 2. Check Horizon Eligibility & Data Coverage
    if request.horizon not in ["15m", "1h", "1d"]:
        raise UnsupportedHorizonException(
            symbol=inst.symbol,
            horizon=request.horizon,
            reason=f"Horizon '{request.horizon}' is not supported. Supported horizons: ['15m', '1h', '1d'].",
        )

    tf_map = {"15m": "15m", "1h": "1h", "1d": "1d"}
    candle_tf = tf_map.get(request.horizon, "1d")

    # In Phase 7 audit: finalized candles only to prevent incomplete bar leakage!
    candles_res = get_instrument_candles(db, inst.id, timeframe=candle_tf, limit=250, final_only=True)
    df = _candles_to_dataframe(candles_res)

    min_required = 50
    if len(df) < min_required:
        raise UnsupportedHorizonException(
            symbol=inst.symbol,
            horizon=request.horizon,
            reason=f"Insufficient finalized history ({len(df)} candles found, {min_required} required).",
        )

    # 3. Calculate Immutable Input Data Hash
    data_hash = compute_input_data_hash(df)
    last_candle = df.iloc[-1]
    input_candle_ts = last_candle["timestamp"].to_pydatetime()
    ref_price = float(last_candle["close"])
    engine_ver = request.engine_version or "echo-signal-v1.0.0"

    # Duplicate Prevention: Avoid redundant predictions for identical input candle state & horizon
    if not getattr(request, "allow_duplicate", False):
        existing_pending = (
            db.query(PredictionRecord)
            .filter(
                PredictionRecord.instrument_id == inst.id,
                PredictionRecord.forecast_horizon == request.horizon,
                PredictionRecord.prediction_engine_version == engine_ver,
                PredictionRecord.input_candle_timestamp == input_candle_ts,
                PredictionRecord.status == "PENDING",
            )
            .first()
        )
        if existing_pending:
            logger.info(
                f"Duplicate forecast prevented: Pending prediction {existing_pending.id} already exists for "
                f"{inst.symbol} ({request.horizon}) on input candle {input_candle_ts.isoformat()}."
            )
            return existing_pending

    # 4. Generate Signal & Evidence via Established Service Layer
    signal = get_instrument_signal(db, inst.id, timeframe=candle_tf)

    # Convert direction to ledger enum
    dir_str = signal.direction.value
    if dir_str == SignalDirection.BULLISH.value:
        directional_forecast = "bullish"
    elif dir_str == SignalDirection.BEARISH.value:
        directional_forecast = "bearish"
    elif dir_str == SignalDirection.NEUTRAL.value:
        directional_forecast = "neutral"
    else:
        directional_forecast = "insufficient_evidence"

    # Optional numeric return estimate from analogue distribution
    forecasted_ret = None
    range_low = None
    range_high = None
    analogue_dict = None

    try:
        _, forecast_res, _ = search_analogues(
            db=db,
            instrument_id=inst.id,
            timeframe=candle_tf,
            top_k=15,
            min_similarity=0.60,
        )
        if forecast_res and forecast_res.horizons:
            # Check for 1-day or first available horizon
            h_stat = forecast_res.horizons.get("1") or next(iter(forecast_res.horizons.values()), None)
            if h_stat and h_stat.mean_return is not None:
                forecasted_ret = round(float(h_stat.mean_return), 6)
                if h_stat.quantiles:
                    range_low = float(h_stat.quantiles.get("p25") or 0.0)
                    range_high = float(h_stat.quantiles.get("p75") or 0.0)
            analogue_dict = forecast_res.model_dump()
    except Exception as exc:
        logger.debug(f"Analogue outcome retrieval skipped for {inst.symbol}: {exc}")

    # Evidence Snapshot
    evidence_snapshot = make_json_serializable({
        "signal_direction": signal.direction.value,
        "rule_version": signal.rule_version,
        "evidence_components": [c.model_dump() for c in signal.evidence_components],
        "analogue_summary": signal.analogue_summary,
        "invalidation_conditions": signal.invalidation_conditions,
        "analogue_forecast": analogue_dict,
        "last_5_closes": [float(p) for p in df["close"].tail(5)],
        "last_5_volumes": [int(v) for v in df["volume"].tail(5)],
    })

    now_utc = datetime.now(timezone.utc)
    try:
        tz_obj = ZoneInfo(mkt_tz)
        created_at_mkt_tz_str = now_utc.astimezone(tz_obj).isoformat()
    except Exception:
        created_at_mkt_tz_str = now_utc.isoformat()

    # 5. Determine Prospective Horizon Time Windows
    mkt_tz = inst.market_session.timezone if inst.market_session else "Asia/Kolkata"
    w_start, w_end, earliest_eval = calculate_horizon_time_windows(now_utc, request.horizon, mkt_tz)

    # Composite research score from signal evidence if present
    composite_score = None
    if signal.evidence_components:
        # Sum positive component scores scaled to 0-100
        score_sum = sum(max(0.0, c.score) * 20.0 for c in signal.evidence_components)
        composite_score = min(100.0, round(score_sum, 2))

    # 6. Build and Persist Immutable Prediction Record
    record = PredictionRecord(
        id=str(uuid.uuid4()),
        instrument_id=inst.id,
        symbol=inst.symbol,
        exchange_code=inst.exchange_code,
        market="IN" if inst.exchange_code in ["NSE", "BSE"] else "US",
        timeframe=candle_tf,
        created_at=now_utc,
        market_timezone=mkt_tz,
        created_at_market_tz=created_at_mkt_tz_str,
        forecast_horizon=request.horizon,
        forecast_window_start=w_start,
        forecast_window_end=w_end,
        earliest_evaluation_time=earliest_eval,
        directional_forecast=directional_forecast,
        forecasted_return=forecasted_ret,
        forecasted_range_low=range_low,
        forecasted_range_high=range_high,
        composite_score=composite_score,
        rationale=signal.rationale,
        evidence_snapshot=evidence_snapshot,
        input_candle_timestamp=input_candle_ts,
        input_data_hash=data_hash,
        reference_price=ref_price,
        data_source=candles_res.metadata.provider_source,
        feed_mode=candles_res.metadata.data_freshness.upper(),
        source_timestamp=candles_res.metadata.end_date,
        data_available_at=now_utc,
        feature_engine_version="v1.0.0",
        prediction_engine_version=request.engine_version or "echo-signal-v1.0.0",
        config_version="default-v1",
        status="PENDING",
    )

    db.add(record)
    db.commit()
    db.refresh(record)

    logger.info(
        f"Recorded prospective prediction {record.id} for {inst.symbol} ({request.horizon}): "
        f"Forecast={record.directional_forecast}, EarliestEval={record.earliest_evaluation_time.isoformat()}"
    )

    return record


def batch_create_universe_predictions(
    db: Session,
    request: PredictionBatchCreateRequest,
    created_by: str = "analyst",
) -> List[PredictionRecord]:
    """Batch generate prospective predictions across active universe instruments."""
    q = db.query(Instrument).filter(
        Instrument.is_active.is_(True),
        Instrument.is_synthetic.is_(False),
    )
    if request.exchange.upper() != "ALL":
        q = q.filter(Instrument.exchange_code == request.exchange.upper())
    else:
        if not settings.GLOBAL_MARKET_ENABLED:
            q = q.filter(Instrument.exchange_code.in_(settings.operational_exchanges_list))

    instruments = q.order_by(Instrument.id.asc()).all()
    if request.max_instruments:
        instruments = instruments[:request.max_instruments]

    records: List[PredictionRecord] = []
    for inst in instruments:
        try:
            rec = create_prospective_prediction(
                db=db,
                request=PredictionCreateRequest(
                    instrument_id=inst.id,
                    horizon=request.horizon,
                    engine_version=request.engine_version,
                    allow_duplicate=request.allow_duplicate,
                ),
                created_by=created_by,
            )
            records.append(rec)
        except Exception as exc:
            logger.warning(f"Could not generate prediction for {inst.symbol}: {exc}")
            continue

    return records


def list_predictions(
    db: Session,
    instrument_id: Optional[int] = None,
    symbol: Optional[str] = None,
    exchange: Optional[str] = None,
    horizon: Optional[str] = None,
    status: Optional[str] = None,
    engine_version: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> PredictionListResponse:
    """Retrieve filterable, paginated prediction ledger records."""
    q = db.query(PredictionRecord)

    if instrument_id:
        q = q.filter(PredictionRecord.instrument_id == instrument_id)
    if symbol:
        q = q.filter(PredictionRecord.symbol == symbol.upper())
    if exchange:
        q = q.filter(PredictionRecord.exchange_code == exchange.upper())
    if horizon:
        q = q.filter(PredictionRecord.forecast_horizon == horizon)
    if status:
        q = q.filter(PredictionRecord.status == status.upper())
    if engine_version:
        q = q.filter(PredictionRecord.prediction_engine_version == engine_version)

    total = q.count()

    # Counts by status
    pending_count = db.query(PredictionRecord).filter(PredictionRecord.status == "PENDING").count()
    evaluated_count = db.query(PredictionRecord).filter(PredictionRecord.status == "EVALUATED").count()
    expired_count = db.query(PredictionRecord).filter(PredictionRecord.status == "EXPIRED").count()

    items = q.order_by(PredictionRecord.created_at.desc()).offset(offset).limit(limit).all()

    return PredictionListResponse(
        total=total,
        pending_count=pending_count,
        evaluated_count=evaluated_count,
        expired_count=expired_count,
        items=[PredictionRead.model_validate(p) for p in items],
    )


def get_prediction_by_id(db: Session, prediction_id: str) -> Optional[PredictionRecord]:
    """Retrieve single prediction record by ID."""
    return db.query(PredictionRecord).filter(PredictionRecord.id == prediction_id).first()
