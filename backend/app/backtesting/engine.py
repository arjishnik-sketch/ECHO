"""Reproducible Historical Backtesting Engine for ECHO Intelligence."""

import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple, Any
import numpy as np
import pandas as pd

from backend.app.backtesting.schemas import (
    BacktestRequest,
    TradeRecord,
    EquityPoint,
    PerformanceMetrics,
    BacktestResponse,
)
from backend.app.analysis.feature_extractor import extract_features_dataframe
from backend.app.signals.engine import DeterministicSignalEngine
from backend.app.signals.schemas import SignalDirection
from backend.app.core.errors import InsufficientHistoryException

logger = logging.getLogger(__name__)


class BacktestingEngine:
    """Simulates chronological strategy execution with explicit slippage, fees, and no lookahead."""

    def __init__(self):
        self.signal_engine = DeterministicSignalEngine()

    def run(
        self,
        df: pd.DataFrame,
        request: BacktestRequest,
        symbol: str,
        exchange_code: str,
    ) -> BacktestResponse:
        """Execute chronological historical backtest."""
        min_required_bars = 60
        if df is None or len(df) < min_required_bars:
            raise InsufficientHistoryException(symbol, len(df) if df is not None else 0, min_required_bars)

        # Ensure sorted chronologically
        df = df.sort_values("timestamp").reset_index(drop=True)

        # Date filtering if supplied
        if request.start_date:
            df = df[df["timestamp"] >= request.start_date].reset_index(drop=True)
        if request.end_date:
            df = df[df["timestamp"] <= request.end_date].reset_index(drop=True)

        if len(df) < min_required_bars:
            raise InsufficientHistoryException(symbol, len(df), min_required_bars)

        # Extract features for entire series
        _, features_df = extract_features_dataframe(df, min_bars=50)

        # Execution parameters
        capital = float(request.initial_capital)
        fee_rate = float(request.fee_bps) / 10_000.0
        slippage_rate = float(request.slippage_bps) / 10_000.0
        holding_bars = int(request.holding_bars)

        # State tracking
        current_equity = capital
        trades: List[TradeRecord] = []
        equity_curve: List[EquityPoint] = []
        trade_counter = 0

        # Benchmark tracking: Buy and Hold from first bar
        initial_benchmark_price = float(df["close"].iloc[0])

        in_trade = False
        trade_entry_idx = 0
        trade_entry_price = 0.0
        trade_entry_ts = datetime.now(timezone.utc)
        trade_shares = 0.0

        warmup_bars = 50
        n_bars = len(df)
        peak_equity = capital

        # Daily equity tracking array
        equity_series = np.full(n_bars, capital, dtype=float)

        for t in range(warmup_bars, n_bars - 1):
            bar_ts = df["timestamp"].iloc[t].to_pydatetime()
            bar_close = float(df["close"].iloc[t])

            # Check if active trade reaches holding_bars expiry at bar t
            if in_trade and (t >= trade_entry_idx + holding_bars):
                # Exit at bar t Open with slippage
                exit_open = float(df["open"].iloc[t])
                exit_price = exit_open * (1.0 - slippage_rate)
                exit_ts = bar_ts

                gross_ret = (exit_price - trade_entry_price) / trade_entry_price
                slippage_cost = current_equity * (slippage_rate * 2.0)
                fee_cost = current_equity * (fee_rate * 2.0)
                net_ret = gross_ret - (fee_rate * 2.0) - (slippage_rate * 2.0)
                net_pnl = current_equity * net_ret

                current_equity += net_pnl
                trade_counter += 1

                trades.append(
                    TradeRecord(
                        trade_id=trade_counter,
                        entry_bar_idx=trade_entry_idx,
                        entry_timestamp=trade_entry_ts,
                        entry_price=round(trade_entry_price, 4),
                        exit_bar_idx=t,
                        exit_timestamp=exit_ts,
                        exit_price=round(exit_price, 4),
                        direction="LONG",
                        gross_return=round(gross_ret, 6),
                        total_fees=round(fee_cost, 2),
                        slippage_cost=round(slippage_cost, 2),
                        net_return=round(net_ret, 6),
                        net_pnl=round(net_pnl, 2),
                        exit_reason=f"Time Horizon Expiry ({holding_bars} bars)",
                    )
                )
                in_trade = False

            # Evaluate signal at bar t using data strictly <= t
            if not in_trade and (t < n_bars - holding_bars - 1):
                df_slice = df.iloc[: t + 1]
                feat_slice = features_df.iloc[: t + 1]

                signal = self.signal_engine.evaluate(
                    instrument_id=request.instrument_id,
                    symbol=symbol,
                    exchange_code=exchange_code,
                    timeframe=request.timeframe,
                    df=df_slice,
                    features_df=feat_slice,
                )

                if signal.direction == SignalDirection.BULLISH:
                    # Enter next bar (t+1) at Open with slippage
                    next_open = float(df["open"].iloc[t + 1])
                    trade_entry_price = next_open * (1.0 + slippage_rate)
                    trade_entry_idx = t + 1
                    trade_entry_ts = df["timestamp"].iloc[t + 1].to_pydatetime()
                    trade_shares = current_equity / trade_entry_price
                    in_trade = True

            # Track equity for current bar
            if in_trade:
                # Mark to market during open trade
                unrealized_return = (bar_close - trade_entry_price) / trade_entry_price
                bar_equity = current_equity * (1.0 + unrealized_return)
            else:
                bar_equity = current_equity

            equity_series[t] = bar_equity
            if bar_equity > peak_equity:
                peak_equity = bar_equity

            drawdown_pct = (bar_equity - peak_equity) / peak_equity if peak_equity > 0 else 0.0
            benchmark_eq = capital * (bar_close / initial_benchmark_price)

            equity_curve.append(
                EquityPoint(
                    timestamp=bar_ts,
                    portfolio_equity=round(bar_equity, 2),
                    benchmark_equity=round(benchmark_eq, 2),
                    drawdown_pct=round(drawdown_pct, 4),
                )
            )

        # Final metrics computation
        metrics = self._compute_metrics(
            trades=trades,
            equity_curve=equity_curve,
            initial_capital=capital,
            benchmark_start_price=initial_benchmark_price,
            benchmark_end_price=float(df["close"].iloc[-1]),
            n_bars=len(equity_curve),
            timeframe=request.timeframe,
        )

        import uuid
        run_id = f"bt-{request.instrument_id}-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}"

        return BacktestResponse(
            run_id=run_id,
            instrument_id=request.instrument_id,
            symbol=symbol,
            exchange_code=exchange_code,
            timeframe=request.timeframe,
            execution_timestamp=datetime.now(timezone.utc),
            parameters=request.model_dump(mode="json"),
            metrics=metrics,
            equity_curve=equity_curve,
            trades=trades,
            sample_coverage={
                "total_bars_evaluated": len(df),
                "warmup_bars": warmup_bars,
                "active_simulation_bars": len(equity_curve),
                "trade_coverage_pct": round((len(trades) * holding_bars / max(1, len(equity_curve))) * 100, 1),
            },
        )

    def _compute_metrics(
        self,
        trades: List[TradeRecord],
        equity_curve: List[EquityPoint],
        initial_capital: float,
        benchmark_start_price: float,
        benchmark_end_price: float,
        n_bars: int,
        timeframe: str,
    ) -> PerformanceMetrics:
        """Compute exact mathematical performance statistics without heuristic fabrication."""
        total_trades = len(trades)
        final_equity = equity_curve[-1].portfolio_equity if equity_curve else initial_capital
        total_return = (final_equity - initial_capital) / initial_capital

        # Annualization factor
        annual_factor = 252.0 if timeframe.lower() in ["1d", "daily"] else 52.0
        years = max(n_bars / annual_factor, 0.1)
        cagr = (final_equity / initial_capital) ** (1.0 / years) - 1.0 if final_equity > 0 else -1.0

        # Drawdown
        max_dd = 0.0
        if equity_curve:
            max_dd = abs(min(pt.drawdown_pct for pt in equity_curve))

        # Trade metrics
        if total_trades > 0:
            net_rets = [t.net_return for t in trades]
            winning = [r for r in net_rets if r > 0]
            losing = [r for r in net_rets if r < 0]

            n_wins = len(winning)
            n_losses = len(losing)
            win_rate = n_wins / total_trades

            gross_gain = sum(winning) if winning else 0.0
            gross_loss = abs(sum(losing)) if losing else 0.0
            profit_factor = (gross_gain / gross_loss) if gross_loss > 0 else (99.0 if gross_gain > 0 else None)
            expectancy = float(np.mean(net_rets))
        else:
            n_wins = 0
            n_losses = 0
            win_rate = 0.0
            profit_factor = None
            expectancy = 0.0

        # Equity returns volatility & Sharpe / Sortino
        if len(equity_curve) > 2:
            eq_vals = np.array([pt.portfolio_equity for pt in equity_curve])
            bar_rets = np.diff(eq_vals) / eq_vals[:-1]

            vol = float(np.std(bar_rets, ddof=1) * np.sqrt(annual_factor))
            mean_bar_ret = float(np.mean(bar_rets)) * annual_factor
            sharpe = (mean_bar_ret / vol) if vol > 1e-6 else 0.0

            downside_rets = bar_rets[bar_rets < 0]
            if len(downside_rets) > 1:
                downside_vol = float(np.std(downside_rets, ddof=1) * np.sqrt(annual_factor))
                sortino = (mean_bar_ret / downside_vol) if downside_vol > 1e-6 else 0.0
            else:
                sortino = sharpe
        else:
            vol = 0.0
            sharpe = 0.0
            sortino = 0.0

        # Benchmark
        benchmark_total_return = (benchmark_end_price - benchmark_start_price) / benchmark_start_price
        alpha = total_return - benchmark_total_return

        return PerformanceMetrics(
            total_trades=total_trades,
            winning_trades=n_wins,
            losing_trades=n_losses,
            win_rate=round(win_rate, 4),
            total_return=round(total_return, 4),
            cagr=round(cagr, 4),
            annualized_volatility=round(vol, 4),
            max_drawdown=round(max_dd, 4),
            sharpe_ratio=round(sharpe, 2),
            sortino_ratio=round(sortino, 2),
            profit_factor=round(profit_factor, 2) if profit_factor is not None else None,
            expectancy_pct=round(expectancy, 4),
            benchmark_total_return=round(benchmark_total_return, 4),
            alpha=round(alpha, 4),
        )
