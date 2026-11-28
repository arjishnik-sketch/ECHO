"""Idempotent prospective outcome evaluation service."""

import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Tuple, Any
from sqlalchemy.orm import Session
from sqlalchemy import func

from backend.app.core.config import settings
from backend.app.models.instrument import Instrument
from backend.app.models.candle import OHLCVCandle
from backend.app.models.prediction_ledger import PredictionRecord
from backend.app.schemas.prediction_ledger import (
    EvaluationRunResult,
    EvaluatorHealthStatus,
)
from backend.app.services.candle_service import get_instrument_candles

logger = logging.getLogger(__name__)


def evaluate_pending_predictions(
    db: Session,
    batch_size: int = 50,
    timeout_days: int = 7,
) -> EvaluationRunResult:
    """Idempotently evaluate eligible pending predictions whose outcome data is available and finalized."""
    now_utc = datetime.now(timezone.utc)

    # 1. Query pending predictions
    pending = (
        db.query(PredictionRecord)
        .filter(PredictionRecord.status == "PENDING")
        .order_by(PredictionRecord.earliest_evaluation_time.asc())
        .limit(batch_size)
        .all()
    )

    newly_evaluated = 0
    still_pending = 0
    newly_expired = 0
    failed_count = 0

    for pred in pending:
        # Check idempotency: if already evaluated, skip immediately
        if pred.status != "PENDING":
            continue

        # Exclude synthetic instruments from historical prediction outcome evaluation
        inst = db.query(Instrument).filter(Instrument.id == pred.instrument_id).first()
        if inst and (getattr(inst, "is_synthetic", False) or "TEST" in inst.symbol.upper()):
            pred.status = "INVALID"
            pred.evaluation_status = "SYNTHETIC_EXCLUDED"
            pred.evaluated_at = now_utc
            pred.evaluation_reason = "Synthetic instrument excluded from evaluation pipeline."
            continue

        # Check if outcome window has elapsed and data delivery buffer passed
        if now_utc < pred.earliest_evaluation_time:
            still_pending += 1
            continue

        # Check timeout policy (e.g. 7 days past earliest evaluation time)
        timeout_threshold = pred.earliest_evaluation_time + timedelta(days=timeout_days)
        if now_utc > timeout_threshold:
            pred.status = "EXPIRED"
            pred.evaluation_status = "EXPIRED"
            pred.evaluated_at = now_utc
            pred.evaluation_reason = f"Outcome candle not available after timeout period ({timeout_days} days)."
            newly_expired += 1
            continue

        try:
            # Query for the finalized outcome candle at or after the forecast_window_end
            outcome_candle = (
                db.query(OHLCVCandle)
                .filter(
                    OHLCVCandle.instrument_id == pred.instrument_id,
                    OHLCVCandle.timeframe == pred.timeframe,
                    OHLCVCandle.is_final.is_(True),
                    OHLCVCandle.timestamp >= pred.forecast_window_end,
                )
                .order_by(OHLCVCandle.timestamp.asc())
                .first()
            )

            # If not in DB, attempt a fresh fetch from active provider
            if not outcome_candle:
                try:
                    get_instrument_candles(
                        db=db,
                        instrument_id=pred.instrument_id,
                        timeframe=pred.timeframe,
                        start_date=pred.forecast_window_end - timedelta(days=1),
                        end_date=now_utc,
                        limit=50,
                        final_only=True,
                    )
                    # Re-query
                    outcome_candle = (
                        db.query(OHLCVCandle)
                        .filter(
                            OHLCVCandle.instrument_id == pred.instrument_id,
                            OHLCVCandle.timeframe == pred.timeframe,
                            OHLCVCandle.is_final.is_(True),
                            OHLCVCandle.timestamp >= pred.forecast_window_end,
                        )
                        .order_by(OHLCVCandle.timestamp.asc())
                        .first()
                    )
                except Exception as fetch_err:
                    logger.debug(f"Could not fetch fresh candle for evaluation of {pred.symbol}: {fetch_err}")

            if not outcome_candle:
                # Still waiting for data
                pred.retry_count += 1
                still_pending += 1
                continue

            # Calculate Realized Outcome
            outcome_price = float(outcome_candle.close)
            ref_price = float(pred.reference_price)
            if ref_price <= 0:
                pred.status = "FAILED"
                pred.evaluation_status = "FAILED"
                pred.evaluated_at = now_utc
                pred.evaluation_reason = f"Invalid reference price: {ref_price}"
                failed_count += 1
                continue

            realized_return = (outcome_price - ref_price) / ref_price

            # Directional Determination (0.05% deadband to avoid noise)
            if realized_return > 0.0005:
                realized_dir = "UP"
            elif realized_return < -0.0005:
                realized_dir = "DOWN"
            else:
                realized_dir = "FLAT"

            # Check directional accuracy against prediction
            f_dir = pred.directional_forecast.lower()
            if f_dir in ["bullish", "up"]:
                is_correct = (realized_dir == "UP")
            elif f_dir in ["bearish", "down"]:
                is_correct = (realized_dir == "DOWN")
            elif f_dir in ["neutral"]:
                is_correct = (realized_dir == "FLAT")
            else:
                # Insufficient evidence cannot be scored for directional accuracy
                is_correct = None

            # Numeric Forecast Errors
            abs_err = None
            sq_err = None
            if pred.forecasted_return is not None:
                f_ret = float(pred.forecasted_return)
                abs_err = abs(f_ret - realized_return)
                sq_err = (f_ret - realized_return) ** 2

            # Commit Evaluation Outcome (NEVER overwriting original forecast fields!)
            pred.status = "EVALUATED"
            pred.evaluation_status = "EVALUATED"
            pred.evaluated_at = now_utc
            pred.outcome_price = outcome_price
            pred.realized_return = round(realized_return, 6)
            pred.realized_direction = realized_dir
            pred.is_direction_correct = is_correct
            pred.absolute_error = round(abs_err, 6) if abs_err is not None else None
            pred.squared_error = round(sq_err, 8) if sq_err is not None else None
            pred.outcome_candle_id = outcome_candle.id
            pred.outcome_candle_timestamp = outcome_candle.timestamp
            pred.evaluation_reason = (
                f"Evaluated against finalized candle at {outcome_candle.timestamp.isoformat()}. "
                f"Realized return: {realized_return * 100.0:.2f}% ({realized_dir})."
            )
            newly_evaluated += 1

        except Exception as exc:
            logger.error(f"Error evaluating prediction {pred.id} for {pred.symbol}: {exc}")
            pred.retry_count += 1
            pred.evaluation_reason = f"Evaluation error: {str(exc)}"
            failed_count += 1

    db.commit()

    return EvaluationRunResult(
        total_evaluated_in_run=len(pending),
        newly_evaluated_count=newly_evaluated,
        still_pending_count=still_pending,
        newly_expired_count=newly_expired,
        failed_count=failed_count,
        run_timestamp=now_utc,
    )


