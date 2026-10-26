"""ECHO Intelligence — Multi-Horizon Analogue Outcome Experiment

Tests whether historical analogue distributions over 5-day and 10-day horizons
provide more useful research information than the existing 1-day point-return forecasts.

Execution Label: HISTORICAL MULTI-HORIZON EXPERIMENT
Strictly separated from the live prospective prediction ledger.
"""

import sys
import os
import math
import json
import time
import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple, Any

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.abspath("."))
sys.path.insert(0, os.path.abspath("backend"))

from backend.app.core.config import settings
from backend.app.db.session import SessionLocal
from backend.app.models.instrument import Instrument
from backend.app.models.candle import OHLCVCandle
from backend.app.analysis.feature_extractor import (
    extract_features_dataframe,
    CORE_FEATURE_NAMES,
    DEFAULT_FEATURE_WEIGHTS,
)
from backend.app.analogue.engine import (
    compute_weighted_distance,
    distance_to_similarity,
    deoverlap_candidates,
)
from backend.app.analogue.outcomes import (
    compute_candidate_forward_outcomes,
    compute_horizon_statistics,
    compute_wilson_confidence_interval,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("multi_horizon_experiment")

SELECTED_SYMBOLS = ["RELIANCE", "TCS", "INFY", "HDFCBANK", "NESTLEIND"]
HORIZONS = [1, 5, 10]
WARMUP_BARS = 60
SIMILARITY_THRESHOLD = 0.55
TOP_K = 15
DEOVERLAP_WINDOW = 5
DEADBAND = 0.0005  # 5 basis points

OUTPUT_CSV_PATH = "docs/multi_horizon_analogue_results.csv"
OUTPUT_JSON_PATH = "docs/multi_horizon_analogue_summary.json"


def compute_wilson_ci(k: int, n: int, confidence: float = 0.95) -> Tuple[float, float]:
    """Compute Wilson score 95% confidence interval for a binomial proportion."""
    if n <= 0:
        return (0.0, 0.0)
    z = 1.959963984540054 if confidence == 0.95 else 1.6448536269514722
    p = k / n
    denom = 1.0 + (z**2) / n
    center = (p + (z**2) / (2.0 * n)) / denom
    margin = (z * math.sqrt((p * (1.0 - p) / n) + (z**2) / (4.0 * (n**2)))) / denom
    return (round(max(0.0, center - margin), 4), round(min(1.0, center + margin), 4))


def compute_cluster_robust_coverage_ci(df: pd.DataFrame, hit_col: str, date_col: str = "as_of_date") -> Dict[str, Any]:
    """Compute cluster-robust standard errors and CI for coverage/accuracy.
    
    Clusters by calendar date to account for cross-sectional co-movement across instruments.
    """
    valid = df[df[hit_col].notna()].copy()
    n = len(valid)
    if n == 0:
        return {"rate": 0.0, "ci_wilson": [0.0, 0.0], "ci_cluster": [0.0, 0.0], "se_cluster": 0.0, "n_eff": 0.0}

    k = int(valid[hit_col].sum())
    p_hat = k / n
    wilson_l, wilson_u = compute_wilson_ci(k, n)

    # Date clustering
    grouped = valid.groupby(date_col)
    m_clusters = grouped.ngroups
    y = valid[hit_col].values.astype(float)
    y_centered = y - p_hat

    # Sum within cluster
    cluster_sums = valid.groupby(date_col)[hit_col].apply(lambda s: np.sum(s.values - p_hat)).values
    var_cluster = np.sum(cluster_sums**2) / (n**2)
    se_cluster = math.sqrt(var_cluster) if var_cluster > 0 else 0.0

    se_iid = math.sqrt(p_hat * (1.0 - p_hat) / n) if (p_hat * (1.0 - p_hat)) > 0 else 1e-6
    design_effect = (se_cluster / se_iid)**2 if se_iid > 0 else 1.0
    n_eff = round(n / max(1.0, design_effect), 1)

    ci_cluster_l = max(0.0, round(p_hat - 1.96 * se_cluster, 4))
    ci_cluster_u = min(1.0, round(p_hat + 1.96 * se_cluster, 4))

    return {
        "count": n,
        "hits": k,
        "rate": round(p_hat, 4),
        "ci_wilson": [wilson_l, wilson_u],
        "ci_cluster": [ci_cluster_l, ci_cluster_u],
        "se_cluster": round(se_cluster, 4),
        "design_effect": round(design_effect, 3),
        "n_eff": n_eff,
    }


def compute_overlapping_hansen_hodrick_se(errors: np.ndarray, horizon: int) -> float:
    """Hansen-Hodrick / Newey-West standard error adjustment for overlapping forward returns."""
    n = len(errors)
    if n <= horizon:
        return float(np.std(errors, ddof=1) / math.sqrt(n)) if n > 1 else 0.0

    e_centered = errors - np.mean(errors)
    gamma_0 = np.mean(e_centered**2)

    # Autocovariances up to lag horizon - 1
    weighted_cov_sum = 0.0
    for lag in range(1, horizon):
        cov_lag = np.mean(e_centered[lag:] * e_centered[:-lag])
        weight = 1.0 - (lag / horizon)  # Bartlett kernel
        weighted_cov_sum += 2.0 * weight * cov_lag

    spectral_var = max(1e-12, gamma_0 + weighted_cov_sum)
    return math.sqrt(spectral_var / n)


def main():
    print("=" * 80)
    print("ECHO INTELLIGENCE — MULTI-HORIZON ANALOGUE OUTCOME EXPERIMENT")
    print("Execution Label: HISTORICAL MULTI-HORIZON REPLAY")
    print("Timestamp:", datetime.now(timezone.utc).isoformat())
    print("=" * 80)

    db = SessionLocal()

    # 1. Load finalized historical daily candles for universe
    print("\n1. AUDITING & LOADING FINALIZED HISTORICAL CANDLES...")
    universe: Dict[str, Tuple[Instrument, pd.DataFrame, pd.DataFrame]] = {}
    weights_arr = np.array([DEFAULT_FEATURE_WEIGHTS.get(name, 1.0) for name in CORE_FEATURE_NAMES], dtype=float)

    for sym in SELECTED_SYMBOLS:
        inst = db.query(Instrument).filter(Instrument.symbol == sym, Instrument.exchange_code == "NSE").first()
        if not inst:
            raise RuntimeError(f"Missing required instrument: {sym}")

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
            }
            for c in candles
        ]
        df = pd.DataFrame(records)
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
        df = df.sort_values("timestamp").reset_index(drop=True)

        # Precompute causal rolling features for fast indexing
        _, feat_df = extract_features_dataframe(df, min_bars=50)
        universe[sym] = (inst, df, feat_df)
        print(f"  [{sym}] ID={inst.id}: {len(df)} candles ({df['timestamp'].iloc[0].date()} to {df['timestamp'].iloc[-1].date()})")

    db.close()

    # Determine maximum eligible bar index supporting all 3 horizons
    min_len = min(len(df) for _, df, _ in universe.values())
    max_eval_bar = min_len - max(HORIZONS) - 1
    total_bars_per_sym = max_eval_bar - WARMUP_BARS + 1
    total_obs = total_bars_per_sym * len(SELECTED_SYMBOLS)

    first_date = universe[SELECTED_SYMBOLS[0]][1]["timestamp"].iloc[WARMUP_BARS].date()
    last_eval_date = universe[SELECTED_SYMBOLS[0]][1]["timestamp"].iloc[max_eval_bar].date()
    last_outcome_date = universe[SELECTED_SYMBOLS[0]][1]["timestamp"].iloc[max_eval_bar + max(HORIZONS)].date()

    print(f"\n2. EXPERIMENTAL SCOPE & HORIZON COVERAGE:")
    print(f"  Evaluated Bar Range : Bars {WARMUP_BARS} to {max_eval_bar} ({total_bars_per_sym} bars per instrument)")
    print(f"  Total Observations  : {total_obs} across {len(SELECTED_SYMBOLS)} NSE instruments")
    print(f"  Query Date Window   : {first_date} to {last_eval_date}")
    print(f"  Final 10d Outcome   : Observed through {last_outcome_date}")
    print(f"  Tested Horizons     : 1-Day (t+1), 5-Day (t+5), 10-Day (t+10)")

    # Load 1-day baseline forecasts from Phase 8 historical replay results for comparison
    replay_baseline_map: Dict[Tuple[str, str], float] = {}
    if os.path.exists("docs/historical_replay_results.csv"):
        replay_df = pd.read_csv("docs/historical_replay_results.csv")
        for _, row in replay_df.iterrows():
            if pd.notna(row.get("forecasted_return")):
                date_val = row.get("date") or row.get("as_of_date") or row.get("timestamp")
                key = (str(row["instrument_id"]), str(pd.to_datetime(date_val).date()))
                replay_baseline_map[key] = float(row["forecasted_return"])
        print(f"  Loaded {len(replay_baseline_map)} existing 1-day baseline forecasts from Phase 8 replay.")

    # 3. Execute Chronological Simulation
    print("\n3. RUNNING CHRONOLOGICAL MULTI-HORIZON ANALOGUE SIMULATION...")
    results_records: List[Dict[str, Any]] = []
    t0 = time.perf_counter()

    for sym in SELECTED_SYMBOLS:
        inst, df, feat_df = universe[sym]
        inst_id = inst.id
        print(f"  Processing {sym} (Bars {WARMUP_BARS} to {max_eval_bar})...")

        for t in range(WARMUP_BARS, max_eval_bar + 1):
            q_ts = df["timestamp"].iloc[t]
            q_date_str = str(q_ts.date())
            ref_price = float(df["close"].iloc[t])

            # Trend & Volatility Regimes at T
            feat_row = feat_df.iloc[t]
            dist_sma20 = float(feat_row.get("dist_sma20", 0.0))
            dist_sma50 = float(feat_row.get("dist_sma50", 0.0))
            daily_vol_20 = float(feat_row.get("volatility", 0.015))  # 20-bar rolling volatility

            if dist_sma20 > 0 and dist_sma50 > 0:
                trend_regime = "RISING"
            elif dist_sma20 < 0 and dist_sma50 < 0:
                trend_regime = "FALLING"
            else:
                trend_regime = "SIDEWAYS"

            vol_regime = "ELEVATED" if daily_vol_20 > 0.025 else ("SUBDUED" if daily_vol_20 < 0.012 else "NORMAL")

            # -----------------------------------------------------------------
            # Candidate Retrieval (Cross-Instrument & Same-Instrument)
            # Strict Precedence: Only bars with timestamp < q_ts
            # Gap Rule: Same instrument requires bar index < t - 5
            # Outcome Availability: Candidate outcome at i + h must be <= q_ts
            # -----------------------------------------------------------------
            q_vec = feat_df.iloc[t][CORE_FEATURE_NAMES].values.astype(float)

            # Gather eligible candidate rows across all universe instruments
            candidates_cross: List[Dict[str, Any]] = []
            candidates_single: List[Dict[str, Any]] = []

            for c_sym, (c_inst, c_df, c_feat_df) in universe.items():
                is_same_inst = (c_inst.id == inst_id)
                # Eligible candidate indices
                c_mask = c_df["timestamp"] < q_ts
                if is_same_inst:
                    c_mask = c_mask & (c_df.index < (t - 5))

                c_indices = c_df.index[c_mask & (c_df.index >= 49)].tolist()
                for c_idx in c_indices:
                    cand_row = c_feat_df.iloc[c_idx][CORE_FEATURE_NAMES].values.astype(float)
                    if np.all(np.isnan(cand_row)):
                        continue

                    # Slice candidate dataframe strictly up to q_ts
                    c_slice = c_df[c_df["timestamp"] <= q_ts]
                    cand_obj = {
                        "instrument_id": c_inst.id,
                        "bar_index": c_idx,
                        "features": cand_row,
                        "df_ref": c_slice,
                    }
                    candidates_cross.append(cand_obj)
                    if is_same_inst:
                        candidates_single.append(cand_obj)

            # Compute analogue distributions for Cross-Instrument matching
            def process_candidate_pool(pool: List[Dict[str, Any]]) -> Dict[int, Any]:
                if not pool:
                    return {h: None for h in HORIZONS}

                cand_mat = np.array([c["features"] for c in pool], dtype=float)
                c_means = np.nanmean(cand_mat, axis=0)
                c_stds = np.nanstd(cand_mat, axis=0)
                c_stds = np.where(c_stds > 1e-8, c_stds, 1.0)

                norm_cand = (cand_mat - c_means) / c_stds
                norm_q = (q_vec - c_means) / c_stds
                mask = (~np.isnan(norm_cand)) & (~np.isnan(norm_q))[np.newaxis, :]

                dists = compute_weighted_distance(np.nan_to_num(norm_q), np.nan_to_num(norm_cand), weights_arr, mask)
                sims = distance_to_similarity(dists)

                matches = []
                for idx, c in enumerate(pool):
                    sim = float(sims[idx])
                    if sim < SIMILARITY_THRESHOLD:
                        continue
                    # Compute forward outcomes strictly within candidate's past slice
                    fwd, mfe, mae = compute_candidate_forward_outcomes(c["df_ref"], c["bar_index"], horizons=tuple(HORIZONS))
                    matches.append({
                        "instrument_id": c["instrument_id"],
                        "bar_index": c["bar_index"],
                        "similarity_score": round(sim, 4),
                        "forward_returns": fwd,
                        "max_favourable_excursion": mfe,
                        "max_adverse_excursion": mae,
                    })

                deov = deoverlap_candidates(matches, deoverlap_window_bars=DEOVERLAP_WINDOW)
                top_matches = deov[:TOP_K]

                stats = {}
                for h in HORIZONS:
                    stats[h] = compute_horizon_statistics(deov, horizon=h, independent_only=True)
                return stats

            stats_cross = process_candidate_pool(candidates_cross)
            stats_single = process_candidate_pool(candidates_single)

            # -----------------------------------------------------------------
            # FREEZE PREDICTIONS BEFORE REVEALING SUBSEQUENT OUTCOMES
            # -----------------------------------------------------------------
            row_record: Dict[str, Any] = {
                "instrument_id": inst_id,
                "symbol": sym,
                "bar_index": t,
                "as_of_date": q_date_str,
                "reference_price": round(ref_price, 2),
                "trend_regime": trend_regime,
                "vol_regime": vol_regime,
                "rolling_daily_vol_20": round(daily_vol_20, 6),
            }

            # Baseline 1-day forecast from Phase 8 replay
            phase8_key = (str(inst_id), q_date_str)
            row_record["baseline_1d_point_forecast"] = replay_baseline_map.get(phase8_key)

            # Evaluate each horizon
            for h in HORIZONS:
                target_idx = t + h
                outcome_ts = df["timestamp"].iloc[target_idx]
                outcome_price = float(df["close"].iloc[target_idx])
                realized_return = (outcome_price - ref_price) / ref_price

                # Direction classification
                if realized_return > DEADBAND:
                    realized_dir = "UP"
                elif realized_return < -DEADBAND:
                    realized_dir = "DOWN"
                else:
                    realized_dir = "FLAT"

                row_record[f"outcome_date_{h}d"] = str(outcome_ts.date())
                row_record[f"outcome_price_{h}d"] = round(outcome_price, 2)
                row_record[f"realized_return_{h}d"] = round(realized_return, 6)
                row_record[f"realized_dir_{h}d"] = realized_dir

                # 1. Cross-Instrument Analogue Envelopes (Primary)
                st_cr = stats_cross.get(h)
                if st_cr and st_cr.sample_size > 0:
                    q_cr = st_cr.quantiles
                    p10_cr = q_cr.get("p10")
                    p50_cr = q_cr.get("p50")
                    p90_cr = q_cr.get("p90")
                    mean_cr = st_cr.mean_return
                    width_cr = round(p90_cr - p10_cr, 6) if (p90_cr is not None and p10_cr is not None) else None
                    in_env_cr = bool(p10_cr <= realized_return <= p90_cr) if (p10_cr is not None and p90_cr is not None) else None
                    p50_err_cr = round(p50_cr - realized_return, 6) if p50_cr is not None else None
                    p50_dir_cr = "UP" if (p50_cr or 0) > DEADBAND else ("DOWN" if (p50_cr or 0) < -DEADBAND else "FLAT")

                    row_record[f"analogue_n_{h}d"] = st_cr.sample_size
                    row_record[f"analogue_p10_{h}d"] = p10_cr
                    row_record[f"analogue_p50_{h}d"] = p50_cr
                    row_record[f"analogue_p90_{h}d"] = p90_cr
                    row_record[f"analogue_mean_{h}d"] = mean_cr
                    row_record[f"analogue_width_{h}d"] = width_cr
                    row_record[f"in_analogue_envelope_{h}d"] = in_env_cr
                    row_record[f"analogue_p50_error_{h}d"] = p50_err_cr
                    row_record[f"analogue_p50_dir_{h}d"] = p50_dir_cr
                    row_record[f"analogue_p50_dir_correct_{h}d"] = (p50_dir_cr == realized_dir)
                else:
                    row_record[f"analogue_n_{h}d"] = 0
                    row_record[f"analogue_p10_{h}d"] = None
                    row_record[f"analogue_p50_{h}d"] = None
                    row_record[f"analogue_p90_{h}d"] = None
                    row_record[f"analogue_mean_{h}d"] = None
                    row_record[f"analogue_width_{h}d"] = None
                    row_record[f"in_analogue_envelope_{h}d"] = None
                    row_record[f"analogue_p50_error_{h}d"] = None
                    row_record[f"analogue_p50_dir_{h}d"] = None
                    row_record[f"analogue_p50_dir_correct_{h}d"] = None

                # 2. Single-Instrument Analogue Envelopes (Secondary Comparison)
                st_sg = stats_single.get(h)
                if st_sg and st_sg.sample_size > 0:
                    q_sg = st_sg.quantiles
                    p10_sg = q_sg.get("p10")
                    p50_sg = q_sg.get("p50")
                    p90_sg = q_sg.get("p90")
                    width_sg = round(p90_sg - p10_sg, 6) if (p90_sg is not None and p10_sg is not None) else None
                    in_env_sg = bool(p10_sg <= realized_return <= p90_sg) if (p10_sg is not None and p90_sg is not None) else None
                    row_record[f"single_n_{h}d"] = st_sg.sample_size
                    row_record[f"single_p10_{h}d"] = p10_sg
                    row_record[f"single_p50_{h}d"] = p50_sg
                    row_record[f"single_p90_{h}d"] = p90_sg
                    row_record[f"single_width_{h}d"] = width_sg
                    row_record[f"in_single_envelope_{h}d"] = in_env_sg
                else:
                    row_record[f"single_n_{h}d"] = 0
                    row_record[f"single_p10_{h}d"] = None
                    row_record[f"single_p50_{h}d"] = None
                    row_record[f"single_p90_{h}d"] = None
                    row_record[f"single_width_{h}d"] = None
                    row_record[f"in_single_envelope_{h}d"] = None

                # 3. Baseline A: Rolling 20-Day Volatility Gaussian Interval (Nominal 80% Envelope)
                # For Gaussian, 80% coverage corresponds to [-1.28155 * sigma_h, +1.28155 * sigma_h]
                vol_h = daily_vol_20 * math.sqrt(h)
                vol_band_l = -1.28155156554 * vol_h
                vol_band_u = +1.28155156554 * vol_h
                vol_width = round(vol_band_u - vol_band_l, 6)
                in_vol_band = bool(vol_band_l <= realized_return <= vol_band_u)

                row_record[f"vol_band_lower_{h}d"] = round(vol_band_l, 6)
                row_record[f"vol_band_upper_{h}d"] = round(vol_band_u, 6)
                row_record[f"vol_band_width_{h}d"] = vol_width
                row_record[f"in_vol_band_{h}d"] = in_vol_band

                # 4. Baseline B: Unconditional Historical Quantile Envelope up to T
                # Computed from all causal h-day returns on this instrument prior to T
                if t >= 50 + h:
                    prior_closes = df["close"].iloc[: t + 1].values
                    prior_h_rets = (prior_closes[h:] - prior_closes[:-h]) / prior_closes[:-h]
                    uncond_p10 = float(np.percentile(prior_h_rets, 10))
                    uncond_p50 = float(np.percentile(prior_h_rets, 50))
                    uncond_p90 = float(np.percentile(prior_h_rets, 90))
                    uncond_width = round(uncond_p90 - uncond_p10, 6)
                    in_uncond = bool(uncond_p10 <= realized_return <= uncond_p90)
                else:
                    uncond_p10 = uncond_p50 = uncond_p90 = uncond_width = None
                    in_uncond = None

                row_record[f"uncond_p10_{h}d"] = round(uncond_p10, 6) if uncond_p10 is not None else None
                row_record[f"uncond_p50_{h}d"] = round(uncond_p50, 6) if uncond_p50 is not None else None
                row_record[f"uncond_p90_{h}d"] = round(uncond_p90, 6) if uncond_p90 is not None else None
                row_record[f"uncond_width_{h}d"] = uncond_width
                row_record[f"in_uncond_envelope_{h}d"] = in_uncond

                # 5. Baseline C: Zero-Return Point Forecast (R = 0)
                row_record[f"zero_abs_error_{h}d"] = round(abs(realized_return), 6)

                # 6. Baseline D: Lagged Momentum Rule (Prior h-day return direction)
                if t >= h:
                    prior_ret_h = (ref_price - float(df["close"].iloc[t - h])) / float(df["close"].iloc[t - h])
                    lag_dir = "UP" if prior_ret_h > DEADBAND else ("DOWN" if prior_ret_h < -DEADBAND else "FLAT")
                    lag_correct = (lag_dir == realized_dir)
                else:
                    lag_dir = None
                    lag_correct = None

                row_record[f"lagged_mom_dir_{h}d"] = lag_dir
                row_record[f"lagged_mom_correct_{h}d"] = lag_correct

            results_records.append(row_record)

    elapsed = time.perf_counter() - t0
    print(f"\n  Simulation complete! Processed {len(results_records)} observations in {elapsed:.2f} seconds ({len(results_records)/elapsed:.1f} bars/sec).")

    # 4. Save CSV Artifact
    results_df = pd.DataFrame(results_records)
    results_df.to_csv(OUTPUT_CSV_PATH, index=False)
    print(f"  Saved raw simulation results to {OUTPUT_CSV_PATH} ({len(results_df)} rows)")

    # 5. Chronological Partitioning (Exploratory 70% vs Holdout 30%)
    unique_dates = sorted(results_df["as_of_date"].unique())
    n_dates = len(unique_dates)
    split_idx = int(math.floor(n_dates * 0.70))
    train_dates = set(unique_dates[:split_idx])
    hold_dates = set(unique_dates[split_idx:])

    train_df = results_df[results_df["as_of_date"].isin(train_dates)].copy()
    hold_df = results_df[results_df["as_of_date"].isin(hold_dates)].copy()

    print(f"\n4. STATISTICAL EVALUATION BY HORIZON & PARTITION:")
    print(f"  Full Dataset   : {len(results_df)} rows across {n_dates} dates ({unique_dates[0]} to {unique_dates[-1]})")
    print(f"  In-Sample 70%  : {len(train_df)} rows across {len(train_dates)} dates ({unique_dates[0]} to {unique_dates[split_idx-1]})")
    print(f"  Holdout 30%    : {len(hold_df)} rows across {len(hold_dates)} dates ({unique_dates[split_idx]} to {unique_dates[-1]})")

    # Evaluation function across subsets
    def evaluate_horizon(df_sub: pd.DataFrame, h: int, label: str) -> Dict[str, Any]:
        env_col = f"in_analogue_envelope_{h}d"
        width_col = f"analogue_width_{h}d"
        p50_err_col = f"analogue_p50_error_{h}d"
        dir_corr_col = f"analogue_p50_dir_correct_{h}d"
        vol_env_col = f"in_vol_band_{h}d"
        vol_width_col = f"vol_band_width_{h}d"
        uncond_env_col = f"in_uncond_envelope_{h}d"
        uncond_width_col = f"uncond_width_{h}d"
        zero_err_col = f"zero_abs_error_{h}d"
        lag_corr_col = f"lagged_mom_correct_{h}d"

        # 1. Analogue Envelope Coverage
        cov_res = compute_cluster_robust_coverage_ci(df_sub, env_col)
        vol_cov_res = compute_cluster_robust_coverage_ci(df_sub, vol_env_col)
        uncond_cov_res = compute_cluster_robust_coverage_ci(df_sub, uncond_env_col)

        # 2. Interval Widths
        sub_valid_env = df_sub[df_sub[width_col].notna()]
        mean_width = float(sub_valid_env[width_col].mean()) if len(sub_valid_env) > 0 else 0.0
        median_width = float(sub_valid_env[width_col].median()) if len(sub_valid_env) > 0 else 0.0
        vol_mean_width = float(df_sub[vol_width_col].mean()) if len(df_sub) > 0 else 0.0
        uncond_valid = df_sub[df_sub[uncond_width_col].notna()]
        uncond_mean_width = float(uncond_valid[uncond_width_col].mean()) if len(uncond_valid) > 0 else 0.0

        # 3. P50 Point Errors vs Baselines
        sub_p50 = df_sub[df_sub[p50_err_col].notna()]
        if len(sub_p50) > 0:
            errs = sub_p50[p50_err_col].values
            p50_mae = float(np.mean(np.abs(errs)))
            p50_medae = float(np.median(np.abs(errs)))
            p50_rmse = float(math.sqrt(np.mean(errs**2)))
            # Overlapping Hansen-Hodrick adjusted SE of MAE
            hh_se_mae = compute_overlapping_hansen_hodrick_se(np.abs(errs), horizon=h)
        else:
            p50_mae = p50_medae = p50_rmse = hh_se_mae = None

        # Zero baseline MAE
        zero_mae = float(df_sub[zero_err_col].mean())
        zero_rmse = float(math.sqrt(np.mean(df_sub[zero_err_col]**2)))

        # 4. Directional Accuracy
        sub_dir = df_sub[df_sub[dir_corr_col].notna()]
        if len(sub_dir) > 0:
            dir_k = int(sub_dir[dir_corr_col].sum())
            dir_n = len(sub_dir)
            dir_acc = round(dir_k / dir_n, 4)
            dir_ci = compute_wilson_ci(dir_k, dir_n)
        else:
            dir_acc, dir_ci = None, [0.0, 0.0]

        # Lagged momentum accuracy
        sub_lag = df_sub[df_sub[lag_corr_col].notna()]
        lag_acc = round(sub_lag[lag_corr_col].sum() / len(sub_lag), 4) if len(sub_lag) > 0 else 0.0

        # Majority class accuracy
        real_dirs = df_sub[f"realized_dir_{h}d"].value_counts()
        maj_dir = real_dirs.index[0]
        maj_acc = round(real_dirs.iloc[0] / len(df_sub), 4)

        return {
            "subset": label,
            "horizon_days": h,
            "observations": len(df_sub),
            "envelope_coverage": {
                "analogue_p10_p90_coverage": cov_res["rate"],
                "analogue_coverage_wilson_95": cov_res["ci_wilson"],
                "analogue_coverage_cluster_robust_95": cov_res["ci_cluster"],
                "analogue_coverage_design_effect": cov_res["design_effect"],
                "analogue_coverage_n_eff": cov_res["n_eff"],
                "rolling_vol_coverage": vol_cov_res["rate"],
                "unconditional_coverage": uncond_cov_res["rate"],
                "nominal_expected_coverage": 0.80,
            },
            "interval_widths": {
                "analogue_mean_width": round(mean_width, 6),
                "analogue_median_width": round(median_width, 6),
                "rolling_vol_mean_width": round(vol_mean_width, 6),
                "unconditional_mean_width": round(uncond_mean_width, 6),
                "width_compression_vs_vol_pct": round((mean_width - vol_mean_width) / vol_mean_width * 100, 2),
            },
            "point_forecast_errors": {
                "p50_mae": round(p50_mae, 6) if p50_mae else None,
                "p50_medae": round(p50_medae, 6) if p50_medae else None,
                "p50_rmse": round(p50_rmse, 6) if p50_rmse else None,
                "p50_mae_hansen_hodrick_se": round(hh_se_mae, 6) if hh_se_mae else None,
                "zero_baseline_mae": round(zero_mae, 6),
                "zero_baseline_rmse": round(zero_rmse, 6),
                "p50_excess_mae_vs_zero": round(p50_mae - zero_mae, 6) if p50_mae else None,
            },
            "directional_metrics": {
                "p50_directional_accuracy": dir_acc,
                "p50_directional_ci_95": dir_ci,
                "majority_class_direction": maj_dir,
                "majority_class_accuracy": maj_acc,
                "lagged_momentum_accuracy": lag_acc,
                "random_walk_accuracy": 0.50,
            },
        }

    summary_horizons = {}
    for h in HORIZONS:
        full_res = evaluate_horizon(results_df, h, "full_dataset")
        train_res = evaluate_horizon(train_df, h, "in_sample_70")
        hold_res = evaluate_horizon(hold_df, h, "holdout_30")
        summary_horizons[f"{h}d"] = {
            "full_dataset": full_res,
            "in_sample_70pct": train_res,
            "holdout_30pct": hold_res,
        }

        print(f"\n  --- HORIZON {h}-DAY EVALUATION ---")
        print(f"    Full Data Coverage (P10-P90) : {full_res['envelope_coverage']['analogue_p10_p90_coverage']*100:.2f}% (Nominal 80.0%) | Cluster CI: [{full_res['envelope_coverage']['analogue_coverage_cluster_robust_95'][0]*100:.1f}%, {full_res['envelope_coverage']['analogue_coverage_cluster_robust_95'][1]*100:.1f}%]")
        print(f"    Holdout Coverage (P10-P90)   : {hold_res['envelope_coverage']['analogue_p10_p90_coverage']*100:.2f}% | Rolling Vol: {hold_res['envelope_coverage']['rolling_vol_coverage']*100:.2f}% | Uncond: {hold_res['envelope_coverage']['unconditional_coverage']*100:.2f}%")
        print(f"    Interval Width (P90-P10)     : Analogue: {full_res['interval_widths']['analogue_mean_width']*100:.2f}% vs Vol Band: {full_res['interval_widths']['rolling_vol_mean_width']*100:.2f}%")
        print(f"    Holdout P50 MAE vs Zero MAE  : P50 MAE = {hold_res['point_forecast_errors']['p50_mae']*100:.3f}% vs Zero MAE = {hold_res['point_forecast_errors']['zero_baseline_mae']*100:.3f}%")
        print(f"    Holdout Directional Accuracy : P50: {hold_res['directional_metrics']['p50_directional_accuracy']*100:.2f}% vs Majority: {hold_res['directional_metrics']['majority_class_accuracy']*100:.2f}% vs Lag Mom: {hold_res['directional_metrics']['lagged_momentum_accuracy']*100:.2f}%")

    # 5. Subgroup Analysis: By Instrument
    print("\n5. SUBGROUP ANALYSIS BY INSTRUMENT (HOLDOUT 30%):")
    inst_summary = {}
    for sym in SELECTED_SYMBOLS:
        sub_inst = hold_df[hold_df["symbol"] == sym]
        sym_res = {}
        for h in HORIZONS:
            cov = float(sub_inst[f"in_analogue_envelope_{h}d"].mean()) if len(sub_inst) > 0 else 0.0
            width = float(sub_inst[f"analogue_width_{h}d"].mean()) if len(sub_inst) > 0 else 0.0
            mae = float(np.mean(np.abs(sub_inst[f"analogue_p50_error_{h}d"].dropna().values))) if len(sub_inst[f"analogue_p50_error_{h}d"].dropna()) > 0 else 0.0
            dir_acc = float(sub_inst[f"analogue_p50_dir_correct_{h}d"].mean()) if len(sub_inst) > 0 else 0.0
            sym_res[f"{h}d"] = {
                "coverage": round(cov, 4),
                "mean_width": round(width, 6),
                "p50_mae": round(mae, 6),
                "dir_acc": round(dir_acc, 4),
            }
        inst_summary[sym] = {"holdout_bars": len(sub_inst), "horizons": sym_res}
        print(f"    {sym:10s} (N={len(sub_inst)}): 1d Cov={sym_res['1d']['coverage']*100:.1f}%, 5d Cov={sym_res['5d']['coverage']*100:.1f}%, 10d Cov={sym_res['10d']['coverage']*100:.1f}%")

    # 6. Subgroup Analysis: By Trend Regime
    print("\n6. SUBGROUP ANALYSIS BY TREND REGIME (HOLDOUT 30%):")
    regime_summary = {}
    for reg in ["FALLING", "RISING", "SIDEWAYS"]:
        sub_reg = hold_df[hold_df["trend_regime"] == reg]
        reg_res = {}
        for h in HORIZONS:
            if len(sub_reg) > 0 and sub_reg[f"in_analogue_envelope_{h}d"].notna().sum() > 0:
                cov = float(sub_reg[f"in_analogue_envelope_{h}d"].dropna().mean())
                width = float(sub_reg[f"analogue_width_{h}d"].dropna().mean())
                mae = float(np.mean(np.abs(sub_reg[f"analogue_p50_error_{h}d"].dropna().values))) if len(sub_reg[f"analogue_p50_error_{h}d"].dropna()) > 0 else 0.0
            else:
                cov, width, mae = 0.0, 0.0, 0.0
            reg_res[f"{h}d"] = {
                "coverage": round(cov, 4),
                "mean_width": round(width, 6),
                "p50_mae": round(mae, 6),
            }
        regime_summary[reg] = {"holdout_bars": len(sub_reg), "horizons": reg_res}
        print(f"    {reg:10s} (N={len(sub_reg):2d}): 1d Cov={reg_res['1d']['coverage']*100:.1f}%, 5d Cov={reg_res['5d']['coverage']*100:.1f}%, 10d Cov={reg_res['10d']['coverage']*100:.1f}%")

    # 7. Single vs Cross Instrument Matching Comparison
    print("\n7. SINGLE-INSTRUMENT VS CROSS-INSTRUMENT ENVELOPE COMPARISON:")
    single_vs_cross = {}
    for h in HORIZONS:
        valid_sg = results_df[results_df[f"in_single_envelope_{h}d"].notna()]
        valid_cr = results_df[results_df[f"in_analogue_envelope_{h}d"].notna()]
        sg_cov = float(valid_sg[f"in_single_envelope_{h}d"].mean()) if len(valid_sg) > 0 else 0.0
        cr_cov = float(valid_cr[f"in_analogue_envelope_{h}d"].mean()) if len(valid_cr) > 0 else 0.0
        sg_n = float(valid_sg[f"single_n_{h}d"].mean()) if len(valid_sg) > 0 else 0.0
        cr_n = float(valid_cr[f"analogue_n_{h}d"].mean()) if len(valid_cr) > 0 else 0.0

        single_vs_cross[f"{h}d"] = {
            "single_instrument": {
                "valid_evaluable_bars": len(valid_sg),
                "mean_matches_per_bar": round(sg_n, 1),
                "coverage": round(sg_cov, 4),
            },
            "cross_instrument": {
                "valid_evaluable_bars": len(valid_cr),
                "mean_matches_per_bar": round(cr_n, 1),
                "coverage": round(cr_cov, 4),
            },
        }
        print(f"    Horizon {h}d: Single N={sg_n:.1f} (Cov={sg_cov*100:.1f}%, valid bars={len(valid_sg)}) vs Cross N={cr_n:.1f} (Cov={cr_cov*100:.1f}%, valid bars={len(valid_cr)})")

    # 8. Save Machine-Readable JSON Artifact
    summary_payload = {
        "analysis": "ECHO Multi-Horizon Analogue Outcome Experiment",
        "csv_source": OUTPUT_CSV_PATH,
        "total_observations": total_obs,
        "unique_calendar_dates": n_dates,
        "date_range": [str(first_date), str(last_eval_date)],
        "instruments": SELECTED_SYMBOLS,
        "horizons_evaluated": HORIZONS,
        "similarity_threshold": SIMILARITY_THRESHOLD,
        "top_k": TOP_K,
        "deoverlap_window_bars": DEOVERLAP_WINDOW,
        "chronological_partitions": {
            "in_sample_70pct": {
                "observations": len(train_df),
                "dates": len(train_dates),
                "start_date": unique_dates[0],
                "end_date": unique_dates[split_idx - 1],
            },
            "holdout_30pct": {
                "observations": len(hold_df),
                "dates": len(hold_dates),
                "start_date": unique_dates[split_idx],
                "end_date": unique_dates[-1],
            },
        },
        "horizon_evaluations": summary_horizons,
        "instrument_breakdown_holdout": inst_summary,
        "trend_regime_breakdown_holdout": regime_summary,
        "single_vs_cross_instrument": single_vs_cross,
        "execution_duration_seconds": round(elapsed, 2),
    }

    with open(OUTPUT_JSON_PATH, "w") as f:
        json.dump(summary_payload, f, indent=2)
    print(f"\n  Saved machine-readable summary to {OUTPUT_JSON_PATH}")

    print("\n" + "=" * 80)
    print("MULTI-HORIZON ANALOGUE EXPERIMENT COMPLETED SUCCESSFULLY")
    print("=" * 80)


if __name__ == "__main__":
    main()
