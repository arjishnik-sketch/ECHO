"""Backtesting package."""

from backend.app.backtesting.schemas import (
    BacktestRequest,
    TradeRecord,
    EquityPoint,
    PerformanceMetrics,
    BacktestResponse,
    BacktestSummary,
    BacktestListResponse,
)
from backend.app.backtesting.engine import BacktestingEngine
from backend.app.backtesting.service import (
    execute_backtest,
    list_backtest_runs,
    get_backtest_run,
)

__all__ = [
    "BacktestRequest",
    "TradeRecord",
    "EquityPoint",
    "PerformanceMetrics",
    "BacktestResponse",
    "BacktestSummary",
    "BacktestListResponse",
    "BacktestingEngine",
    "execute_backtest",
    "list_backtest_runs",
    "get_backtest_run",
]
