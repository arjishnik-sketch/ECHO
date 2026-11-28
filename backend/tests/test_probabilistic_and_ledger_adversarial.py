"""Adversarial tests for Probabilistic Calibration & Promotion Gate Security (Mission 12.1.2).

Verifies that empirical calibration requires a cryptographically verified ValidationArtifact,
Wilson confidence intervals use genuine observed sample sizes (no default 150), and
experiment ledger rejects direct metric injection without internal artifacts.
"""

import uuid
import pytest
import tempfile
from pathlib import Path

from backend.app.intelligence.probabilistic_engine import (
    ValidationArtifact,
    verify_validation_artifact,
    compute_target_probabilities,
    generate_multi_horizon_distribution,
    sign_test_artifact,
)
from backend.app.intelligence.experiment_ledger import (
    ExperimentLedger,
    HoldoutDatasetRegistry,
    SecurityError,
)
from backend.app.intelligence.model_evaluation_service import (
    ControlledModelRegistry,
    SimpleCallableModel,
)


def test_wilson_ci_degrees_of_freedom_no_default_150():
    """Verify compute_target_probabilities produces honest unconstrained intervals when n=0, never defaulting to 150."""
    # When sample_size=0 or None, touch_ci_95 and close_ci_95 must be [0.0, 1.0]
    res_zero = compute_target_probabilities(
        reference_price=100.0,
        horizon_days=10,
        sample_size=0,
    )
    assert len(res_zero) > 0
    for target in res_zero:
        assert target.touch_ci_95 == (0.0, 1.0)
        assert target.close_ci_95 == (0.0, 1.0)

    # When actual sample size is small (e.g. n=5), intervals must be wide
    res_small = compute_target_probabilities(
        reference_price=100.0,
        horizon_days=10,
        sample_size=5,
    )
    # When sample size is large (e.g. n=200), intervals must be narrow
    res_large = compute_target_probabilities(
        reference_price=100.0,
        horizon_days=10,
        sample_size=200,
    )
    small_width = res_small[0].close_ci_95[1] - res_small[0].close_ci_95[0]
    large_width = res_large[0].close_ci_95[1] - res_large[0].close_ci_95[0]
    assert small_width > large_width, f"Width for n=5 ({small_width}) must be wider than for n=200 ({large_width})"


def test_validation_artifact_tampering_and_sample_size_enforcement():
    """Verify ValidationArtifact rejects forged signatures and sample sizes under 50."""
    # 0. Blank signature rejection
    blank_art = ValidationArtifact(
        artifact_id="art_blank",
        model_version="echo-v1",
        dataset_id="ds_01",
        dataset_content_hash="sha256_abcdef1234567890",
        effective_sample_size=80,
        brier_score=0.18,
        log_loss=0.50,
        directional_accuracy=65.0,
        artifact_signature="",
    )
    ok_b, reason_b = verify_validation_artifact(blank_art)
    assert ok_b is False
    assert "missing or blank" in reason_b

    # 1. Sample size < 50 with valid signature
    small_art = ValidationArtifact(
        artifact_id="art_small",
        model_version="echo-v1",
        dataset_id="ds_01",
        dataset_content_hash="sha256_abcdef1234567890",
        effective_sample_size=35,  # < 50
        brier_score=0.18,
        log_loss=0.50,
        directional_accuracy=65.0,
    )
    sign_test_artifact(small_art)
    ok, reason = verify_validation_artifact(small_art)
    assert ok is False
    assert "below minimum required threshold (50)" in reason

    # 2. Tampered signature
    valid_art = ValidationArtifact(
        artifact_id="art_valid",
        model_version="echo-v1",
        dataset_id="ds_01",
        dataset_content_hash="sha256_abcdef1234567890",
        effective_sample_size=80,
        brier_score=0.18,
        log_loss=0.50,
        directional_accuracy=65.0,
    )
    sign_test_artifact(valid_art)

    # Tamper with brier_score without recomputing signature
    tampered_art = valid_art.model_copy()
    tampered_art.brier_score = 0.12  # forged improvement
    ok_tamper, reason_tamper = verify_validation_artifact(tampered_art)
    assert ok_tamper is False
    assert "signature mismatch" in reason_tamper.lower()


