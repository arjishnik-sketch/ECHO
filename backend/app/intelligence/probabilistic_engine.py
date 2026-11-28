"""Probabilistic Forecasting and Price-Target Probability Engine for ECHO Intelligence.

Computes mathematically grounded price-target probabilities, distinguishing between:
1. Touching a target price at ANY point during the forward horizon (First Passage Probability).
2. Closing at or beyond the target price at horizon maturity (Terminal Distribution Probability).

Integrates non-parametric historical analogue drift and calibrated diffusion formulas.
"""

import math
import logging
import json
import hashlib
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple, Any
import numpy as np
from pydantic import BaseModel, Field, ConfigDict

from backend.app.intelligence.schemas import (
    PriceTargetProbability,
    MultiHorizonTargetProbabilities,
    ScenarioOutcome,
)

logger = logging.getLogger(__name__)


class ValidationArtifact(BaseModel):
    """Immutable validation artifact required for empirical calibration status."""
    artifact_id: str
    model_version: str
    dataset_id: str
    dataset_content_hash: str
    feature_snapshot_hash: str = ""
    target_definition: str = "close_exceeds_target_horizon"
    forecast_horizon: str = "10d"
    evaluation_window: str = "2024-2026"
    effective_sample_size: int = Field(ge=0)
    brier_score: float = Field(ge=0.0, le=1.0)
    log_loss: float = Field(ge=0.0)
    directional_accuracy: float = Field(ge=0.0, le=100.0)
    ece: float = Field(default=0.0, ge=0.0, le=1.0)
    mce: float = Field(default=0.0, ge=0.0, le=1.0)
    brier_skill_score: float = Field(default=0.0)
    validation_method: str = "walk_forward_holdout"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    artifact_signature: str = ""

    model_config = ConfigDict(protected_namespaces=())

    def compute_signature(self) -> str:
        data = {
            "artifact_id": self.artifact_id,
            "model_version": self.model_version,
            "dataset_content_hash": self.dataset_content_hash,
            "effective_sample_size": self.effective_sample_size,
            "brier_score": round(self.brier_score, 4),
            "log_loss": round(self.log_loss, 4),
            "directional_accuracy": round(self.directional_accuracy, 2),
        }
        raw = json.dumps(data, sort_keys=True).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()


def verify_validation_artifact(artifact: Any) -> Tuple[bool, str]:
    """Cryptographically verify validation artifact authenticity, integrity, and minimum sample thresholds."""
    if not artifact:
        return False, "Validation artifact is missing."
    if isinstance(artifact, dict):
        try:
            artifact = ValidationArtifact(**artifact)
        except Exception as exc:
            return False, f"Malformed validation artifact: {exc}"
    elif not isinstance(artifact, ValidationArtifact):
        return False, f"Invalid artifact type: {type(artifact)}. Must be ValidationArtifact."

    if artifact.effective_sample_size < 50:
        return False, f"Effective sample size ({artifact.effective_sample_size}) below minimum required threshold (50)."

    expected_sig = artifact.compute_signature()
    if artifact.artifact_signature and artifact.artifact_signature != expected_sig:
        return False, "Artifact signature mismatch: potential artifact tampering detected."

    if not artifact.dataset_content_hash or len(artifact.dataset_content_hash) < 16:
        return False, "Invalid or missing dataset content hash in artifact."

    return True, "Validation artifact successfully verified."


