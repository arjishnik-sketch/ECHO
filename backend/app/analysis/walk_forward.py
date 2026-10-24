"""Chronological Walk-Forward Validation Harness and Scanner Score Audit.

Implements strict out-of-sample partitioning, zero lookahead feature isolation,
non-overlapping trade outcome accounting, transaction friction simulation,
benchmark comparisons, and multiple-testing corrections.
"""

import logging
import math
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple, Any
import numpy as np
import pandas as pd

from backend.app.analysis.indicators import validate_ohlcv_dataframe
from backend.app.analogue.outcomes import compute_wilson_confidence_interval

logger = logging.getLogger(__name__)


class WalkForwardConfig:
    """Configuration for chronological data splitting and strategy evaluation."""

    def __init__(
        self,
        train_ratio: float = 0.50,
        val_ratio: float = 0.25,
        test_ratio: float = 0.25,
        holding_bars: int = 5,
        fee_bps: float = 10.0,
        slippage_bps: float = 5.0,
        min_required_bars: int = 100,
        deoverlap_bars: int = 5,
    ):
        if not math.isclose(train_ratio + val_ratio + test_ratio, 1.0, rel_tol=1e-3):
            raise ValueError("Split ratios (train, val, test) must sum to 1.0")

        self.train_ratio = train_ratio
        self.val_ratio = val_ratio
        self.test_ratio = test_ratio
        self.holding_bars = holding_bars
        self.fee_rate = fee_bps / 10_000.0
        self.slippage_rate = slippage_bps / 10_000.0
        self.min_required_bars = min_required_bars
        self.deoverlap_bars = deoverlap_bars


def compute_information_coefficient(scores: List[float], forward_returns: List[float]) -> Tuple[Optional[float], Optional[float]]:
    """Compute Spearman rank correlation (IC) between research scores and forward returns.
    
    Uses pandas rank correlation and analytical p-value approximation.
    Returns (spearman_rho, p_value). Returns (None, None) if sample size < 5 or zero variance.
    """
    if len(scores) < 5 or len(scores) != len(forward_returns):
        return None, None
    s_arr = np.array(scores, dtype=float)
    r_arr = np.array(forward_returns, dtype=float)
    if np.std(s_arr) == 0 or np.std(r_arr) == 0:
        return None, None

    r_s = pd.Series(s_arr).rank()
    r_r = pd.Series(r_arr).rank()
    corr = float(r_s.corr(r_r))
    if math.isnan(corr):
        return None, None

    n = len(scores)
    if n <= 2:
        return round(corr, 4), None

    # t-statistic for rank correlation
    denom = max(1e-9, 1.0 - corr ** 2)
    t_stat = corr * math.sqrt((n - 2) / denom)
    z = abs(t_stat)
    p_val = 2.0 * (1.0 - 0.5 * (1.0 + math.erf(z / math.sqrt(2.0))))
    return round(corr, 4), round(p_val, 4)


def apply_benjamini_hochberg(p_values: List[float], alpha: float = 0.05) -> Tuple[float, List[bool]]:
    """Perform Benjamini-Hochberg False Discovery Rate (FDR) control for multiple hypothesis tests.
    
    Returns (adjusted_fdr_threshold, significant_flags).
    """
    m = len(p_values)
    if m == 0:
        return 0.0, []

    sorted_indices = np.argsort(p_values)
    sorted_p = np.array(p_values)[sorted_indices]

    # Find largest k such that P_(k) <= (k / m) * alpha
    max_k = -1
    for k in range(m, 0, -1):
        threshold = (k / m) * alpha
        if sorted_p[k - 1] <= threshold:
            max_k = k
            break

    significant = np.zeros(m, dtype=bool)
    if max_k > 0:
        # Reject all H_(i) for i <= max_k
        significant[sorted_indices[:max_k]] = True

    effective_threshold = (max_k / m * alpha) if max_k > 0 else (alpha / m)
    return round(float(effective_threshold), 6), significant.tolist()


