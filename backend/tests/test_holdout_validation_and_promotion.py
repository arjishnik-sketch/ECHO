"""Unit tests for Walk-Forward Holdout Evaluation, Brier Improvement Gating & Statistical Calibration (Mission 12.1)."""

import uuid
import pytest
import numpy as np
import tempfile
from pathlib import Path

from backend.app.intelligence.experiment_ledger import (
    ExperimentLedger,
    HoldoutDatasetRegistry,
    SecurityError,
)
from backend.app.intelligence.model_evaluation_service import (
    ModelEvaluationService,
    ControlledModelRegistry,
    SimpleCallableModel,
)
from backend.app.intelligence.probabilistic_engine import (
    ValidationArtifact,
    calculate_forecast_calibration_metrics,
    compute_target_probabilities,
    generate_multi_horizon_distribution,
    sign_test_artifact,
)


def test_experiment_ledger_relative_brier_improvement_rule():
    """Verify promotion strictly requires verified artifacts, at least 1.5% relative Brier improvement, and non-inferior accuracy."""
    with tempfile.TemporaryDirectory() as tmpdir:
        ledger = ExperimentLedger(ledger_file=Path(tmpdir) / "ledger.json")

        HoldoutDatasetRegistry.clear()
        ControlledModelRegistry.clear()

        ControlledModelRegistry.register_model(
            "echo-baseline-v0", "echo-baseline-v0", SimpleCallableModel(lambda f: 0.5), artifact_hash="hash_artifact_v1", registered_by="model_engineer"
        )
        ControlledModelRegistry.approve_model("echo-baseline-v0", "echo-baseline-v0", approved_by="risk_officer")

        ControlledModelRegistry.register_model(
            "echo-marginal-v1", "echo-marginal-v1", SimpleCallableModel(lambda f: 0.51), artifact_hash="hash_artifact_v1", registered_by="model_engineer"
        )
        ControlledModelRegistry.approve_model("echo-marginal-v1", "echo-marginal-v1", approved_by="risk_officer")

        ControlledModelRegistry.register_model(
            "echo-superior-v2", "echo-superior-v2", SimpleCallableModel(lambda f: 0.65), artifact_hash="hash_artifact_v1", registered_by="model_engineer"
        )
        ControlledModelRegistry.approve_model("echo-superior-v2", "echo-superior-v2", approved_by="risk_officer")

        mock_records = [
            {"timestamp": f"2026-01-{i+1:04d}", "features": {"f": i}, "actual_outcome": i % 2}
            for i in range(100)
        ]
        frozen_ds = HoldoutDatasetRegistry.register_dataset(
            dataset_id="holdout_hash01",
            records=mock_records,
            instrument_universe=["NIFTY50"],
            forecast_horizon="10d",
        )

        base_art = ValidationArtifact(
            artifact_id=f"art_base_0_{uuid.uuid4().hex[:8]}",
            model_id="echo-baseline-v0",
            model_version="echo-baseline-v0",
            dataset_id="holdout_hash01",
            dataset_content_hash=frozen_ds.dataset_content_hash,
            effective_sample_size=100,
            brier_score=0.200,
            directional_accuracy=60.0,
            log_loss=0.55,
            evaluation_window="2026-06-01 to 2026-11-20",
        )
        sign_test_artifact(base_art)

        # Case 1: Direct metric injection without artifact -> Must REJECT with SecurityError
        with pytest.raises(SecurityError, match="Caller-controlled evaluation and metric injection is strictly prohibited"):
            ledger.evaluate_and_register_candidate(
                candidate_version="echo-injected-v1",
                baseline_version="echo-baseline-v0",
                dataset_hash=frozen_ds.dataset_content_hash,
                evaluation_window="2026-06-01 to 2026-11-20",
                sample_size=100,
                candidate_brier=0.180,
                baseline_brier=0.200,
                candidate_acc=65.0,
                baseline_acc=60.0,
                candidate_log_loss=0.50,
                baseline_log_loss=0.55,
            )

        # Case 2: Only 0.5% relative Brier improvement (below 1.5% threshold) -> Must REJECT
        marginal_art = ValidationArtifact(
            artifact_id=f"art_cand_marginal_{uuid.uuid4().hex[:8]}",
            model_id="echo-marginal-v1",
            model_version="echo-marginal-v1",
            dataset_id="holdout_hash01",
            dataset_content_hash=frozen_ds.dataset_content_hash,
            effective_sample_size=100,
            brier_score=0.199,  # 0.5% improvement
            directional_accuracy=60.0,
            log_loss=0.55,
            evaluation_window="2026-06-01 to 2026-11-20",
        )
        sign_test_artifact(marginal_art)

        rec_marginal = ledger.promote_from_evaluation_artifacts(marginal_art, base_art)
        assert rec_marginal.is_promoted is False
        assert "REJECTED" in rec_marginal.promotion_verdict
        assert "Insufficient Brier improvement" in rec_marginal.promotion_verdict

        # Case 3: 5.0% relative Brier improvement (>= 1.5%) with fresh valid artifact -> Must PROMOTE
        superior_art = ValidationArtifact(
            artifact_id=f"art_cand_superior_{uuid.uuid4().hex[:8]}",
            model_id="echo-superior-v2",
            model_version="echo-superior-v2",
            dataset_id="holdout_hash01",
            dataset_content_hash=frozen_ds.dataset_content_hash,
            effective_sample_size=100,
            brier_score=0.190,  # 5.0% improvement
            directional_accuracy=61.0,  # non-inferior
            log_loss=0.53,
            evaluation_window="2026-06-01 to 2026-11-20",
        )
        sign_test_artifact(superior_art)

        base_art_2 = ValidationArtifact(
            artifact_id=f"art_base_2_{uuid.uuid4().hex[:8]}",
            model_id="echo-baseline-v0",
            model_version="echo-baseline-v0",
            dataset_id="holdout_hash01",
            dataset_content_hash=frozen_ds.dataset_content_hash,
            effective_sample_size=100,
            brier_score=0.200,
            directional_accuracy=60.0,
            log_loss=0.55,
            evaluation_window="2026-06-01 to 2026-11-20",
        )
        sign_test_artifact(base_art_2)

        rec_pass = ledger.promote_from_evaluation_artifacts(superior_art, base_art_2)
        assert rec_pass.is_promoted is True
        assert "PROMOTED" in rec_pass.promotion_verdict