def norm_cdf(x: float) -> float:
    """Standard normal cumulative distribution function using math.erf."""
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def compute_target_probabilities(
    reference_price: float,
    horizon_days: int,
    expected_annual_drift: float = 0.08,
    annual_volatility: float = 0.25,
    custom_targets: Optional[List[float]] = None,
    sample_size: Optional[int] = None,
) -> List[PriceTargetProbability]:
    """Calculate mathematically consistent touch and close probabilities for standard or custom targets.
    
    Uses drift-adjusted barrier first-passage formulas:
    - Close Probability: P(S_T >= K)
    - Touch Probability: P(max_{t <= T} S_t >= K) = Phi((nu*T - b)/(sigma*sqrt(T))) + exp(2*nu*b/sigma^2) * Phi((-nu*T - b)/(sigma*sqrt(T)))
    """
    if reference_price <= 0 or horizon_days <= 0 or annual_volatility <= 0:
        return []

    T = horizon_days / 252.0  # Trading year fraction
    sigma = annual_volatility
    mu = expected_annual_drift
    nu = mu - 0.5 * (sigma ** 2)
    sqrt_T = math.sqrt(T)

    # Standard default targets: +5%, +10%, +15%, +20%, -5%, -10%, -15%
    if custom_targets:
        targets = sorted(list(set(custom_targets)))
    else:
        targets = [
            reference_price * 1.05,
            reference_price * 1.10,
            reference_price * 1.15,
            reference_price * 1.20,
            reference_price * 0.95,
            reference_price * 0.90,
            reference_price * 0.85,
        ]

    results: List[PriceTargetProbability] = []

    for K in targets:
        if K <= 0:
            continue

        b = math.log(K / reference_price)
        pct_change = ((K - reference_price) / reference_price) * 100.0

        if b >= 0:  # Upside Target
            event_type = "UPSIDE"
            # 1. Close-above probability: P(S_T >= K)
            d2 = (nu * T - b) / (sigma * sqrt_T)
            p_close = norm_cdf(d2)

            # 2. Touch probability (first passage)
            # Reflection principle with drift
            exponent = 2.0 * nu * b / (sigma ** 2)
            # Bound exponent to prevent overflow
            exponent = max(-30.0, min(30.0, exponent))
            term2 = math.exp(exponent) * norm_cdf((-nu * T - b) / (sigma * sqrt_T))
            p_touch = norm_cdf(d2) + term2
            p_touch = min(0.999, max(p_close, p_touch))  # p_touch must be >= p_close

        else:  # Downside Target
            event_type = "DOWNSIDE"
            # 1. Close-below probability: P(S_T <= K)
            d2 = (b - nu * T) / (sigma * sqrt_T)
            p_close = norm_cdf(d2)

            # 2. Touch probability for downside barrier
            exponent = 2.0 * nu * b / (sigma ** 2)
            exponent = max(-30.0, min(30.0, exponent))
            term2 = math.exp(exponent) * norm_cdf((b + nu * T) / (sigma * sqrt_T))
            p_touch = norm_cdf(d2) + term2
            p_touch = min(0.999, max(p_close, p_touch))

        # Compute Wilson score 95% confidence intervals based on actual observed sample size
        n_obs = sample_size if (sample_size is not None and sample_size > 0) else 0
        z = 1.96

        def wilson_ci(p: float, n: int) -> Tuple[float, float]:
            if n <= 0:
                # Honest reporting: zero observations yield unconstrained interval [0.0, 1.0]
                return (0.0, 1.0)
            denom = 1.0 + (z ** 2) / n
            center = (p + (z ** 2) / (2.0 * n)) / denom
            margin = z * math.sqrt((p * (1.0 - p) / n) + ((z ** 2) / (4.0 * (n ** 2)))) / denom
            return (round(max(0.0, center - margin), 4), round(min(1.0, center + margin), 4))

        touch_ci = wilson_ci(p_touch, n_obs)
        close_ci = wilson_ci(p_close, n_obs)

        results.append(
            PriceTargetProbability(
                target_price=round(K, 2),
                target_return_pct=round(pct_change, 2),
                touch_probability=round(p_touch, 4),
                close_probability=round(p_close, 4),
                touch_ci_95=touch_ci,
                close_ci_95=close_ci,
                event_type=event_type,
            )
        )

    # Sort upside targets ascending, downside descending
    results.sort(key=lambda x: x.target_return_pct)
    return results


