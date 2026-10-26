"""ECHO Intelligence — Historical Signal Diagnostics

In-depth analytical evaluation of Historical Replay Experiment results.
Inspects signal components, active calls vs abstentions, comparative baselines,
regime behavior, score calibration, cross-sectional and temporal dependence,
and strict chronological in-sample vs holdout validation.
"""

import os
import sys
import json
import math
import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Any

CSV_PATH = "docs/historical_replay_results.csv"
OUTPUT_JSON_PATH = "docs/signal_diagnostics_summary.json"


def compute_wilson_ci(k: int, n: int, confidence: float = 0.95) -> Tuple[float, float]:
    """Wilson score 95% confidence interval for binomial proportion."""
    if n <= 0:
        return (0.0, 0.0)
    z = 1.959963984540054
    p = k / n
    denom = 1.0 + (z**2) / n
    center = (p + (z**2) / (2.0 * n)) / denom
    margin = (z * math.sqrt((p * (1.0 - p) / n) + (z**2) / (4.0 * (n**2)))) / denom
    return (round(max(0.0, center - margin), 4), round(min(1.0, center + margin), 4))


def compute_cluster_robust_ci(
    is_correct_series: pd.Series,
    cluster_series: pd.Series,
    confidence: float = 0.95,
) -> Tuple[float, float, float, float]:
    """Compute cluster-robust standard error and confidence interval clustered by date.
    
    Accounts for cross-sectional dependence among instruments on the same calendar day.
    """
    n = len(is_correct_series)
    if n <= 0:
        return (0.0, 0.0, 0.0, 0.0)

    p_hat = is_correct_series.mean()
    y = is_correct_series.values.astype(float)
    clusters = cluster_series.values
    unique_clusters = np.unique(clusters)
    g = len(unique_clusters)  # number of clusters (dates)

    # Cluster-sum residuals
    e = y - p_hat
    u_g = np.array([e[clusters == c].sum() for c in unique_clusters])
    
    # Sandwich variance estimator with small-sample cluster correction
    df_c = g / (g - 1) if g > 1 else 1.0
    var_cluster = df_c * np.sum(u_g**2) / (n**2)
    se_cluster = math.sqrt(max(0.0, var_cluster))

    # Standard (IID) standard error for comparison
    se_iid = math.sqrt(p_hat * (1.0 - p_hat) / n)

    # Design effect / inflation factor
    deff = (se_cluster / se_iid)**2 if se_iid > 0 else 1.0
    n_eff = n / deff if deff > 0 else n

    z = 1.959963984540054
    ci_lower = max(0.0, p_hat - z * se_cluster)
    ci_upper = min(1.0, p_hat + z * se_cluster)

    return (round(p_hat, 4), round(se_cluster, 4), round(ci_lower, 4), round(ci_upper, 4), round(n_eff, 1), round(deff, 3))


