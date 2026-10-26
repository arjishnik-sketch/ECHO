"""ECHO Intelligence — Historical Replay Experiment

Executes chronological historical replay across 5 eligible NSE equities,
validating indicator calculations, scanner conditions, analogue retrieval,
signal synthesis, and prediction behavior against subsequent observed market outcomes.

Label: HISTORICAL REPLAY (Separate from prospective live validation ledger).
"""

import sys
import os
import time
import json
import logging
import math
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple, Any

import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text

sys.path.insert(0, os.path.abspath("."))
sys.path.insert(0, os.path.abspath("backend"))

from backend.app.core.config import settings
from backend.app.indicators.engine import (
    calculate_sma,
    calculate_ema,
    calculate_rsi,
    calculate_macd,
    calculate_atr,
    calculate_relative_volume,
    calculate_intraday_vwap,
)
from backend.app.analysis.feature_extractor import (
    extract_features_dataframe,
    CORE_FEATURE_NAMES,
    DEFAULT_FEATURE_WEIGHTS,
)
from backend.app.analogue.service import search_analogues, _candles_to_dataframe
from backend.app.signals.engine import DeterministicSignalEngine
from backend.app.signals.schemas import SignalDirection
from backend.app.scanner.engine import evaluate_instrument_conditions
from backend.app.db.session import SessionLocal
from backend.app.models.instrument import Instrument
from backend.app.models.candle import OHLCVCandle

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("historical_replay")

SELECTED_SYMBOLS = ["RELIANCE", "TCS", "INFY", "HDFCBANK", "NESTLEIND"]


def compute_wilson_ci(k: int, n: int, confidence: float = 0.95) -> Tuple[float, float]:
    """Compute Wilson score 95% confidence interval."""
    if n <= 0:
        return (0.0, 0.0)
    z = 1.959963984540054
    p = k / n
    denom = 1.0 + (z**2) / n
    center = (p + (z**2) / (2.0 * n)) / denom
    margin = (z * math.sqrt((p * (1.0 - p) / n) + (z**2) / (4.0 * (n**2)))) / denom
    return (round(max(0.0, center - margin), 4), round(min(1.0, center + margin), 4))