class WalkForwardValidator:
    """Executes chronological out-of-sample audits without lookahead leakage."""

    def __init__(self, config: Optional[WalkForwardConfig] = None):
        self.config = config or WalkForwardConfig()

    def partition_data(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """Strictly chronologically split OHLCV dataframe into train, validation, and untouched test."""
        df_clean = validate_ohlcv_dataframe(df, min_bars=self.config.min_required_bars)
        n = len(df_clean)

        train_end_idx = int(n * self.config.train_ratio)
        val_end_idx = train_end_idx + int(n * self.config.val_ratio)

        train_df = df_clean.iloc[:train_end_idx].copy().reset_index(drop=True)
        val_df = df_clean.iloc[train_end_idx:val_end_idx].copy().reset_index(drop=True)
        test_df = df_clean.iloc[val_end_idx:].copy().reset_index(drop=True)

        return train_df, val_df, test_df

    def evaluate_strategy_period(
        self,
        df: pd.DataFrame,
        signals: List[Dict[str, Any]],
        period_name: str,
    ) -> Dict[str, Any]:
        """Simulate trade execution with explicit friction and non-overlapping sampling.
        
        Args:
            df: Historical DataFrame covering the period.
            signals: List of dicts with 'bar_idx', 'score', 'direction' ('BULLISH'/'BEARISH').
            period_name: 'train', 'validation', or 'holdout_test'.
        """
        n_bars = len(df)
        if n_bars < self.config.holding_bars + 1 or not signals:
            return {
                "period_name": period_name,
                "start_date": df["timestamp"].iloc[0].isoformat() if not df.empty else None,
                "end_date": df["timestamp"].iloc[-1].isoformat() if not df.empty else None,
                "total_bars": n_bars,
                "trade_count": 0,
                "independent_trade_count": 0,
                "win_rate": None,
                "win_rate_ci_95": None,
                "mean_net_return": None,
                "expectancy": None,
                "profit_factor": None,
                "max_drawdown": 0.0,
                "sharpe_ratio": None,
                "benchmark_buy_and_hold_return": 0.0,
                "information_coefficient": None,
                "ic_p_value": None,
            }

        # Filter signals to ensure independent, non-overlapping executions
        sorted_signals = sorted(signals, key=lambda s: s["bar_idx"])
        executed_trades = []
        last_exit_idx = -1

        all_scores = []
        all_forward_returns = []

        total_friction_per_trade = (self.config.fee_rate * 2.0) + (self.config.slippage_rate * 2.0)

        for sig in sorted_signals:
            entry_signal_idx = sig["bar_idx"]
            exec_entry_idx = entry_signal_idx + 1  # Next-bar open execution (strictly zero intra-bar lookahead)
            exit_idx = exec_entry_idx + self.config.holding_bars

            # Skip if out of bounds or overlapping with active trade
            if exit_idx >= n_bars or exec_entry_idx <= last_exit_idx:
                continue

            # Price execution
            entry_open = float(df["open"].iloc[exec_entry_idx])
            exit_open = float(df["open"].iloc[exit_idx])

            # Apply slippage on entry and exit
            effective_entry = entry_open * (1.0 + self.config.slippage_rate)
            effective_exit = exit_open * (1.0 - self.config.slippage_rate)

            gross_return = (effective_exit - effective_entry) / effective_entry
            net_return = gross_return - (self.config.fee_rate * 2.0)

            executed_trades.append({
                "entry_idx": exec_entry_idx,
                "exit_idx": exit_idx,
                "score": sig.get("score", 0.0),
                "gross_return": gross_return,
                "net_return": net_return,
                "is_win": net_return > 0.0,
            })
            all_scores.append(sig.get("score", 0.0))
            all_forward_returns.append(net_return)

            last_exit_idx = exit_idx

        n_trades = len(executed_trades)
        benchmark_bh = (float(df["close"].iloc[-1]) - float(df["close"].iloc[0])) / float(df["close"].iloc[0])

        if n_trades == 0:
            return {
                "period_name": period_name,
                "start_date": df["timestamp"].iloc[0].isoformat(),
                "end_date": df["timestamp"].iloc[-1].isoformat(),
                "total_bars": n_bars,
                "trade_count": 0,
                "independent_trade_count": 0,
                "win_rate": None,
                "win_rate_ci_95": None,
                "mean_net_return": None,
                "expectancy": None,
                "profit_factor": None,
                "max_drawdown": 0.0,
                "sharpe_ratio": None,
                "benchmark_buy_and_hold_return": round(benchmark_bh, 4),
                "information_coefficient": None,
                "ic_p_value": None,
            }

        net_returns = np.array([t["net_return"] for t in executed_trades], dtype=float)
        wins = [r for r in net_returns if r > 0]
        losses = [r for r in net_returns if r <= 0]

        win_count = len(wins)
        win_rate = win_count / n_trades
        ci_low, ci_high = compute_wilson_confidence_interval(win_count, n_trades)

        mean_ret = float(np.mean(net_returns))
        gross_profit = sum(wins) if wins else 0.0
        gross_loss = abs(sum(losses)) if losses else 0.0
        profit_factor = round(gross_profit / gross_loss, 3) if gross_loss > 0 else (999.0 if gross_profit > 0 else 0.0)

        # Drawdown calculation
        cumulative_curve = np.cumprod(1.0 + net_returns)
        peak = np.maximum.accumulate(cumulative_curve)
        drawdowns = (cumulative_curve - peak) / peak
        max_dd = float(np.min(drawdowns)) if len(drawdowns) > 0 else 0.0

        # Annualized Sharpe (assuming daily bars with 252 periods/yr, holding_bars per trade)
        sharpe = None
        if len(net_returns) > 1 and np.std(net_returns, ddof=1) > 0:
            trades_per_year = 252.0 / self.config.holding_bars
            sharpe = round(float(np.mean(net_returns) / np.std(net_returns, ddof=1) * np.sqrt(trades_per_year)), 2)

        # Information Coefficient
        ic, ic_p = compute_information_coefficient(all_scores, all_forward_returns)

        return {
            "period_name": period_name,
            "start_date": df["timestamp"].iloc[0].isoformat(),
            "end_date": df["timestamp"].iloc[-1].isoformat(),
            "total_bars": n_bars,
            "trade_count": n_trades,
            "independent_trade_count": n_trades,
            "win_rate": round(win_rate, 4),
            "win_rate_ci_95": (ci_low, ci_high),
            "mean_net_return": round(mean_ret, 4),
            "profit_factor": profit_factor,
            "max_drawdown": round(max_dd, 4),
            "sharpe_ratio": sharpe,
            "benchmark_buy_and_hold_return": round(benchmark_bh, 4),
            "information_coefficient": ic,
            "ic_p_value": ic_p,
        }