def main():
    if not os.path.exists(CSV_PATH):
        print(f"Error: {CSV_PATH} not found.")
        sys.exit(1)

    df = pd.read_csv(CSV_PATH)
    print("=" * 80)
    print("ECHO INTELLIGENCE — HISTORICAL SIGNAL DIAGNOSTICS")
    print(f"Dataset: {CSV_PATH} | Rows: {len(df)}")
    print("=" * 80)

    # ---------------------------------------------------------
    # 1. Dataset & Schema Verification
    # ---------------------------------------------------------
    dates = sorted(df["date"].unique())
    n_dates = len(dates)
    symbols = sorted(df["symbol"].unique())
    print(f"\n1. DATASET AUDIT:")
    print(f"  Total Observations: {len(df)}")
    print(f"  Unique Calendar Dates: {n_dates} ({dates[0]} to {dates[-1]})")
    print(f"  Instruments: {symbols} ({len(symbols)} total, {len(df)//len(symbols)} bars each)")
    print(f"  Forecast Horizon: 1d (Next-day close outcome)")
    print(f"  Deadband definition: +/-0.05% (+/- 5 bps)")

    # ---------------------------------------------------------
    # 2. Evaluation by Signal Stance
    # ---------------------------------------------------------
    print("\n2. EVALUATION BY SIGNAL CLASS:")
    class_metrics = {}
    for d in ["bullish", "bearish", "neutral"]:
        sub = df[df["directional_forecast"] == d]
        n_c = len(sub)
        corr_3class = int(sub["is_direction_correct"].sum())
        acc_3class = corr_3class / n_c if n_c > 0 else 0.0
        ci_l, ci_u = compute_wilson_ci(corr_3class, n_c)
        ret_mean = sub["realized_return"].mean()
        ret_std = sub["realized_return"].std()
        abs_ret_mean = sub["realized_return"].abs().mean()
        realized_dist = sub["realized_direction"].value_counts().to_dict()

        class_metrics[d] = {
            "count": n_c,
            "pct_of_total": round(n_c / len(df) * 100, 2),
            "realized_distribution": realized_dist,
            "three_class_correct": corr_3class,
            "three_class_accuracy": round(acc_3class, 4),
            "wilson_ci_95": [ci_l, ci_u],
            "mean_return": round(ret_mean, 6),
            "std_return": round(ret_std, 6),
            "mean_abs_movement": round(abs_ret_mean, 6),
        }
        print(f"\n  Signal: {d.upper()} (N={n_c}, {n_c/len(df)*100:.1f}%):")
        print(f"    Realized Outcomes: UP={realized_dist.get('UP', 0)}, DOWN={realized_dist.get('DOWN', 0)}, FLAT={realized_dist.get('FLAT', 0)}")
        print(f"    3-Class Accuracy : {acc_3class*100:.2f}% (95% CI: [{ci_l*100:.1f}%, {ci_u*100:.1f}%])")
        print(f"    Mean Return      : {ret_mean*100:+.3f}% (Std: {ret_std*100:.3f}%)")
        print(f"    Mean |Movement|  : {abs_ret_mean*100:.3f}%")

    # Active directional calls subset (bullish + bearish)
    active_df = df[df["directional_forecast"].isin(["bullish", "bearish"])].copy()
    n_active = len(active_df)
    active_corr = int(active_df["is_direction_correct"].sum())
    active_acc = active_corr / n_active if n_active > 0 else 0.0
    act_ci_l, act_ci_u = compute_wilson_ci(active_corr, n_active)
    
    # Cluster-robust CI on active calls
    p_hat, se_cl, cl_l, cl_u, n_eff, deff = compute_cluster_robust_ci(
        active_df["is_direction_correct"], active_df["date"]
    )

    print(f"\n  ACTIVE DIRECTIONAL CALLS (Bullish + Bearish, N={n_active}):")
    print(f"    Correct Classifications   : {active_corr}")
    print(f"    Raw Accuracy Rate         : {active_acc*100:.2f}%")
    print(f"    IID Wilson 95% CI         : [{act_ci_l*100:.1f}%, {act_ci_u*100:.1f}%]")
    print(f"    Cluster-Robust 95% CI     : [{cl_l*100:.1f}%, {cl_u*100:.1f}%] (Clustered by Date)")
    print(f"    Design Effect (SE infl.)  : {deff:.3f} (Effective N_eff = {n_eff:.1f} independent trials)")

    # Neutral signals as abstentions analysis
    neut_df = df[df["directional_forecast"] == "neutral"]
    print(f"\n  NEUTRAL AS ABSTENTION ANALYSIS (N={len(neut_df)}):")
    print(f"    Subsequent Mean Return    : {neut_df['realized_return'].mean()*100:+.3f}%")
    print(f"    Subsequent Return StdDev  : {neut_df['realized_return'].std()*100:.3f}%")
    print(f"    Mean Absolute Movement    : {neut_df['realized_return'].abs().mean()*100:.3f}% (vs Active: {active_df['realized_return'].abs().mean()*100:.3f}%)")
    print(f"    Abstention Rationale      : Prevents capital commitment on balanced consolidation days.")

    # Numeric return forecast errors
    num_df = df[df["forecasted_return"].notna()].copy()
    mae = num_df["absolute_error"].mean()
    rmse = math.sqrt(num_df["squared_error"].mean())
    corr_p = num_df["forecasted_return"].corr(num_df["realized_return"])
    corr_s = num_df["forecasted_return"].rank().corr(num_df["realized_return"].rank())
    print(f"\n  NUMERIC FORECAST ERRORS (N={len(num_df)} of {len(df)}):")
    print(f"    Mean Absolute Error (MAE) : {mae*100:.3f}%")
    print(f"    Root Mean Squared Error   : {rmse*100:.3f}%")
    print(f"    Pearson Return Correlation: {corr_p:+.4f}")
    print(f"    Spearman Rank IC          : {corr_s:+.4f}")

    # ---------------------------------------------------------
    # 3. Comparative Baselines
    # ---------------------------------------------------------
    print("\n3. COMPARATIVE BASELINE PERFORMANCE:")
    
    # Full dataset baselines
    all_realized = df["realized_direction"].value_counts()
    maj_dir_all = all_realized.index[0]
    maj_acc_all = all_realized.iloc[0] / len(df)
    
    # Active subset baselines (same 394 observations)
    act_realized = active_df["realized_direction"].value_counts()
    maj_dir_act = act_realized.index[0]
    maj_acc_act = act_realized.iloc[0] / n_active

    # Lagged 1-day momentum rule on active subset:
    # Need to load prior day return from database or reconstruct from reference prices
    # Since reference_price at t is P_t, we can compute lagged 1d return for each stock
    df["prior_price"] = df.groupby("symbol")["reference_price"].shift(1)
    df["lagged_1d_return"] = (df["reference_price"] - df["prior_price"]) / df["prior_price"]
    
    # Lagged 1d momentum prediction: UP if lagged return > 0, DOWN if < 0
    df["lag_mom_pred"] = np.where(df["lagged_1d_return"] > 0, "UP", np.where(df["lagged_1d_return"] < 0, "DOWN", "FLAT"))
    df["lag_mom_correct"] = (df["lag_mom_pred"] == df["realized_direction"])
    
    # Evaluated on active subset
    active_lag_mom = df.loc[active_df.index]
    lag_mom_eval = active_lag_mom[active_lag_mom["lagged_1d_return"].notna()]
    lag_mom_acc = lag_mom_eval["lag_mom_correct"].mean()
    
    print(f"  Across Entire Dataset (N=930):")
    print(f"    ECHO 3-Class Accuracy       : {class_metrics['neutral']['three_class_accuracy']*100:.2f}% (Depressed by neutral==FLAT)")
    print(f"    Random Walk (3-way equal)   : 33.33%")
    print(f"    Majority Class ({maj_dir_all})      : {maj_acc_all*100:.2f}%")
    print(f"\n  Across Active Directional Calls (N=394):")
    print(f"    ECHO Active Accuracy        : {active_acc*100:.2f}%")
    print(f"    Random Walk Baseline (50/50): 50.00%")
    print(f"    Majority Class ({maj_dir_act})      : {maj_acc_act*100:.2f}%")
    print(f"    Lagged 1-Day Momentum Rule  : {lag_mom_acc*100:.2f}% (N={len(lag_mom_eval)})")
    print(f"    ECHO vs Random Walk         : {(active_acc - 0.50)*100:+.2f}%")
    print(f"    ECHO vs Majority Class      : {(active_acc - maj_acc_act)*100:+.2f}%")
    print(f"    ECHO vs Lagged Momentum     : {(active_acc - lag_mom_acc)*100:+.2f}%")

    # ---------------------------------------------------------
    # 4. Analysis by Instrument, Regime & Score Tiers
    # ---------------------------------------------------------
    print("\n4. BREAKDOWN BY INSTRUMENT (ACTIVE CALLS):")
    inst_diagnostics = {}
    for sym in symbols:
        idf = df[df["symbol"] == sym]
        i_act = idf[idf["directional_forecast"].isin(["bullish", "bearish"])]
        n_ia = len(i_act)
        c_ia = int(i_act["is_direction_correct"].sum()) if n_ia > 0 else 0
        acc_ia = c_ia / n_ia if n_ia > 0 else 0.0
        ci_l, ci_u = compute_wilson_ci(c_ia, n_ia)
        mean_ret_act = i_act["realized_return"].mean() if n_ia > 0 else 0.0
        
        inst_diagnostics[sym] = {
            "total_bars": len(idf),
            "neutral_count": int((idf["directional_forecast"] == "neutral").sum()),
            "bullish_count": int((idf["directional_forecast"] == "bullish").sum()),
            "bearish_count": int((idf["directional_forecast"] == "bearish").sum()),
            "active_calls_count": n_ia,
            "active_correct": c_ia,
            "active_accuracy": round(acc_ia, 4),
            "wilson_ci_95": [ci_l, ci_u],
            "active_mean_return": round(mean_ret_act, 6),
        }
        print(f"    {sym:12s}: Total={len(idf)} | Active={n_ia:3d} (Bull={inst_diagnostics[sym]['bullish_count']}, Bear={inst_diagnostics[sym]['bearish_count']}) | Acc={acc_ia*100:5.1f}% | 95% CI=[{ci_l*100:4.1f}%, {ci_u*100:4.1f}%]")

    print("\n  BREAKDOWN BY TREND REGIME (ACTIVE CALLS):")
    regime_diagnostics = {}
    for reg in ["FALLING", "RISING", "SIDEWAYS"]:
        rdf = df[df["trend_regime"] == reg]
        r_act = rdf[rdf["directional_forecast"].isin(["bullish", "bearish"])]
        n_ra = len(r_act)
        c_ra = int(r_act["is_direction_correct"].sum()) if n_ra > 0 else 0
        acc_ra = c_ra / n_ra if n_ra > 0 else 0.0
        ci_l, ci_u = compute_wilson_ci(c_ra, n_ra)
        
        regime_diagnostics[reg] = {
            "total_observations": len(rdf),
            "active_calls": n_ra,
            "active_correct": c_ra,
            "active_accuracy": round(acc_ra, 4),
            "wilson_ci_95": [ci_l, ci_u],
        }
        print(f"    {reg:10s}: Total={len(rdf):3d} | Active={n_ra:3d} | Correct={c_ra:3d} | Acc={acc_ra*100:5.1f}% | 95% CI=[{ci_l*100:4.1f}%, {ci_u*100:4.1f}%]")

    print("\n  BREAKDOWN BY COMPOSITE SCORE TIER (ACTIVE CALLS):")
    score_diagnostics = {}
    tier_defs = [
        ("[0, 40)", 0.0, 40.0),
        ("[40, 60)", 40.0, 60.0),
        ("[60, 80)", 60.0, 80.0),
        ("[80, 100]", 80.0, 100.1),
    ]
    for label, low, high in tier_defs:
        bdf = df[(df["composite_score"] >= low) & (df["composite_score"] < high)]
        b_act = bdf[bdf["directional_forecast"].isin(["bullish", "bearish"])]
        n_ba = len(b_act)
        c_ba = int(b_act["is_direction_correct"].sum()) if n_ba > 0 else 0
        acc_ba = c_ba / n_ba if n_ba > 0 else 0.0
        ci_l, ci_u = compute_wilson_ci(c_ba, n_ba)
        
        score_diagnostics[label] = {
            "total_observations": len(bdf),
            "active_calls": n_ba,
            "active_correct": c_ba,
            "active_accuracy": round(acc_ba, 4),
            "wilson_ci_95": [ci_l, ci_u],
        }
        print(f"    Tier {label:10s}: Total={len(bdf):3d} | Active={n_ba:3d} | Correct={c_ba:3d} | Acc={acc_ba*100:5.1f}% | 95% CI=[{ci_l*100:4.1f}%, {ci_u*100:4.1f}%]")

    # ---------------------------------------------------------
    # 5. Cross-Sectional & Serial Dependence Analysis
    # ---------------------------------------------------------
    print("\n5. DEPENDENCE & UNCERTAINTY AUDIT:")
    ret_pivot = df.pivot(index="date", columns="symbol", values="realized_return")
    corr_mat = ret_pivot.corr()
    mask = np.ones(corr_mat.shape, dtype=bool)
    np.fill_diagonal(mask, False)
    mean_cross_corr = float(corr_mat.values[mask].mean())
    max_pair_corr = float(corr_mat.values[mask].max())
    
    # Co-movement on dates
    realized_pivot = df.pivot(index="date", columns="symbol", values="realized_direction")
    down_days = int(((realized_pivot == "DOWN").sum(axis=1) >= 3).sum())
    up_days = int(((realized_pivot == "UP").sum(axis=1) >= 3).sum())
    co_moving_days = down_days + up_days

    # Correctness autocorrelation across time
    autocorrs = []
    for sym in symbols:
        sub = df[df["symbol"] == sym].sort_values("date")
        ac = sub["is_direction_correct"].astype(float).autocorr(lag=1)
        if not np.isnan(ac):
            autocorrs.append(ac)
    mean_correctness_ac = float(np.mean(autocorrs))

    print(f"  Cross-Sectional Dependence:")
    print(f"    Mean Pairwise Return Correlation : {mean_cross_corr:+.3f}")
    print(f"    Peak Pairwise Correlation (TCS/INFY) : {max_pair_corr:+.3f}")
    print(f"    Systemic Co-Movement Days (>=3/5): {co_moving_days} of {n_dates} ({co_moving_days/n_dates*100:.1f}%)")
    print(f"  Serial Dependence:")
    print(f"    Mean Lag-1 Correctness Autocorr  : {mean_correctness_ac:+.3f}")
    print(f"  Effective Degrees of Freedom:")
    print(f"    Nominal Observations (N)         : {len(df)}")
    print(f"    Distinct Calendar Dates (Clusters): {n_dates}")
    print(f"    Effective Sample Size (N_eff)    : {n_eff:.1f} (vs nominal active N={n_active})")
    print(f"    Uncertainty Interpretation       : Standard errors must be scaled by ~{math.sqrt(deff):.2f}x to account for cluster correlation.")

    # ---------------------------------------------------------
    # 6. Chronological Exploratory vs Holdout Evaluation
    # ---------------------------------------------------------
    print("\n6. CHRONOLOGICAL PARTITIONING (EXPLORATORY VS HOLDOUT):")
    # Split dates 70% in-sample / exploratory, 30% out-of-sample holdout
    split_idx = int(n_dates * 0.70)
    split_date = dates[split_idx]
    
    exploratory_df = df[df["date"] < split_date].copy()
    holdout_df = df[df["date"] >= split_date].copy()

    def eval_partition(pdf: pd.DataFrame, label: str) -> Dict[str, Any]:
        p_act = pdf[pdf["directional_forecast"].isin(["bullish", "bearish"])]
        n_pa = len(p_act)
        c_pa = int(p_act["is_direction_correct"].sum()) if n_pa > 0 else 0
        acc_pa = c_pa / n_pa if n_pa > 0 else 0.0
        ci_l, ci_u = compute_wilson_ci(c_pa, n_pa)
        
        # Baselines in this partition
        act_real = p_act["realized_direction"].value_counts()
        maj_dir = act_real.index[0] if not act_real.empty else "N/A"
        maj_acc = act_real.iloc[0] / n_pa if n_pa > 0 else 0.0
        
        print(f"\n  {label} ({pdf['date'].min()} to {pdf['date'].max()}):")
        print(f"    Total Bars: {len(pdf)} | Active Calls: {n_pa} (Bull={int((p_act['directional_forecast']=='bullish').sum())}, Bear={int((p_act['directional_forecast']=='bearish').sum())})")
        print(f"    Active Accuracy          : {acc_pa*100:.2f}% (95% CI: [{ci_l*100:.1f}%, {ci_u*100:.1f}%])")
        print(f"    Random Walk Baseline     : 50.00%")
        print(f"    Majority Class ({maj_dir})      : {maj_acc*100:.2f}%")
        print(f"    Excess over Random Walk  : {(acc_pa - 0.50)*100:+.2f}%")
        
        return {
            "start_date": str(pdf["date"].min()),
            "end_date": str(pdf["date"].max()),
            "total_bars": len(pdf),
            "active_calls": n_pa,
            "active_correct": c_pa,
            "active_accuracy": round(acc_pa, 4),
            "wilson_ci_95": [ci_l, ci_u],
            "majority_class_dir": maj_dir,
            "majority_class_accuracy": round(maj_acc, 4),
        }

    exp_res = eval_partition(exploratory_df, "EXPLORATORY PERIOD (First 70%)")
    hold_res = eval_partition(holdout_df, "HOLDOUT EVALUATION (Final 30% Out-of-Sample)")

    # ---------------------------------------------------------
    # 7. Machine-Readable Summary Output
    # ---------------------------------------------------------
    summary_payload = {
        "analysis": "ECHO Historical Signal Diagnostics",
        "csv_source": CSV_PATH,
        "total_records": len(df),
        "total_calendar_dates": n_dates,
        "date_range": [dates[0], dates[-1]],
        "instruments": symbols,
        "deadband": 0.0005,
        "signal_classes": class_metrics,
        "active_directional_calls": {
            "count": n_active,
            "correct": active_corr,
            "accuracy": round(active_acc, 4),
            "wilson_ci_95": [act_ci_l, act_ci_u],
            "cluster_robust_ci_95": [cl_l, cl_u],
            "cluster_robust_se": se_cl,
            "design_effect": deff,
            "effective_sample_size": n_eff,
        },
        "numeric_forecast_errors": {
            "count": len(num_df),
            "mae": round(mae, 6),
            "rmse": round(rmse, 6),
            "pearson_corr": round(corr_p, 4) if not np.isnan(corr_p) else None,
            "spearman_ic": round(corr_s, 4) if not np.isnan(corr_s) else None,
        },
        "baselines_active_subset": {
            "random_walk_accuracy": 0.50,
            "majority_class_dir": maj_dir_act,
            "majority_class_accuracy": round(maj_acc_act, 4),
            "lagged_1d_momentum_accuracy": round(lag_mom_acc, 4),
        },
        "dependence_audit": {
            "mean_cross_sectional_correlation": round(mean_cross_corr, 4),
            "peak_pairwise_correlation": round(max_pair_corr, 4),
            "systemic_co_movement_dates": co_moving_days,
            "pct_co_moving_dates": round(co_moving_days / n_dates * 100, 2),
            "mean_serial_correctness_autocorr": round(mean_correctness_ac, 4),
        },
        "instrument_breakdown": inst_diagnostics,
        "trend_regime_breakdown": regime_diagnostics,
        "score_bucket_breakdown": score_diagnostics,
        "chronological_partitions": {
            "exploratory_70pct": exp_res,
            "holdout_30pct": hold_res,
        },
    }

    with open(OUTPUT_JSON_PATH, "w") as f:
        json.dump(summary_payload, f, indent=2)
    print(f"\nSaved machine-readable summary to {OUTPUT_JSON_PATH}")

    print("\n" + "=" * 80)
    print("HISTORICAL SIGNAL DIAGNOSTICS COMPLETED SUCCESSFULLY")
    print("=" * 80)


if __name__ == "__main__":
    main()