def get_evaluator_health(db: Session) -> EvaluatorHealthStatus:
    """Inspect operational health and backlog metrics for prospective evaluations."""
    now_utc = datetime.now(timezone.utc)

    total_count = db.query(PredictionRecord).count()
    pending_count = db.query(PredictionRecord).filter(PredictionRecord.status == "PENDING").count()

    overdue_count = (
        db.query(PredictionRecord)
        .filter(
            PredictionRecord.status == "PENDING",
            PredictionRecord.earliest_evaluation_time < now_utc,
        )
        .count()
    )

    oldest_pending = (
        db.query(PredictionRecord.earliest_evaluation_time)
        .filter(PredictionRecord.status == "PENDING")
        .order_by(PredictionRecord.earliest_evaluation_time.asc())
        .first()
    )

    last_eval = (
        db.query(PredictionRecord.evaluated_at)
        .filter(PredictionRecord.status == "EVALUATED")
        .order_by(PredictionRecord.evaluated_at.desc())
        .first()
    )

    return EvaluatorHealthStatus(
        is_healthy=True,
        active_provider=settings.ECHO_DATA_PROVIDER,
        total_ledger_records=total_count,
        pending_evaluations=pending_count,
        overdue_evaluations=overdue_count,
        oldest_pending_time=oldest_pending[0] if oldest_pending else None,
        last_evaluation_time=last_eval[0] if last_eval else None,
    )
