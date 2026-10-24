"""Audit script executing chronological walk-forward validation and performance benchmarks
on the actual PostgreSQL echo_db data.
"""

import sys
import os
import time
import json
import logging
from datetime import datetime, timezone
from typing import Dict, List, Any
import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text

sys.path.insert(0, os.path.abspath("."))
sys.path.insert(0, os.path.abspath("backend"))

from backend.app.core.config import settings
from backend.app.analysis.walk_forward import WalkForwardValidator, WalkForwardConfig, apply_benjamini_hochberg
from backend.app.indicators.engine import calculate_sma, calculate_rsi, calculate_relative_volume
from backend.app.scanner.engine import evaluate_instrument_conditions
from backend.app.schemas.scanner import ScannerConditionsPayload, TrendConditions, MomentumConditions

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("walk_forward_audit")


def run_audit():
    print("=" * 70)
    print("ECHO INTELLIGENCE — PHASE 7: CHRONOLOGICAL WALK-FORWARD AUDIT")
    print("=" * 70)

    engine = create_engine(settings.DATABASE_URL)
    
    with engine.connect() as conn:
        # 1. Fetch eligible instruments
        eligible = conn.execute(text("""
            SELECT i.id, i.symbol, i.exchange_code, count(c.id) as candle_count,
                   min(c.timestamp) as min_ts, max(c.timestamp) as max_ts
            FROM instruments i
            JOIN ohlcv_candles c ON i.id = c.instrument_id AND c.timeframe = '1d' AND c.is_final = true
            GROUP BY i.id, i.symbol, i.exchange_code
            HAVING count(c.id) >= 100
            ORDER BY candle_count DESC;
        """)).fetchall()

        print(f"\nDiscovered {len(eligible)} instruments with >= 100 finalized daily bars.")
        for e in eligible:
            print(f"  {e.symbol} ({e.exchange_code}): {e.candle_count} bars ({e.min_ts.date()} to {e.max_ts.date()})")

        validator = WalkForwardValidator(
            WalkForwardConfig(
                train_ratio=0.50,
                val_ratio=0.25,
                test_ratio=0.25,
                holding_bars=5,
                fee_bps=10.0,
                slippage_bps=5.0,
                min_required_bars=100,
            )
        )

        instrument_results = []
        p_values = []
        scores_all_holdout = []
        rets_all_holdout = []

        print("\n=== RUNNING STRICT OUT-OF-SAMPLE CHRONOLOGICAL EVALUATION ===")
        start_time = time.perf_counter()

        for inst in eligible:
            inst_id = inst.id
            sym = inst.symbol
            exc = inst.exchange_code

            # Load candles
            candle_rows = conn.execute(text("""
                SELECT timestamp, open, high, low, close, volume
                FROM ohlcv_candles
                WHERE instrument_id = :inst_id AND timeframe = '1d' AND is_final = true
                ORDER BY timestamp ASC;
            """), {"inst_id": inst_id}).fetchall()

            df = pd.DataFrame([dict(r._mapping) for r in candle_rows])
            df["open"] = df["open"].astype(float)
            df["high"] = df["high"].astype(float)
            df["low"] = df["low"].astype(float)
            df["close"] = df["close"].astype(float)
            df["volume"] = df["volume"].astype(int)

            train_df, val_df, test_df = validator.partition_data(df)

            # Generate signals on strictly prior information
            def generate_signals(sub_df: pd.DataFrame, offset: int = 0) -> List[Dict[str, Any]]:
                sigs = []
                c = sub_df["close"]
                sma20 = calculate_sma(c, 20)
                sma50 = calculate_sma(c, 50)
                rsi = calculate_rsi(c, 14)
                rvol = calculate_relative_volume(sub_df["volume"], 20)

                for t in range(50, len(sub_df) - 1):
                    # Condition: Trend (close > SMA20 > SMA50) + Momentum (RSI > 50)
                    if sma20.iloc[t] > sma50.iloc[t] and c.iloc[t] > sma20.iloc[t] and rsi.iloc[t] > 50:
                        # Composite Research Score formula
                        score = 20.0  # Base trend
                        if rsi.iloc[t] > 60:
                            score += 15.0
                        if rvol.iloc[t] >= 1.5:
                            score += 15.0
                        if c.iloc[t] > sub_df["high"].iloc[max(0, t-20):t].max():
                            score += 20.0

                        sigs.append({
                            "bar_idx": t,
                            "score": min(100.0, score),
                            "direction": "BULLISH",
                        })
                return sigs

            train_sigs = generate_signals(train_df)
            val_sigs = generate_signals(val_df)
            test_sigs = generate_signals(test_df)

            train_res = validator.evaluate_strategy_period(train_df, train_sigs, "train")
            val_res = validator.evaluate_strategy_period(val_df, val_sigs, "validation")
            test_res = validator.evaluate_strategy_period(test_df, test_sigs, "holdout_test")

            if test_res["ic_p_value"] is not None:
                p_values.append(test_res["ic_p_value"])

            instrument_results.append({
                "symbol": sym,
                "exchange": exc,
                "total_bars": len(df),
                "train_bars": len(train_df),
                "val_bars": len(val_df),
                "test_bars": len(test_df),
                "train": train_res,
                "val": val_res,
                "holdout_test": test_res,
            })

        elapsed = time.perf_counter() - start_time
        print(f"\nProcessed {len(eligible)} instruments in {elapsed:.3f} seconds ({len(eligible)/elapsed:.1f} inst/sec).")

        # Summary across holdout test
        print("\n=== HOLDOUT TEST RESULTS (STRICTLY UNTOUCHED OUT-OF-SAMPLE) ===")
        total_test_trades = sum(r["holdout_test"]["trade_count"] for r in instrument_results)
        print(f"Total Non-Overlapping Executed Trades Across Universe: {total_test_trades}")
        
        for r in instrument_results:
            ht = r["holdout_test"]
            print(f"\n{r['symbol']} ({r['exchange']}):")
            print(f"  Bars: Train={r['train_bars']}, Val={r['val_bars']}, Test={r['test_bars']}")
            print(f"  Holdout Trades: {ht['trade_count']} | Win Rate: {ht['win_rate']} (95% CI: {ht['win_rate_ci_95']})")
            print(f"  Mean Net Return: {ht['mean_net_return']} | Profit Factor: {ht['profit_factor']}")
            print(f"  Max Drawdown: {ht['max_drawdown']} | Sharpe: {ht['sharpe_ratio']}")
            print(f"  Buy & Hold Benchmark: {ht['benchmark_buy_and_hold_return']}")
            print(f"  Score Rank Correlation (IC): {ht['information_coefficient']} (p-value: {ht['ic_p_value']})")

        # Multiple testing correction
        print("\n=== MULTIPLE TESTING AUDIT (FDR & BONFERRONI) ===")
        m = len(p_values)
        if m > 0:
            bonf_alpha = 0.05 / m
            fdr_thresh, sig_flags = apply_benjamini_hochberg(p_values, alpha=0.05)
            print(f"Tested hypotheses (IC significance across instruments): {m}")
            print(f"Standard alpha: 0.05")
            print(f"Bonferroni-adjusted alpha: {bonf_alpha:.5f}")
            print(f"Benjamini-Hochberg FDR effective threshold: {fdr_thresh:.5f}")
            print(f"Significant instruments after FDR control: {sum(sig_flags)} of {m}")
        else:
            print("Insufficient sample size to compute meaningful multiple-testing corrections.")

        print("\n=== EMPIRICAL VALIDITY CONCLUSION ===")
        if total_test_trades < 30:
            print("STATUS: EMPIRICAL VALIDATION BLOCKED / PILOT ONLY")
            print(f"Reason: Total out-of-sample non-overlapping trades ({total_test_trades}) is below minimum sample size (N=30).")
            print("Score classification: 'Composite Research Score' (Ranking Heuristic ONLY).")
            print("Prohibition: Score MUST NOT be presented as a calibrated predictive probability or profit guarantee.")
        else:
            print("STATUS: ADEQUATE SAMPLE SIZE FOR INITIAL PILOT")

        return instrument_results

if __name__ == "__main__":
    run_audit()