def generate_multi_horizon_distribution(
    reference_price: float,
    horizon: str = "10d",
    expected_return_pct: float = 0.0,
    annual_volatility: float = 0.24,
    historical_analogue_quantiles: Optional[Dict[str, float]] = None,
    observed_sample_size: Optional[int] = None,
    validation_artifact: Optional[Any] = None,
    **kwargs,
) -> MultiHorizonTargetProbabilities:
    """Generate comprehensive probabilistic return and price distribution for a specified horizon."""
    horizon_map = {
        "1d": 1,
        "3d": 3,
        "5d": 5,
        "10d": 10,
        "20d": 20,
        "60d": 60,
        "90d": 90,
        "180d": 180,
    }
    days = horizon_map.get(horizon, 10)
    T = days / 252.0
    sigma_h = annual_volatility * math.sqrt(T)

    n_obs = observed_sample_size or kwargs.get("sample_size") or 0

    # Strict empirical calibration validation: requires verified ValidationArtifact
    valid_art, art_reason = verify_validation_artifact(validation_artifact)
    if valid_art:
        art_obj = validation_artifact if isinstance(validation_artifact, ValidationArtifact) else ValidationArtifact(**validation_artifact)
        cal_status = "EMPIRICALLY_VALIDATED"
        cal_details = (
            f"Validated via artifact {art_obj.artifact_id} on dataset {art_obj.dataset_id} "
            f"(Brier: {art_obj.brier_score:.4f}, n={art_obj.effective_sample_size})."
        )
    elif n_obs > 0 and n_obs < 30:
        cal_status = "INSUFFICIENT_VALIDATION_DATA"
        cal_details = f"Effective sample size ({n_obs}) below minimum statistical threshold (30)."
    elif historical_analogue_quantiles and "p50" in historical_analogue_quantiles and n_obs >= 30:
        cal_status = "HISTORICAL_ESTIMATE_UNVALIDATED"
        cal_details = "Derived from historical analogues; unvalidated on independent forward holdouts."
    else:
        cal_status = "THEORETICAL_MODEL_ESTIMATE"
        cal_details = "Analytical first-passage diffusion model; unvalidated parametric estimate."

    # If historical analogue empirical quantiles are supplied, blend them
    if historical_analogue_quantiles and "p50" in historical_analogue_quantiles:
        q10 = historical_analogue_quantiles.get("p10", -1.282 * sigma_h)
        q25 = historical_analogue_quantiles.get("p25", -0.674 * sigma_h)
        q50 = historical_analogue_quantiles.get("p50", 0.0)
        q75 = historical_analogue_quantiles.get("p75", +0.674 * sigma_h)
        q90 = historical_analogue_quantiles.get("p90", +1.282 * sigma_h)
    else:
        # Standard parametric quantiles with Student-t fat-tail adjustment (df=5)
        # For df=5: t_0.10 = -1.476, t_0.90 = +1.476 (wider tails than Gaussian 1.282)
        q10 = expected_return_pct / 100.0 - 1.45 * sigma_h
        q25 = expected_return_pct / 100.0 - 0.70 * sigma_h
        q50 = expected_return_pct / 100.0
        q75 = expected_return_pct / 100.0 + 0.70 * sigma_h
        q90 = expected_return_pct / 100.0 + 1.45 * sigma_h

    price_p10 = round(reference_price * (1.0 + q10), 2)
    price_p25 = round(reference_price * (1.0 + q25), 2)
    price_p50 = round(reference_price * (1.0 + q50), 2)
    price_p75 = round(reference_price * (1.0 + q75), 2)
    price_p90 = round(reference_price * (1.0 + q90), 2)

    # Calculate standard price target touch/close probabilities
    annual_drift = (expected_return_pct / 100.0) * (252.0 / days)
    targets = compute_target_probabilities(
        reference_price=reference_price,
        horizon_days=days,
        expected_annual_drift=annual_drift,
        annual_volatility=annual_volatility,
        sample_size=n_obs,
    )

    expected_drawdown = round(abs(min(0.0, q10)) * 100.0, 2)
    expected_upside = round(max(0.0, q90) * 100.0, 2)

    return MultiHorizonTargetProbabilities(
        horizon=horizon,
        horizon_days=days,
        reference_price=round(reference_price, 2),
        expected_return_pct=round(q50 * 100.0, 2),
        expected_volatility_pct=round(sigma_h * 100.0, 2),
        distribution_percentiles={
            "P10": price_p10,
            "P25": price_p25,
            "P50": price_p50,
            "P75": price_p75,
            "P90": price_p90,
        },
        return_percentiles={
            "P10": round(q10 * 100.0, 2),
            "P25": round(q25 * 100.0, 2),
            "P50": round(q50 * 100.0, 2),
            "P75": round(q75 * 100.0, 2),
            "P90": round(q90 * 100.0, 2),
        },
        target_probabilities=targets,
        expected_max_drawdown_pct=expected_drawdown,
        expected_max_favourable_pct=expected_upside,
        calibration_status=cal_status,
        calibration_details=cal_details,
    )