def test_evaluate_from_holdout_dataset_arrays():
    """Verify ExperimentLedger rejects caller-controlled prediction arrays and requires ModelEvaluationService."""
    with tempfile.TemporaryDirectory() as tmpdir:
        ledger = ExperimentLedger(ledger_file=Path(tmpdir) / "ledger.json")

        np.random.seed(42)
        n = 80
        actuals = list(np.random.binomial(1, 0.55, n))
        cand_preds = [0.8 if y == 1 else 0.2 for y in actuals]
        base_preds = [0.55] * n

        # Unsafe array injection MUST be rejected with SecurityError
        with pytest.raises(SecurityError) as exc_info:
            ledger.evaluate_from_holdout_dataset(
                candidate_predictions=cand_preds,
                baseline_predictions=base_preds,
                holdout_actuals=actuals,
                dataset_hash="sha256_holdout_data_abcdef123456",
                evaluation_window="2026-01-01 to 2026-11-01",
                candidate_version="cand-v1",
                baseline_version="base-v0",
            )
        assert "Caller-controlled prediction array injection is strictly prohibited" in str(exc_info.value)

        # Controlled evaluation service pipeline executes properly
        HoldoutDatasetRegistry.clear()
        ControlledModelRegistry.clear()

        records = [
            {"timestamp": f"2026-01-{i+1:04d}", "features": {"signal": 0.8 if y == 1 else 0.2}, "actual_outcome": int(y)}
            for i, y in enumerate(actuals)
        ]
        HoldoutDatasetRegistry.register_dataset(
            dataset_id="holdout_controlled_01",
            records=records,
            instrument_universe=["NIFTY50"],
            forecast_horizon="10d",
        )

        ControlledModelRegistry.register_model(
            "echo_cand", "v2", SimpleCallableModel(lambda feats: feats.get("signal", 0.5)), registered_by="model_engineer"
        )
        ControlledModelRegistry.approve_model("echo_cand", "v2", approved_by="risk_officer")
        ControlledModelRegistry.register_model(
            "echo_base", "v1", SimpleCallableModel(lambda feats: 0.55), registered_by="model_engineer"
        )
        ControlledModelRegistry.approve_model("echo_base", "v1", approved_by="risk_officer")

        eval_service = ModelEvaluationService(ledger=ledger)
        rec = eval_service.evaluate_and_promote(
            candidate_model_id="echo_cand",
            candidate_version="v2",
            baseline_model_id="echo_base",
            baseline_version="v1",
            dataset_id="holdout_controlled_01",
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
    # 1. Unvalidated parametric distribution (bare boolean cannot force empirical validation)
    dist = generate_multi_horizon_distribution(
        reference_price=1000.0,
        horizon="10d",
        observed_sample_size=150,
        is_empirically_validated=True,  # Caller boolean is ignored!
    )
    assert dist.calibration_status == "THEORETICAL_MODEL_ESTIMATE"
    assert "unvalidated" in dist.calibration_details.lower()

    # 2. Insufficient sample size
    dist_small = generate_multi_horizon_distribution(
        reference_price=1000.0,
        horizon="10d",
        observed_sample_size=15,
    )
    assert dist_small.calibration_status == "INSUFFICIENT_VALIDATION_DATA"

    # 3. Validated with authentic verified ValidationArtifact
    valid_art = ValidationArtifact(
        artifact_id="art_valid_12345",
        model_id="echo-calibrated-v1",
        model_version="echo-calibrated-v1",
        dataset_id="holdout_ds_2026",
        dataset_content_hash="sha256_dataset_content_hash_1234",
        effective_sample_size=75,
        brier_score=0.1820,
        log_loss=0.4850,
        directional_accuracy=64.5,
    )
    sign_test_artifact(valid_art)

    dist_val = generate_multi_horizon_distribution(
        reference_price=1000.0,
        horizon="10d",
        observed_sample_size=75,
        validation_artifact=valid_art,
    )
    assert dist_val.calibration_status == "EMPIRICALLY_VALIDATED"