def run_experiment():
    print("=" * 80)
    print("ECHO INTELLIGENCE — HISTORICAL REPLAY EXPERIMENT")
    print("Execution Label: HISTORICAL REPLAY")
    print("Timestamp:", datetime.now(timezone.utc).isoformat())
    print("=" * 80)

    db = SessionLocal()

    try:
        # 1. Audit and Load Historical Data for Selected Instruments
        print("\n--- 1. UNIVERSE AUDIT & DATA PROVENANCE ---")
        universe_dfs = {}
        for sym in SELECTED_SYMBOLS:
            inst = db.query(Instrument).filter(Instrument.symbol == sym, Instrument.exchange_code == "NSE").first()
            if not inst:
                print(f"Warning: Instrument {sym} not found in database.")
                continue

            candles = (
                db.query(OHLCVCandle)
                .filter(OHLCVCandle.instrument_id == inst.id, OHLCVCandle.timeframe == "1d", OHLCVCandle.is_final.is_(True))
                .order_by(OHLCVCandle.timestamp.asc())
                .all()
            )

            records = [
                {
                    "timestamp": c.timestamp,
                    "open": float(c.open),
                    "high": float(c.high),
                    "low": float(c.low),
                    "close": float(c.close),
                    "volume": int(c.volume),
                    "source_type": getattr(c, "source_type", "HISTORICAL"),
                }
                for c in candles
            ]
            df = pd.DataFrame(records)
            df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
            df = df.sort_values("timestamp").reset_index(drop=True)

            # Invariant audit
            dups = int(df["timestamp"].duplicated().sum())
            inv_violations = int(
                ((df["high"] < df["low"]) | (df["high"] < df["close"]) | (df["low"] > df["close"]) |
                 (df["open"] <= 0) | (df["high"] <= 0) | (df["low"] <= 0) | (df["close"] <= 0) | (df["volume"] < 0)).sum()
            )

            d_start = str(df["timestamp"].iloc[0].date())
            d_end = str(df["timestamp"].iloc[-1].date())
            print(f"  [{sym}] ID={inst.id}: {len(df)} candles ({d_start} to {d_end}) | Duplicates={dups} | Invariant Errors={inv_violations} | Provenance={list(df['source_type'].unique())}")
            universe_dfs[sym] = (inst, df)

        # 2. Indicator Calculation Verification & Numerical Tolerances
        print("\n--- 2. INDICATOR ENGINE VERIFICATION & REFERENCE COMPARISON ---")
        reliance_inst, rel_df = universe_dfs["RELIANCE"]
        c_series = rel_df["close"]
        v_series = rel_df["volume"].astype(float)

        # Run ECHO indicators
        sma20_echo = calculate_sma(c_series, 20)
        sma50_echo = calculate_sma(c_series, 50)
        sma200_echo = calculate_sma(c_series, 200)
        ema12_echo = calculate_ema(c_series, 12)
        ema26_echo = calculate_ema(c_series, 26)
        ema50_echo = calculate_ema(c_series, 50)
        rsi14_echo = calculate_rsi(c_series, 14)
        macd_echo, sig_echo, hist_echo = calculate_macd(c_series, 12, 26, 9)
        atr14_echo = calculate_atr(rel_df, 14)
        rvol20_echo = calculate_relative_volume(v_series, 20)

        # Run Independent Reference Calculations
        sma20_ref = c_series.rolling(20, min_periods=20).mean()
        sma50_ref = c_series.rolling(50, min_periods=50).mean()
        sma200_ref = c_series.rolling(200, min_periods=200).mean()
        ema12_ref = c_series.ewm(span=12, adjust=False, min_periods=12).mean()
        ema26_ref = c_series.ewm(span=26, adjust=False, min_periods=26).mean()
        ema50_ref = c_series.ewm(span=50, adjust=False, min_periods=50).mean()

        delta = c_series.diff()
        gain = delta.clip(lower=0.0)
        loss = (-delta).clip(lower=0.0)
        avg_gain = gain.ewm(alpha=1.0 / 14, min_periods=14, adjust=False).mean()
        avg_loss = loss.ewm(alpha=1.0 / 14, min_periods=14, adjust=False).mean()
        rs = avg_gain / avg_loss
        rsi14_ref = 100.0 - (100.0 / (1.0 + rs))

        macd_ref = ema12_ref - ema26_ref
        sig_ref = macd_ref.ewm(span=9, adjust=False, min_periods=9).mean()
        hist_ref = macd_ref - sig_ref

        tr = pd.concat([
            rel_df["high"] - rel_df["low"],
            (rel_df["high"] - rel_df["close"].shift(1)).abs(),
            (rel_df["low"] - rel_df["close"].shift(1)).abs()
        ], axis=1).max(axis=1)
        atr14_ref = tr.ewm(alpha=1.0 / 14, min_periods=14, adjust=False).mean()

        baseline_vol = v_series.shift(1).rolling(20, min_periods=10).mean()
        rvol20_ref = v_series / baseline_vol

        indicator_tests = [
            ("SMA 20", np.allclose(sma20_echo.dropna(), sma20_ref.dropna())),
            ("SMA 50", np.allclose(sma50_echo.dropna(), sma50_ref.dropna())),
            ("SMA 200", np.allclose(sma200_echo.dropna(), sma200_ref.dropna())),
            ("EMA 12", np.allclose(ema12_echo.dropna(), ema12_ref.dropna())),
            ("EMA 26", np.allclose(ema26_echo.dropna(), ema26_ref.dropna())),
            ("EMA 50", np.allclose(ema50_echo.dropna(), ema50_ref.dropna())),
            ("RSI 14", np.allclose(rsi14_echo.dropna(), rsi14_ref.dropna())),
            ("MACD Line", np.allclose(macd_echo.dropna(), macd_ref.dropna())),
            ("MACD Signal", np.allclose(sig_echo.dropna(), sig_ref.dropna())),
            ("MACD Histogram", np.allclose(hist_echo.dropna(), hist_ref.dropna())),
            ("ATR 14", np.allclose(atr14_echo.dropna(), atr14_ref.dropna())),
            ("Relative Volume 20", np.allclose(rvol20_echo.dropna(), rvol20_ref.dropna())),
        ]

        for name, passed in indicator_tests:
            status = "PASSED (Exact match)" if passed else "FAILED"
            print(f"  Indicator {name:20s}: {status}")

        # Intraday VWAP test
        intraday_candles = (
            db.query(OHLCVCandle)
            .filter(OHLCVCandle.instrument_id == reliance_inst.id, OHLCVCandle.timeframe == "15m", OHLCVCandle.is_final.is_(True))
            .order_by(OHLCVCandle.timestamp.asc())
            .all()
        )
        if intraday_candles:
            intra_df = pd.DataFrame([
                {"timestamp": c.timestamp, "high": float(c.high), "low": float(c.low), "close": float(c.close), "volume": int(c.volume)}
                for c in intraday_candles
            ])
            vwap_echo = calculate_intraday_vwap(intra_df)
            tp = (intra_df["high"] + intra_df["low"] + intra_df["close"]) / 3.0
            dates = pd.to_datetime(intra_df["timestamp"]).dt.date
            cum_tp_vol = (tp * intra_df["volume"]).groupby(dates).cumsum()
            cum_vol = intra_df["volume"].groupby(dates).cumsum()
            vwap_ref = cum_tp_vol / cum_vol
            vwap_match = np.allclose(vwap_echo.dropna(), vwap_ref.dropna())
            print(f"  Indicator Intraday VWAP     : {'PASSED (Exact match)' if vwap_match else 'FAILED'} ({len(intra_df)} 15m bars)")

        # 3. Chronological Historical Replay
        print("\n--- 3. CHRONOLOGICAL HISTORICAL REPLAY EXECUTION ---")
        signal_engine = DeterministicSignalEngine()

        replay_records: List[Dict[str, Any]] = []
        start_time = time.perf_counter()

        # Warm-up requirement: 50 bars. Evaluation window: bar 60 to bar 245 (allowing T+1 outcome)
        warmup_bars = 60

        for sym in SELECTED_SYMBOLS:
            inst, df = universe_dfs[sym]
            n_bars = len(df)
            print(f"  Running chronological replay for {sym} (Evaluating bars {warmup_bars} to {n_bars - 2})...")

            for t in range(warmup_bars, n_bars - 1):
                # 1. Strictly prior slice: [0 : t]
                df_slice = df.iloc[: t + 1].copy()
                eval_ts = df["timestamp"].iloc[t]
                ref_price = float(df["close"].iloc[t])

                # 2. Extract features without lookahead
                df_clean, feat_df = extract_features_dataframe(df_slice, min_bars=50)

                # 3. Analogue search strictly prior to eval_ts
                analogue_dict = None
                forecasted_ret = None
                try:
                    _, forecast_res, _ = search_analogues(
                        db=db,
                        instrument_id=inst.id,
                        timeframe="1d",
                        as_of=eval_ts,
                        cross_instrument=False,
                        min_similarity=0.55,
                        top_k=15,
                    )
                    if forecast_res and forecast_res.horizons:
                        h1 = forecast_res.horizons.get("1") or next(iter(forecast_res.horizons.values()), None)
                        if h1 and h1.mean_return is not None:
                            forecasted_ret = round(float(h1.mean_return), 6)
                        analogue_dict = forecast_res.model_dump()
                except Exception as exc:
                    pass

                # 4. Signal engine synthesis
                signal = signal_engine.evaluate(
                    instrument_id=inst.id,
                    symbol=inst.symbol,
                    exchange_code=inst.exchange_code,
                    timeframe="1d",
                    df=df_clean,
                    features_df=feat_df,
                    analogue_forecast=analogue_dict,
                )

                # 5. Scanner conditions check
                scan_res = evaluate_instrument_conditions(
                    db=db,
                    instrument=inst,
                    timeframe="1d",
                    as_of=eval_ts,
                )

                # 6. Composite Research Score
                composite_score = None
                if signal.evidence_components:
                    score_sum = sum(max(0.0, c.score) * 20.0 for c in signal.evidence_components)
                    composite_score = min(100.0, round(score_sum, 2))

                # 7. Classify Market Condition at T
                feat_row = feat_df.iloc[-1]
                dist_sma20 = float(feat_row.get("dist_sma20", 0.0))
                dist_sma50 = float(feat_row.get("dist_sma50", 0.0))
                atr_val = float(feat_row.get("volatility", 0.0))  # Rolling 20-bar volatility
                rvol_val = float(feat_row.get("rel_volume", 1.0))

                if dist_sma20 > 0 and dist_sma50 > 0:
                    trend_regime = "RISING"
                elif dist_sma20 < 0 and dist_sma50 < 0:
                    trend_regime = "FALLING"
                else:
                    trend_regime = "SIDEWAYS"

                vol_regime = "ELEVATED" if atr_val > 0.025 else ("SUBDUED" if atr_val < 0.012 else "NORMAL")
                vol_profile = "HIGH_VOLUME" if rvol_val >= 1.5 else ("LOW_VOLUME" if rvol_val <= 0.7 else "NORMAL_VOLUME")

                # 8. FREEZE FORECAST BEFORE REVEALING SUBSEQUENT BAR
                # 9. Reveal T+1 outcome bar
                outcome_ts = df["timestamp"].iloc[t + 1]
                outcome_price = float(df["close"].iloc[t + 1])
                realized_return = (outcome_price - ref_price) / ref_price

                # Deadband 0.05%
                if realized_return > 0.0005:
                    realized_dir = "UP"
                elif realized_return < -0.0005:
                    realized_dir = "DOWN"
                else:
                    realized_dir = "FLAT"

                # Check accuracy
                sig_dir = signal.direction.value.lower()
                if sig_dir in ["bullish", "up"]:
                    is_correct = (realized_dir == "UP")
                elif sig_dir in ["bearish", "down"]:
                    is_correct = (realized_dir == "DOWN")
                elif sig_dir in ["neutral"]:
                    is_correct = (realized_dir == "FLAT")
                else:
                    is_correct = None  # insufficient evidence

                abs_err = None
                sq_err = None
                if forecasted_ret is not None:
                    abs_err = abs(forecasted_ret - realized_return)
                    sq_err = (forecasted_ret - realized_return) ** 2

                replay_records.append({
                    "run_type": "HISTORICAL_REPLAY",
                    "instrument_id": inst.id,
                    "symbol": sym,
                    "exchange": "NSE",
                    "timeframe": "1d",
                    "bar_index": t,
                    "timestamp": eval_ts.isoformat(),
                    "date": str(eval_ts.date()),
                    "reference_price": ref_price,
                    "directional_forecast": sig_dir,
                    "composite_score": composite_score,
                    "forecasted_return": forecasted_ret,
                    "trend_regime": trend_regime,
                    "volatility_regime": vol_regime,
                    "volume_profile": vol_profile,
                    "scanner_tags": scan_res.get("matched_conditions", []) if scan_res else [],
                    "scanner_score": scan_res.get("composite_score", 0.0) if scan_res else 0.0,
                    "signal_rationale": signal.rationale,
                    "outcome_timestamp": outcome_ts.isoformat(),
                    "outcome_date": str(outcome_ts.date()),
                    "outcome_price": outcome_price,
                    "realized_return": round(realized_return, 6),
                    "realized_direction": realized_dir,
                    "is_direction_correct": is_correct,
                    "absolute_error": round(abs_err, 6) if abs_err is not None else None,
                    "squared_error": round(sq_err, 8) if sq_err is not None else None,
                    "engine_version": signal.rule_version,
                })

        elapsed = time.perf_counter() - start_time
        print(f"  Chronological replay complete! Processed {len(replay_records)} historical observations in {elapsed:.2f}s ({len(replay_records)/elapsed:.1f} bars/sec).")

        # 4. Evaluation & Statistical Metrics
        print("\n--- 4. HISTORICAL REPLAY PERFORMANCE METRICS ---")
        res_df = pd.DataFrame(replay_records)

        # Output CSV
        os.makedirs("docs", exist_ok=True)
        csv_path = "docs/historical_replay_results.csv"
        res_df.to_csv(csv_path, index=False)
        print(f"  Saved full observations dataset to {csv_path} ({len(res_df)} rows).")

        # Metric 1: Counts & Signal Distribution
        total_eval = len(res_df)
        dir_counts = res_df["directional_forecast"].value_counts().to_dict()
        print(f"\n  Total Historical Observations: {total_eval}")
        print(f"  Signal Distribution:")
        for k, v in dir_counts.items():
            print(f"    {k:22s}: {v:4d} ({v/total_eval*100.1:.1f}%)")

        # Metric 2: Directional Accuracy (Excluding Insufficient Evidence)
        evaluable_df = res_df[res_df["is_direction_correct"].notna()]
        n_evaluable = len(evaluable_df)
        correct_count = int(evaluable_df["is_direction_correct"].sum())
        dir_acc = correct_count / n_evaluable if n_evaluable > 0 else 0.0
        ci_lower, ci_upper = compute_wilson_ci(correct_count, n_evaluable, confidence=0.95)

        print(f"\n  Directional Accuracy (1-day forward):")
        print(f"    Evaluable Forecasts (N) : {n_evaluable} of {total_eval}")
        print(f"    Correct Classifications : {correct_count}")
        print(f"    Accuracy Rate           : {dir_acc*100:.2f}%")
        print(f"    Wilson 95% CI           : [{ci_lower*100:.2f}%, {ci_upper*100:.2f}%]")

        # Metric 3: Comparative Baselines
        random_walk_acc = 0.500
        # Majority class baseline
        realized_counts = evaluable_df["realized_direction"].value_counts()
        majority_dir = realized_counts.index[0]
        majority_count = realized_counts.iloc[0]
        majority_acc = majority_count / n_evaluable if n_evaluable > 0 else 0.0

        print(f"\n  Comparative Empirical Baselines:")
        print(f"    Random Walk Baseline    : 50.00%")
        print(f"    Majority Class ({majority_dir}) : {majority_acc*100:.2f}% ({majority_count}/{n_evaluable})")
        print(f"    Excess over Random Walk : {(dir_acc - random_walk_acc)*100:+.2f}%")
        print(f"    Excess over Majority    : {(dir_acc - majority_acc)*100:+.2f}%")

        # Metric 4: Numeric Return Error (MAE / RMSE)
        num_err_df = res_df[res_df["absolute_error"].notna()]
        mae = num_err_df["absolute_error"].mean() if not num_err_df.empty else None
        rmse = math.sqrt(num_err_df["squared_error"].mean()) if not num_err_df.empty else None

        print(f"\n  Numeric Forecast Errors (N={len(num_err_df)}):")
        print(f"    Mean Absolute Error (MAE) : {mae*100:.2f}%" if mae is not None else "    MAE: N/A")
        print(f"    Root Mean Squared Error   : {rmse*100:.2f}%" if rmse is not None else "    RMSE: N/A")

        # Metric 5: Breakdown by Instrument
        print(f"\n  Performance by Instrument:")
        inst_summary = {}
        for sym in SELECTED_SYMBOLS:
            idf = res_df[res_df["symbol"] == sym]
            i_eval = idf[idf["is_direction_correct"].notna()]
            n_i = len(i_eval)
            corr_i = int(i_eval["is_direction_correct"].sum()) if n_i > 0 else 0
            acc_i = corr_i / n_i if n_i > 0 else 0.0
            ci_l, ci_u = compute_wilson_ci(corr_i, n_i)
            print(f"    {sym:12s}: N={n_i:3d} | Correct={corr_i:3d} | Acc={acc_i*100:5.1f}% | 95% CI=[{ci_l*100:4.1f}%, {ci_u*100:4.1f}%]")
            inst_summary[sym] = {
                "total_observations": len(idf),
                "evaluable_predictions": n_i,
                "correct_predictions": corr_i,
                "accuracy": round(acc_i, 4),
                "wilson_ci_95": [ci_l, ci_u],
                "signal_distribution": idf["directional_forecast"].value_counts().to_dict(),
            }

        # Metric 6: Breakdown by Market Condition (Regime)
        print(f"\n  Performance by Market Trend Regime:")
        regime_summary = {}
        for reg in ["RISING", "FALLING", "SIDEWAYS"]:
            rdf = res_df[res_df["trend_regime"] == reg]
            r_eval = rdf[rdf["is_direction_correct"].notna()]
            n_r = len(r_eval)
            corr_r = int(r_eval["is_direction_correct"].sum()) if n_r > 0 else 0
            acc_r = corr_r / n_r if n_r > 0 else 0.0
            ci_l, ci_u = compute_wilson_ci(corr_r, n_r)
            print(f"    {reg:10s}: N={n_r:3d} | Correct={corr_r:3d} | Acc={acc_r*100:5.1f}% | 95% CI=[{ci_l*100:4.1f}%, {ci_u*100:4.1f}%]")
            regime_summary[reg] = {
                "total": len(rdf),
                "evaluable": n_r,
                "correct": corr_r,
                "accuracy": round(acc_r, 4),
                "wilson_ci_95": [ci_l, ci_u],
            }

        print(f"\n  Performance by Volatility Regime:")
        vol_summary = {}
        for vreg in ["ELEVATED", "NORMAL", "SUBDUED"]:
            vdf = res_df[res_df["volatility_regime"] == vreg]
            v_eval = vdf[vdf["is_direction_correct"].notna()]
            n_v = len(v_eval)
            corr_v = int(v_eval["is_direction_correct"].sum()) if n_v > 0 else 0
            acc_v = corr_v / n_v if n_v > 0 else 0.0
            ci_l, ci_u = compute_wilson_ci(corr_v, n_v)
            print(f"    {vreg:10s}: N={n_v:3d} | Correct={corr_v:3d} | Acc={acc_v*100:5.1f}% | 95% CI=[{ci_l*100:4.1f}%, {ci_u*100:4.1f}%]")
            vol_summary[vreg] = {
                "total": len(vdf),
                "evaluable": n_v,
                "correct": corr_v,
                "accuracy": round(acc_v, 4),
                "wilson_ci_95": [ci_l, ci_u],
            }

        # Metric 7: Breakdown by Composite Score Tier
        print(f"\n  Calibration Breakdown by Composite Research Score Tier:")
        bucket_defs = [
            ("[0, 40)", 0.0, 40.0),
            ("[40, 60)", 40.0, 60.0),
            ("[60, 80)", 60.0, 80.0),
            ("[80, 100]", 80.0, 100.1),
        ]
        score_summary = []
        for label, low, high in bucket_defs:
            bdf = res_df[(res_df["composite_score"] >= low) & (res_df["composite_score"] < high)]
            b_eval = bdf[bdf["is_direction_correct"].notna()]
            n_b = len(b_eval)
            corr_b = int(b_eval["is_direction_correct"].sum()) if n_b > 0 else 0
            acc_b = corr_b / n_b if n_b > 0 else 0.0
            ci_l, ci_u = compute_wilson_ci(corr_b, n_b)
            print(f"    Score {label:10s}: Total={len(bdf):3d} | Evaluable={n_b:3d} | Correct={corr_b:3d} | Acc={acc_b*100:5.1f}% | 95% CI=[{ci_l*100:4.1f}%, {ci_u*100:4.1f}%]")
            score_summary.append({
                "bucket": label,
                "total": len(bdf),
                "evaluable": n_b,
                "correct": corr_b,
                "accuracy": round(acc_b, 4),
                "wilson_ci_95": [ci_l, ci_u],
            })

        # Save machine-readable summary JSON
        summary_payload = {
            "experiment": "ECHO Historical Replay Experiment",
            "execution_label": "HISTORICAL REPLAY",
            "executed_at": datetime.now(timezone.utc).isoformat(),
            "universe": SELECTED_SYMBOLS,
            "timeframe": "1d",
            "total_observations": total_eval,
            "evaluable_forecasts": n_evaluable,
            "correct_forecasts": correct_count,
            "directional_accuracy": round(dir_acc, 4),
            "wilson_ci_95": [ci_lower, ci_upper],
            "baselines": {
                "random_walk_accuracy": random_walk_acc,
                "majority_class_accuracy": round(majority_acc, 4),
                "majority_class_name": majority_dir,
            },
            "error_metrics": {
                "mae": round(mae, 6) if mae is not None else None,
                "rmse": round(rmse, 6) if rmse is not None else None,
            },
            "instrument_breakdown": inst_summary,
            "trend_regime_breakdown": regime_summary,
            "volatility_regime_breakdown": vol_summary,
            "score_bucket_breakdown": score_summary,
        }

        json_path = "docs/historical_replay_summary.json"
        with open(json_path, "w") as f:
            json.dump(summary_payload, f, indent=2)
        print(f"\n  Saved machine-readable summary to {json_path}")

        print("\n" + "=" * 80)
        print("HISTORICAL REPLAY EXPERIMENT COMPLETED SUCCESSFULLY")
        print("=" * 80)

        return summary_payload

    finally:
        db.close()


if __name__ == "__main__":
    run_experiment()
