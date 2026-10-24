"""Backtesting orchestration and persistence service."""

import logging
from typing import List, Optional
from sqlalchemy.orm import Session

from backend.app.models.instrument import Instrument
from backend.app.models.backtest import BacktestRun
from backend.app.services.instrument_service import get_instrument_by_id
from backend.app.services.candle_service import get_instrument_candles
from backend.app.analogue.service import _candles_to_dataframe
from backend.app.backtesting.engine import BacktestingEngine
from backend.app.backtesting.schemas import (
    BacktestRequest,
    BacktestResponse,
    BacktestSummary,
    BacktestListResponse,
)
from backend.app.core.errors import ResourceNotFoundException
from backend.app.core.security import audit_log

logger = logging.getLogger(__name__)

_engine = BacktestingEngine()


def execute_backtest(db: Session, request: BacktestRequest) -> BacktestResponse:
    """Run chronological walk-forward historical simulation and persist record."""
    inst = get_instrument_by_id(db, request.instrument_id)
    candles_res = get_instrument_candles(
        db,
        request.instrument_id,
        timeframe=request.timeframe,
        start_date=request.start_date,
        end_date=request.end_date,
        limit=1000,
    )
    df = _candles_to_dataframe(candles_res)

    response = _engine.run(
        df=df,
        request=request,
        symbol=inst.symbol,
        exchange_code=inst.exchange_code,
    )

    # Persist BacktestRun
    try:
        run_record = BacktestRun(
            id=response.run_id,
            instrument_id=inst.id,
            timeframe=request.timeframe,
            initial_capital=request.initial_capital,
            total_return=response.metrics.total_return,
            sharpe_ratio=response.metrics.sharpe_ratio,
            max_drawdown=response.metrics.max_drawdown,
            win_rate=response.metrics.win_rate,
            total_trades=response.metrics.total_trades,
            parameters=response.parameters,
            metrics=response.metrics.model_dump(),
            equity_curve=[pt.model_dump(mode="json") for pt in response.equity_curve],
            trades=[tr.model_dump(mode="json") for tr in response.trades],
        )
        db.add(run_record)
        db.commit()

        audit_log(
            action="BACKTEST_RUN_EXECUTED",
            actor="analyst",
            resource=f"instrument:{inst.id}",
            details={"run_id": response.run_id, "trades": response.metrics.total_trades},
        )
    except Exception as exc:
        logger.error(f"Failed to persist BacktestRun to database: {exc}")
        db.rollback()

    return response


def list_backtest_runs(
    db: Session,
    instrument_id: Optional[int] = None,
    limit: int = 50,
    offset: int = 0,
) -> BacktestListResponse:
    """List historical backtest executions."""
    query = db.query(BacktestRun)
    if instrument_id:
        query = query.filter(BacktestRun.instrument_id == instrument_id)

    total = query.count()
    items = query.order_by(BacktestRun.created_at.desc()).offset(offset).limit(limit).all()

    summaries = [
        BacktestSummary(
            id=r.id,
            instrument_id=r.instrument_id,
            symbol=r.instrument.symbol if r.instrument else "UNKNOWN",
            timeframe=r.timeframe,
            created_at=r.created_at,
            total_return=float(r.total_return),
            sharpe_ratio=float(r.sharpe_ratio),
            max_drawdown=float(r.max_drawdown),
            win_rate=float(r.win_rate),
            total_trades=r.total_trades,
        )
        for r in items
    ]

    return BacktestListResponse(total=total, items=summaries)


def get_backtest_run(db: Session, run_id: str) -> BacktestResponse:
    """Retrieve full backtest response by run ID."""
    run = db.query(BacktestRun).filter(BacktestRun.id == run_id).first()
    if not run:
        raise ResourceNotFoundException("BacktestRun", run_id)

    return BacktestResponse(
        run_id=run.id,
        instrument_id=run.instrument_id,
        symbol=run.instrument.symbol if run.instrument else "UNKNOWN",
        exchange_code=run.instrument.exchange_code if run.instrument else "UNKNOWN",
        timeframe=run.timeframe,
        execution_timestamp=run.created_at,
        parameters=run.parameters,
        metrics=run.metrics,
        equity_curve=run.equity_curve,
        trades=run.trades,
        sample_coverage={},
    )