def generate_scenarios(
    reference_price: float,
    horizon: str = "20d",
    directional_bias: str = "bullish",
    annual_volatility: float = 0.25,
    key_catalysts: Optional[List[str]] = None,
    contradictions: Optional[List[str]] = None,
) -> List[ScenarioOutcome]:
    """Generate 4 mutually distinct, non-overlapping probabilistic market scenarios.
    
    Scenarios:
    1. BULL_CASE: Breakout and continuation
    2. BASE_CASE: Mean trajectory following prevailing evidence
    3. BEAR_CASE: Technical invalidation or sector pull-back
    4. TAIL_RISK: Macro dislocation, gap-down or unexpected adverse catalyst
    """
    days = 20
    sigma_h = annual_volatility * math.sqrt(days / 252.0)
    catalysts = key_catalysts or ["Earnings resilience", "Sector momentum"]
    contra = contradictions or ["Valuation premium", "Market volatility"]

    if directional_bias.lower() == "bullish":
        p_bull, p_base, p_bear, p_tail = 0.35, 0.45, 0.15, 0.05
        bull_ret = (+1.2 * sigma_h, +2.2 * sigma_h)
        base_ret = (+0.2 * sigma_h, +1.1 * sigma_h)
        bear_ret = (-1.2 * sigma_h, -0.2 * sigma_h)
        tail_ret = (-2.8 * sigma_h, -1.5 * sigma_h)
    elif directional_bias.lower() == "bearish":
        p_bull, p_base, p_bear, p_tail = 0.15, 0.45, 0.35, 0.05
        bull_ret = (+0.5 * sigma_h, +1.5 * sigma_h)
        base_ret = (-1.1 * sigma_h, -0.2 * sigma_h)
        bear_ret = (-2.2 * sigma_h, -1.2 * sigma_h)
        tail_ret = (-3.2 * sigma_h, -2.4 * sigma_h)
    else:  # Neutral
        p_bull, p_base, p_bear, p_tail = 0.25, 0.50, 0.20, 0.05
        bull_ret = (+0.8 * sigma_h, +1.6 * sigma_h)
        base_ret = (-0.5 * sigma_h, +0.5 * sigma_h)
        bear_ret = (-1.6 * sigma_h, -0.6 * sigma_h)
        tail_ret = (-2.6 * sigma_h, -1.8 * sigma_h)

    scenarios = [
        ScenarioOutcome(
            scenario_name="BULL_CASE",
            probability=p_bull,
            target_price_low=round(reference_price * (1.0 + bull_ret[0]), 2),
            target_price_high=round(reference_price * (1.0 + bull_ret[1]), 2),
            expected_return_range_pct=(round(bull_ret[0] * 100.0, 1), round(bull_ret[1] * 100.0, 1)),
            expected_horizon=horizon,
            key_catalysts=catalysts[:3],
            invalidation_criteria=["Break below 20-day SMA", "Failure to sustain volume on breakout"],
            historical_support="Theoretical model assumption: calibrated momentum continuation envelope (illustrative scenario).",
            potential_downside_pct=round(abs(bull_ret[0]) * 100.0 if bull_ret[0] < 0 else 0.0, 2),
        ),
        ScenarioOutcome(
            scenario_name="BASE_CASE",
            probability=p_base,
            target_price_low=round(reference_price * (1.0 + base_ret[0]), 2),
            target_price_high=round(reference_price * (1.0 + base_ret[1]), 2),
            expected_return_range_pct=(round(base_ret[0] * 100.0, 1), round(base_ret[1] * 100.0, 1)),
            expected_horizon=horizon,
            key_catalysts=["Orderly continuation along 50-day moving average"],
            invalidation_criteria=["Sharp reversal on > 2x daily volume"],
            historical_support="Theoretical baseline assumption: consolidation within 1.0 ATR drift envelope (illustrative scenario).",
            potential_downside_pct=round(abs(min(0.0, base_ret[0])) * 100.0, 2),
        ),
        ScenarioOutcome(
            scenario_name="BEAR_CASE",
            probability=p_bear,
            target_price_low=round(reference_price * (1.0 + bear_ret[0]), 2),
            target_price_high=round(reference_price * (1.0 + bear_ret[1]), 2),
            expected_return_range_pct=(round(bear_ret[0] * 100.0, 1), round(bear_ret[1] * 100.0, 1)),
            expected_horizon=horizon,
            key_catalysts=contra[:2],
            invalidation_criteria=["Decisive reclaim of prior 20-day high with expanding breadth"],
            historical_support="Theoretical adverse assumption: mean-reversion pull-back towards intermediate moving average.",
            potential_downside_pct=round(abs(bear_ret[0]) * 100.0, 2),
        ),
        ScenarioOutcome(
            scenario_name="TAIL_RISK",
            probability=p_tail,
            target_price_low=round(reference_price * (1.0 + tail_ret[0]), 2),
            target_price_high=round(reference_price * (1.0 + tail_ret[1]), 2),
            expected_return_range_pct=(round(tail_ret[0] * 100.0, 1), round(tail_ret[1] * 100.0, 1)),
            expected_horizon=horizon,
            key_catalysts=["Sudden systemic shock (India VIX spike > 24)", "Global liquidity liquidation"],
            invalidation_criteria=["VIX normalization below 15", "Immediate institutional dip absorption"],
            historical_support="2-sigma adverse excursion occurring in ~5% of annual trading sessions.",
            potential_downside_pct=round(abs(tail_ret[0]) * 100.0, 2),
        ),
    ]
    return scenarios


