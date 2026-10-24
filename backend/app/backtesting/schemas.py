"""Pydantic schemas and contracts for Historical Backtesting Engine."""

from datetime import datetime
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field


class BacktestRequest(BaseModel):
    """Execution parameters for reproducible historical backtesting."""

    instrument_id: int
    timeframe: str = Field(default="1d", description="Candle timeframe ('1d', '1wk')")
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    initial_capital: float = Field(default=100_000.0, ge=1_000.0, description="Starting capital in base currency")
    fee_bps: float = Field(default=10.0, ge=0.0, description="Transaction fee in basis points (10 bps = 0.10%) per side")
    slippage_bps: float = Field(default=5.0, ge=0.0, description="Execution slippage in basis points (5 bps = 0.05%) per side")
    holding_bars: int = Field(default=5, ge=1, le=50, description="Holding duration in bars")
    min_similarity: float = Field(default=0.60, ge=0.30, le=0.95, description="Analogue similarity gate")


class TradeRecord(BaseModel):
    """Detailed trade log entry."""

    trade_id: int
    entry_bar_idx: int
    entry_timestamp: datetime
    entry_price: float
    exit_bar_idx: int
    exit_timestamp: datetime
    exit_price: float
    direction: str = "LONG"
    gross_return: float
    total_fees: float
    slippage_cost: float
    net_return: float
    net_pnl: float
    exit_reason: str


class EquityPoint(BaseModel):
    """Time-series equity curve point."""

    timestamp: datetime
    portfolio_equity: float
    benchmark_equity: float
    drawdown_pct: float


class PerformanceMetrics(BaseModel):
    """Exhaustive statistical performance metrics."""

    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: float = Field(..., description="Fraction of winning trades")
    total_return: float = Field(..., description="Cumulative percentage return")
    cagr: float = Field(..., description="Compound annual growth rate")
    annualized_volatility: float
    max_drawdown: float = Field(..., description="Maximum peak-to-trough equity decline")
    sharpe_ratio: float = Field(..., description="Risk-adjusted return (rf=0)")
    sortino_ratio: float = Field(..., description="Downside risk-adjusted return")
    profit_factor: Optional[float] = Field(None, description="Gross profits divided by gross losses")
    expectancy_pct: float = Field(..., description="Expected net return per trade")
    benchmark_total_return: float = Field(..., description="Buy & Hold benchmark return over same timeframe")
    alpha: float = Field(..., description="Excess return over benchmark")


class BacktestResponse(BaseModel):
    """Full backtest results envelope."""

    run_id: str
    instrument_id: int
    symbol: str
    exchange_code: str
    timeframe: str
    execution_timestamp: datetime
    parameters: Dict[str, Any]
    metrics: PerformanceMetrics
    equity_curve: List[EquityPoint]
    trades: List[TradeRecord]
    sample_coverage: Dict[str, Any]
    strategy_version: str = Field(default="v1.0.0-analogue-walkforward")


class BacktestSummary(BaseModel):
    """Compact summary of a historical backtest run."""

    id: str
    instrument_id: int
    symbol: str
    timeframe: str
    created_at: datetime
    total_return: float
    sharpe_ratio: float
    max_drawdown: float
    win_rate: float
    total_trades: int


class BacktestListResponse(BaseModel):
    """List of executed backtest runs."""

    total: int
    items: List[BacktestSummary]