def test_rejection_of_caller_boolean_empirical_status():
    """Verify a caller passing is_empirically_validated=True without a valid artifact is strictly rejected."""
    dist = generate_multi_horizon_distribution(
        reference_price=500.0,
        horizon="10d",
        observed_sample_size=100,
        is_empirically_validated=True,  # Caller attempting to force status
    )
    assert dist.calibration_status == "THEORETICAL_MODEL_ESTIMATE"
    assert dist.calibration_status != "EMPIRICALLY_VALIDATED"


def test_experiment_ledger_rejects_direct_metric_injection():
    """Verify evaluate_and_register_candidate rejects promotion when called with bare floats and no artifact."""
    with tempfile.TemporaryDirectory() as tmpdir:
        ledger = ExperimentLedger(ledger_file=Path(tmpdir) / "ledger.json")

        # Caller injects glowing metrics directly - must raise SecurityError and fail closed
        with pytest.raises(SecurityError, match="Caller-controlled evaluation and metric injection is strictly prohibited"):
            ledger.evaluate_and_register_candidate(
                candidate_version="forged-model-v99",
                baseline_version="prod-baseline-v0",
                dataset_hash="hash_fake",
                evaluation_window="2026",
                sample_size=500,
                candidate_brier=0.100,  # 50% better
                baseline_brier=0.200,
                candidate_acc=85.0,
                baseline_acc=60.0,
                candidate_log_loss=0.30,
                baseline_log_loss=0.55,
                verified_artifact=None,  # No artifact!
            )


def test_experiment_ledger_strict_accuracy_non_inferiority():
    """Verify promotion strictly rejects candidate accuracy deterioration (no 0.5% tolerance)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        ledger = ExperimentLedger(ledger_file=Path(tmpdir) / "ledger.json")

        HoldoutDatasetRegistry.clear()
        ControlledModelRegistry.clear()

        ControlledModelRegistry.register_model(
            "echo-v0", "echo-v0", SimpleCallableModel(lambda f: 0.5), artifact_hash="hash_artifact_v1", registered_by="model_engineer"
        )
        ControlledModelRegistry.approve_model("echo-v0", "echo-v0", approved_by="risk_officer")

        ControlledModelRegistry.register_model(
            "echo-v1", "echo-v1", SimpleCallableModel(lambda f: 0.6), artifact_hash="hash_artifact_v1", registered_by="model_engineer"
        )
        ControlledModelRegistry.approve_model("echo-v1", "echo-v1", approved_by="risk_officer")

        records = [
            {"timestamp": f"2026-01-{i+1:04d}", "features": {"f": i}, "actual_outcome": i % 2}
            for i in range(100)
        ]
        ds = HoldoutDatasetRegistry.register_dataset(
            dataset_id="ds_test",
            records=records,
            instrument_universe=["NIFTY50"],
            forecast_horizon="10d",
        )

        base_art = ValidationArtifact(
            artifact_id=f"art_base_{uuid.uuid4().hex[:8]}",
            model_id="echo-v0",
            model_version="echo-v0",
            dataset_id="ds_test",
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=100,
            brier_score=0.200,
            directional_accuracy=65.0,
            log_loss=0.50,
        )
        sign_test_artifact(base_art)

        # Candidate has 5% Brier improvement, but 64.8% accuracy (0.2% worse than 65.0%)
        cand_art = ValidationArtifact(
            artifact_id=f"art_cand_{uuid.uuid4().hex[:8]}",
            model_id="echo-v1",
            model_version="echo-v1",
            dataset_id="ds_test",
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=100,
            brier_score=0.185,  # 7.5% improvement
            directional_accuracy=64.8,  # Inferior!
            log_loss=0.48,
        )
        sign_test_artifact(cand_art)

        record = ledger.promote_from_evaluation_artifacts(cand_art, base_art)
        assert record.is_promoted is False
        assert "Inferior accuracy" in record.promotion_verdict
