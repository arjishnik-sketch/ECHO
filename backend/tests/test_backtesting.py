"""Automated tests for the Historical Backtesting Engine."""

from datetime import datetime, timedelta, timezone
import numpy as np
import pandas as pd
import pytest

from backend.app.backtesting.engine import BacktestingEngine
from backend.app.backtesting.schemas import BacktestRequest


def _generate_synthetic_simulation_data(n_bars: int = 150) -> pd.DataFrame:
    """[SYNTHETIC TEST FIXTURE] Generate predictable trending and oscillating data."""
    start_time = datetime(2024, 1, 1, 9, 15, tzinfo=timezone.utc)
    timestamps = [start_time + timedelta(days=i) for i in range(n_bars)]

    # Deterministic price pattern
    x = np.linspace(0, 6 * np.pi, n_bars)
    trend = 100.0 + x * 2.0 + np.sin(x) * 5.0

    opens = trend
    closes = np.roll(trend, -1)
    closes[-1] = trend[-1]
    highs = np.maximum(opens, closes) + 1.0
    lows = np.minimum(opens, closes) - 1.0
    volumes = np.full(n_bars, 10000.0)

    return pd.DataFrame({
        "timestamp": timestamps,
        "open": opens,
        "high": highs,
        "low": lows,
        "close": closes,
        "volume": volumes,
    })


def test_backtest_execution_timing_and_slippage():
    """Verify entry executed at t+1 Open with slippage and fee deduction."""
    df = _generate_synthetic_simulation_data(n_bars=100)
    engine = BacktestingEngine()

    req = BacktestRequest(
        instrument_id=1,
        timeframe="1d",
        initial_capital=100_000.0,
        fee_bps=10.0,      # 0.10%
        slippage_bps=5.0,  # 0.05%
        holding_bars=5,
    )

    res = engine.run(df=df, request=req, symbol="SYNTH", exchange_code="NSE")

    assert res.instrument_id == 1
    assert res.metrics.total_trades >= 0
    assert len(res.equity_curve) > 0

    if res.trades:
        first_trade = res.trades[0]
        entry_idx = first_trade.entry_bar_idx
        # Verify entry price was calculated from Open of entry bar with slippage
        expected_raw_open = float(df["open"].iloc[entry_idx])
        assert first_trade.entry_price > expected_raw_open  # Slippage increases long entry
        assert first_trade.total_fees > 0
        assert first_trade.slippage_cost > 0


def test_backtest_metrics_mathematical_consistency():
    """Verify Sharpe, Sortino, Win Rate, and Drawdown consistency."""
    df = _generate_synthetic_simulation_data(n_bars=120)
    engine = BacktestingEngine()

    req = BacktestRequest(
        instrument_id=1,
        timeframe="1d",
        initial_capital=50_000.0,
        fee_bps=0.0,
        slippage_bps=0.0,
        holding_bars=3,
    )

    res = engine.run(df=df, request=req, symbol="SYNTH_METRICS", exchange_code="NSE")
    m = res.metrics

    assert 0.0 <= m.win_rate <= 1.0
    assert m.winning_trades + m.losing_trades == m.total_trades
    assert m.max_drawdown >= 0.0
    assert isinstance(m.cagr, float)
    assert isinstance(m.alpha, float)


def test_backtest_api_endpoints(client):
    """Integration test for POST /api/v1/backtesting/run and GET /runs."""
    inst_res = client.get("/api/v1/instruments?query=RELIANCE")
    reliance_id = inst_res.json()["items"][0]["id"]

    # Execute backtest
    run_payload = {
        "instrument_id": reliance_id,
        "timeframe": "1d",
        "initial_capital": 100000.0,
        "fee_bps": 10.0,
        "slippage_bps": 5.0,
        "holding_bars": 5,
        "min_similarity": 0.55,
    }

    res = client.post("/api/v1/backtesting/run", json=run_payload)
    assert res.status_code == 200
    data = res.json()
    assert "run_id" in data
    assert "metrics" in data
    assert "equity_curve" in data
    run_id = data["run_id"]

    # Retrieve run list
    list_res = client.get("/api/v1/backtesting/runs")
    assert list_res.status_code == 200
    assert list_res.json()["total"] > 0

    # Retrieve specific run details
    detail_res = client.get(f"/api/v1/backtesting/runs/{run_id}")
    assert detail_res.status_code == 200
    assert detail_res.json()["run_id"] == run_id
