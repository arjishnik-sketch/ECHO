"""Unit tests for Walk-Forward Holdout Evaluation, Brier Improvement Gating & Statistical Calibration (Mission 12.1)."""

import pytest
import numpy as np
import tempfile
from pathlib import Path

from backend.app.intelligence.experiment_ledger import ExperimentLedger
from backend.app.intelligence.probabilistic_engine import (
    calculate_forecast_calibration_metrics,
    compute_target_probabilities,
    generate_multi_horizon_distribution,
)


def test_experiment_ledger_relative_brier_improvement_rule():
    """Verify promotion strictly requires at least 1.5% relative Brier improvement."""
    with tempfile.TemporaryDirectory() as tmpdir:
        ledger = ExperimentLedger(ledger_file=Path(tmpdir) / "ledger.json")

        # Case 1: Only 0.5% relative Brier improvement (below 1.5% threshold) -> Must REJECT
        rec_marginal = ledger.evaluate_and_register_candidate(
            candidate_version="echo-marginal-v1",
            baseline_version="echo-baseline-v0",
            dataset_hash="hash_01",
            evaluation_window="2026-06-01 to 2026-11-20",
            sample_size=100,
            candidate_brier=0.199,  # baseline 0.200 -> (0.200 - 0.199)/0.200 = 0.5%
            baseline_brier=0.200,
            candidate_acc=60.0,
            baseline_acc=60.0,
            candidate_log_loss=0.55,
            baseline_log_loss=0.55,
        )
        assert rec_marginal.is_promoted is False
        assert "REJECTED" in rec_marginal.promotion_verdict
        assert "Insufficient Brier improvement" in rec_marginal.promotion_verdict

        # Case 2: 5.0% relative Brier improvement (>= 1.5%) -> Must PROMOTE
        rec_pass = ledger.evaluate_and_register_candidate(
            candidate_version="echo-superior-v2",
            baseline_version="echo-baseline-v0",
            dataset_hash="hash_01",
            evaluation_window="2026-06-01 to 2026-11-20",
            sample_size=100,
            candidate_brier=0.190,  # (0.200 - 0.190)/0.200 = 5.0% >= 1.5%
            baseline_brier=0.200,
            candidate_acc=61.0,
            baseline_acc=60.0,
            candidate_log_loss=0.53,
            baseline_log_loss=0.55,
        )
        assert rec_pass.is_promoted is True
        assert "PROMOTED" in rec_pass.promotion_verdict


def test_evaluate_from_holdout_dataset_arrays():
    """Verify ExperimentLedger evaluates metrics directly from prediction arrays."""
    with tempfile.TemporaryDirectory() as tmpdir:
        ledger = ExperimentLedger(ledger_file=Path(tmpdir) / "ledger.json")

        np.random.seed(42)
        n = 80
        actuals = list(np.random.binomial(1, 0.55, n))
        # Candidate has slightly better calibration towards actuals
        cand_preds = [0.8 if y == 1 else 0.2 for y in actuals]
        base_preds = [0.55] * n

        rec = ledger.evaluate_from_holdout_dataset(
            candidate_predictions=cand_preds,
            baseline_predictions=base_preds,
            holdout_actuals=actuals,
            dataset_hash="sha256_holdout_data",
            evaluation_window="2026-01-01 to 2026-11-01",
            candidate_version="cand-v1",
            baseline_version="base-v0",
        )
        assert rec.sample_size == 80
        assert rec.candidate_brier_score < rec.baseline_brier_score
        assert rec.is_promoted is True


def test_forecast_calibration_metrics_ece_and_brier_skill_score():
    """Verify Expected Calibration Error (ECE) and Brier Skill Score calculation."""
    preds = [0.9, 0.8, 0.7, 0.6, 0.2, 0.1, 0.3, 0.85]
    actuals = [1, 1, 1, 0, 0, 0, 0, 1]

    metrics = calculate_forecast_calibration_metrics(preds, actuals)
    assert metrics["status"] == "CALIBRATED"
    assert "expected_calibration_error" in metrics
    assert "max_calibration_error" in metrics
    assert "brier_skill_score" in metrics
    assert metrics["sample_size"] == 8
    assert 0.0 <= metrics["expected_calibration_error"] <= 1.0


def test_honest_calibration_status_on_distributions():
    """Verify distributions report THEORETICAL_MODEL_ESTIMATE or INSUFFICIENT_VALIDATION_DATA rather than false empirical claims."""
    # 1. Unvalidated parametric distribution
    dist = generate_multi_horizon_distribution(
        reference_price=1000.0,
        horizon="10d",
        sample_size=150,
        is_empirically_validated=False,
    )
    assert dist.calibration_status == "THEORETICAL_MODEL_ESTIMATE"
    assert "unvalidated" in dist.calibration_details.lower()

    # 2. Insufficient sample size
    dist_small = generate_multi_horizon_distribution(
        reference_price=1000.0,
        horizon="10d",
        sample_size=15,
        is_empirically_validated=False,
    )
    assert dist_small.calibration_status == "INSUFFICIENT_VALIDATION_DATA"

    # 3. Explicitly validated holdout
    dist_val = generate_multi_horizon_distribution(
        reference_price=1000.0,
        horizon="10d",
        sample_size=150,
        is_empirically_validated=True,
    )
    assert dist_val.calibration_status == "EMPIRICALLY_VALIDATED"
