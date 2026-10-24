"""Forward outcome computation and statistical distribution calculations."""

import logging
from typing import Dict, List, Optional, Tuple, Any
import numpy as np
import pandas as pd

from backend.app.analogue.schemas import HorizonStatistics

logger = logging.getLogger(__name__)


def compute_candidate_forward_outcomes(
    df: pd.DataFrame,
    candidate_bar_idx: int,
    horizons: Tuple[int, ...] = (1, 5, 10, 20),
) -> Tuple[Dict[str, Optional[float]], Dict[str, Optional[float]], Dict[str, Optional[float]]]:
    """Compute forward returns, MFE, and MAE for a candidate bar.
    
    Guarantees no future leakage: only candles strictly AFTER candidate_bar_idx
    are used for forward calculation.
    
    Returns:
        (forward_returns, mfe, mae)
    """
    total_bars = len(df)
    close_t = float(df["close"].iloc[candidate_bar_idx])

    forward_returns: Dict[str, Optional[float]] = {}
    mfe_dict: Dict[str, Optional[float]] = {}
    mae_dict: Dict[str, Optional[float]] = {}

    for h in horizons:
        target_idx = candidate_bar_idx + h
        if target_idx < total_bars:
            # 1. Forward return at bar t+h
            close_forward = float(df["close"].iloc[target_idx])
            ret = (close_forward - close_t) / close_t
            forward_returns[str(h)] = round(ret, 6)

            # 2. Slice from t+1 to t+h inclusive
            forward_slice = df.iloc[candidate_bar_idx + 1 : target_idx + 1]
            max_high = float(forward_slice["high"].max())
            min_low = float(forward_slice["low"].min())

            mfe = (max_high - close_t) / close_t
            mae = (min_low - close_t) / close_t

            mfe_dict[str(h)] = round(mfe, 6)
            mae_dict[str(h)] = round(mae, 6)
        else:
            # Incomplete forward window (insufficient subsequent history)
            forward_returns[str(h)] = None
            mfe_dict[str(h)] = None
            mae_dict[str(h)] = None

    return forward_returns, mfe_dict, mae_dict


def compute_wilson_confidence_interval(
    positive_count: int,
    total_count: int,
    confidence: float = 0.95,
) -> Tuple[float, float]:
    """Calculate Wilson score confidence interval for a binomial proportion.
    
    Accurate across small sample sizes without normal-approximation boundary distortion.
    """
    if total_count == 0:
        return (0.0, 0.0)

    # 95% two-tailed critical value
    z = 1.95996 if confidence == 0.95 else 1.64485
    n = float(total_count)
    p_hat = float(positive_count) / n

    denom = 1.0 + (z ** 2) / n
    center = (p_hat + (z ** 2) / (2.0 * n)) / denom
    margin = (z / denom) * np.sqrt((p_hat * (1.0 - p_hat) / n) + (z ** 2) / (4.0 * (n ** 2)))

    lower = max(0.0, center - margin)
    upper = min(1.0, center + margin)

    return (round(float(lower), 4), round(float(upper), 4))


def compute_horizon_statistics(
    matches: List[Dict[str, Any]],
    horizon: int,
    independent_only: bool = True,
) -> HorizonStatistics:
    """Aggregate statistical distribution across eligible historical analogue matches.
    
    By default, aggregates ONLY independent observations to prevent double-counting.
    """
    h_str = str(horizon)

    # Filter to independent matches with valid outcome at this horizon
    eligible_returns = []
    mfes = []
    maes = []

    for m in matches:
        if independent_only and not m.get("is_independent", True):
            continue

        ret = m.get("forward_returns", {}).get(h_str)
        if ret is not None and not np.isnan(ret):
            eligible_returns.append(ret)

        mfe = m.get("max_favourable_excursion", {}).get(h_str)
        if mfe is not None and not np.isnan(mfe):
            mfes.append(mfe)

        mae = m.get("max_adverse_excursion", {}).get(h_str)
        if mae is not None and not np.isnan(mae):
            maes.append(mae)

    n = len(eligible_returns)
    if n == 0:
        return HorizonStatistics(
            horizon_bars=horizon,
            sample_size=0,
            mean_return=None,
            median_return=None,
            std_return=None,
            iqr_return=None,
            quantiles={},
            positive_outcome_fraction=None,
            positive_outcome_ci_95=None,
            mean_return_ci_95=None,
            mean_mfe=None,
            mean_mae=None,
        )

    arr = np.array(eligible_returns, dtype=float)
    mean_val = float(np.mean(arr))
    median_val = float(np.median(arr))
    std_val = float(np.std(arr, ddof=1)) if n > 1 else 0.0

    # Quantiles
    p10 = float(np.percentile(arr, 10))
    p25 = float(np.percentile(arr, 25))
    p50 = float(np.percentile(arr, 50))
    p75 = float(np.percentile(arr, 75))
    p90 = float(np.percentile(arr, 90))
    iqr = p75 - p25

    # Positive outcome fraction & Wilson CI
    pos_count = int(np.sum(arr > 0))
    pos_frac = pos_count / n
    pos_ci = compute_wilson_confidence_interval(pos_count, n)

    # Mean return confidence interval (SE = std / sqrt(n))
    se = (std_val / np.sqrt(n)) if n > 1 else 0.0
    mean_ci = (round(mean_val - 1.96 * se, 6), round(mean_val + 1.96 * se, 6))

    mean_mfe = float(np.mean(mfes)) if mfes else None
    mean_mae = float(np.mean(maes)) if maes else None

    return HorizonStatistics(
        horizon_bars=horizon,
        sample_size=n,
        mean_return=round(mean_val, 6),
        median_return=round(median_val, 6),
        std_return=round(std_val, 6),
        iqr_return=round(iqr, 6),
        quantiles={
            "p10": round(p10, 6),
            "p25": round(p25, 6),
            "p50": round(p50, 6),
            "p75": round(p75, 6),
            "p90": round(p90, 6),
        },
        positive_outcome_fraction=round(pos_frac, 4),
        positive_outcome_ci_95=pos_ci,
        mean_return_ci_95=mean_ci,
        mean_mfe=round(mean_mfe, 6) if mean_mfe is not None else None,
        mean_mae=round(mean_mae, 6) if mean_mae is not None else None,
    )