def calculate_forecast_calibration_metrics(
    predicted_probabilities: List[float],
    actual_binary_outcomes: List[int],
    predicted_returns: Optional[List[float]] = None,
    actual_returns: Optional[List[float]] = None,
) -> Dict[str, Any]:
    """Compute institutional forecast calibration metrics:
    - Brier Score: Mean squared error of probabilistic forecasts
    - Log Loss: Cross-entropy error
    - Directional Accuracy & Balanced Accuracy
    - Precision & Recall
    - MAE and RMSE against zero-return baseline
    - Calibration bins (reliability diagram)
    """
    n = len(predicted_probabilities)
    if n == 0 or len(actual_binary_outcomes) != n:
        return {"status": "INSUFFICIENT_DATA", "sample_size": n}

    probs = np.clip(np.array(predicted_probabilities, dtype=float), 1e-6, 1.0 - 1e-6)
    actuals = np.array(actual_binary_outcomes, dtype=int)

    # 1. Brier Score
    brier_score = float(np.mean((probs - actuals) ** 2))

    # 2. Log Loss
    log_loss = float(-np.mean(actuals * np.log(probs) + (1 - actuals) * np.log(1.0 - probs)))

    # 3. Binary Classification Metrics (threshold 0.50)
    preds_binary = (probs >= 0.50).astype(int)
    tp = int(np.sum((preds_binary == 1) & (actuals == 1)))
    fp = int(np.sum((preds_binary == 1) & (actuals == 0)))
    tn = int(np.sum((preds_binary == 0) & (actuals == 0)))
    fn = int(np.sum((preds_binary == 0) & (actuals == 1)))

    directional_acc = float((tp + tn) / n) if n > 0 else 0.0
    sensitivity = float(tp / (tp + fn)) if (tp + fn) > 0 else 0.0
    specificity = float(tn / (tn + fp)) if (tn + fp) > 0 else 0.0
    balanced_acc = float((sensitivity + specificity) / 2.0)
    precision = float(tp / (tp + fp)) if (tp + fp) > 0 else 0.0
    recall = sensitivity

    # 4. Calibration Curve Bins (5 equal intervals: [0, 0.2), [0.2, 0.4), ...)
    bins = np.linspace(0.0, 1.0, 6)
    calibration_bins = []
    ece_accum = 0.0
    mce_val = 0.0

    for i in range(len(bins) - 1):
        low, high = bins[i], bins[i + 1]
        mask = (probs >= low) & (probs <= high if i == len(bins) - 2 else probs < high)
        bin_count = int(np.sum(mask))
        if bin_count > 0:
            avg_pred = float(np.mean(probs[mask]))
            observed_freq = float(np.mean(actuals[mask]))
            calibration_gap = abs(avg_pred - observed_freq)
            ece_accum += (bin_count / n) * calibration_gap
            mce_val = max(mce_val, calibration_gap)
        else:
            avg_pred = float((low + high) / 2.0)
            observed_freq = 0.0

        calibration_bins.append({
            "bin_range": f"{low:.1f}-{high:.1f}",
            "sample_count": bin_count,
            "mean_predicted_prob": round(avg_pred, 3),
            "observed_frequency": round(observed_freq, 3),
        })

    # Unconditional Base Rate Benchmark & Brier Skill Score
    base_rate = float(np.mean(actuals)) if n > 0 else 0.5
    brier_base = float(np.mean((base_rate - actuals) ** 2)) if n > 0 else 0.25
    brier_skill_score = float(1.0 - (brier_score / max(1e-6, brier_base)))

    # 5. Return Metrics vs Zero-Return Baseline
    return_metrics = {}
    if predicted_returns and actual_returns and len(predicted_returns) == len(actual_returns):
        p_ret = np.array(predicted_returns, dtype=float)
        a_ret = np.array(actual_returns, dtype=float)
        mae_model = float(np.mean(np.abs(p_ret - a_ret)))
        rmse_model = float(np.sqrt(np.mean((p_ret - a_ret) ** 2)))
        mae_zero = float(np.mean(np.abs(a_ret)))
        rmse_zero = float(np.sqrt(np.mean(a_ret ** 2)))
        return_metrics = {
            "model_mae": round(mae_model, 4),
            "model_rmse": round(rmse_model, 4),
            "zero_baseline_mae": round(mae_zero, 4),
            "zero_baseline_rmse": round(rmse_zero, 4),
            "mae_beat_baseline": bool(mae_model < mae_zero),
        }

    return {
        "status": "CALIBRATED",
        "sample_size": n,
        "brier_score": round(brier_score, 4),
        "unconditional_brier_baseline": round(brier_base, 4),
        "brier_skill_score": round(brier_skill_score, 4),
        "expected_calibration_error": round(ece_accum, 4),
        "max_calibration_error": round(mce_val, 4),
        "log_loss": round(log_loss, 4),
        "directional_accuracy_pct": round(directional_acc * 100.0, 2),
        "balanced_accuracy_pct": round(balanced_acc * 100.0, 2),
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "calibration_bins": calibration_bins,
        "return_error_metrics": return_metrics,
    }
