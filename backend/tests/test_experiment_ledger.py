"""Unit tests for Continuous Improvement and Model Experiment Ledger (WP12 / Mission 12.1.3B)."""

import uuid
import pytest
import tempfile
from pathlib import Path

from backend.app.intelligence.experiment_ledger import (
    ExperimentLedger,
    HoldoutDatasetRegistry,
    SecurityError,
)
from backend.app.intelligence.probabilistic_engine import ValidationArtifact, sign_test_artifact
from backend.app.intelligence.model_evaluation_service import (
    ControlledModelRegistry,
    SimpleCallableModel,
)


def test_experiment_ledger_promotion_logic():
    """Verify candidate model promotion occurs strictly through verified artifacts and blocks caller metric injection."""
    with tempfile.TemporaryDirectory() as tmpdir:
        ledger_path = Path(tmpdir) / "test_ledger.json"
        ledger = ExperimentLedger(ledger_file=ledger_path)

        HoldoutDatasetRegistry.clear()
        ControlledModelRegistry.clear()

        # Register and approve models
        ControlledModelRegistry.register_model(
            "echo_fusion", "echo-signal-v1.0", SimpleCallableModel(lambda f: 0.5), artifact_hash="hash_artifact_v1", registered_by="model_engineer"
        )
        ControlledModelRegistry.approve_model("echo_fusion", "echo-signal-v1.0", approved_by="risk_officer")

        ControlledModelRegistry.register_model(
            "echo_fusion", "echo-fusion-v2.1", SimpleCallableModel(lambda f: 0.6), artifact_hash="hash_artifact_v1", registered_by="model_engineer"
        )
        ControlledModelRegistry.approve_model("echo_fusion", "echo-fusion-v2.1", approved_by="risk_officer")

        ControlledModelRegistry.register_model(
            "echo_fusion", "echo-overfit-v0.9", SimpleCallableModel(lambda f: 0.4), artifact_hash="hash_artifact_v1", registered_by="model_engineer"
        )
        ControlledModelRegistry.approve_model("echo_fusion", "echo-overfit-v0.9", approved_by="risk_officer")

        mock_records = [
            {"timestamp": f"2026-01-{i+1:04d}", "features": {"f": i}, "actual_outcome": i % 2}
            for i in range(100)
        ]
        frozen_ds = HoldoutDatasetRegistry.register_dataset(
            dataset_id="holdout_ds",
            records=mock_records,
            instrument_universe=["NIFTY50"],
            forecast_horizon="10d",
        )

        art_base = ValidationArtifact(
            artifact_id=f"art_base_1_{uuid.uuid4().hex[:8]}",
            model_id="echo_fusion",
            model_version="echo-signal-v1.0",
            dataset_id="holdout_ds",
            dataset_content_hash=frozen_ds.dataset_content_hash,
            effective_sample_size=350,
            brier_score=0.220,
            directional_accuracy=57.0,
            log_loss=0.580,
            evaluation_window="2026-06-01 to 2026-11-20",
        )
        sign_test_artifact(art_base)

        art_pass = ValidationArtifact(
            artifact_id=f"art_candidate_pass_{uuid.uuid4().hex[:8]}",
            model_id="echo_fusion",
            model_version="echo-fusion-v2.1",
            dataset_id="holdout_ds",
            dataset_content_hash=frozen_ds.dataset_content_hash,
            effective_sample_size=350,
            brier_score=0.185,
            directional_accuracy=62.5,
            log_loss=0.520,
            evaluation_window="2026-06-01 to 2026-11-20",
        )
        sign_test_artifact(art_pass)

        # 1. Unsafe caller-controlled evaluate_and_register_candidate must raise SecurityError
        with pytest.raises(SecurityError, match="Caller-controlled evaluation and metric injection is strictly prohibited"):
            ledger.evaluate_and_register_candidate(
                candidate_version="echo-fusion-v2.1",
                baseline_version="echo-signal-v1.0",
                dataset_hash=frozen_ds.dataset_content_hash,
                evaluation_window="2026-06-01 to 2026-11-20",
                sample_size=350,
                candidate_brier=0.185,
                baseline_brier=0.220,
                candidate_acc=62.5,
                baseline_acc=57.0,
                candidate_log_loss=0.520,
                baseline_log_loss=0.580,
                verified_artifact=art_pass,
            )

        # 2. Superior candidate model promoted via promote_from_evaluation_artifacts
        rec_pass = ledger.promote_from_evaluation_artifacts(art_pass, art_base)
        assert rec_pass.is_promoted is True
        assert "PROMOTED" in rec_pass.promotion_verdict

        # 3. Inferior candidate model rejected via promote_from_evaluation_artifacts
        art_fail = ValidationArtifact(
            artifact_id=f"art_candidate_fail_{uuid.uuid4().hex[:8]}",
            model_id="echo_fusion",
            model_version="echo-overfit-v0.9",
            dataset_id="holdout_ds",
            dataset_content_hash=frozen_ds.dataset_content_hash,
            effective_sample_size=350,
            brier_score=0.245,
            directional_accuracy=54.0,
            log_loss=0.690,
            evaluation_window="2026-06-01 to 2026-11-20",
        )
        sign_test_artifact(art_fail)

        art_base_2 = ValidationArtifact(
            artifact_id=f"art_base_2_{uuid.uuid4().hex[:8]}",
            model_id="echo_fusion",
            model_version="echo-fusion-v2.1",
            dataset_id="holdout_ds",
            dataset_content_hash=frozen_ds.dataset_content_hash,
            effective_sample_size=350,
            brier_score=0.185,
            directional_accuracy=62.5,
            log_loss=0.520,
            evaluation_window="2026-06-01 to 2026-11-20",
        )
        sign_test_artifact(art_base_2)

        rec_fail = ledger.promote_from_evaluation_artifacts(art_fail, art_base_2)
        assert rec_fail.is_promoted is False
        assert "REJECTED" in rec_fail.promotion_verdict

        # 4. Persistence verification across reload
        reloaded_ledger = ExperimentLedger(ledger_file=ledger_path)
        exps = reloaded_ledger.list_experiments()
        assert len(exps) == 2
        assert exps[0].candidate_version == "echo-fusion-v2.1"
        assert exps[1].candidate_version == "echo-overfit-v0.9"
