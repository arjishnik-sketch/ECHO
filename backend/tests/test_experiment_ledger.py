"""Unit tests for Continuous Improvement and Model Experiment Ledger (WP12)."""

import pytest
import tempfile
from pathlib import Path

from backend.app.intelligence.experiment_ledger import ExperimentLedger
from backend.app.intelligence.probabilistic_engine import ValidationArtifact


def test_experiment_ledger_promotion_logic():
    """Verify candidate model promotion occurs only when all holdout criteria are met."""
    with tempfile.TemporaryDirectory() as tmpdir:
        ledger_path = Path(tmpdir) / "test_ledger.json"
        ledger = ExperimentLedger(ledger_file=ledger_path)

        art_pass = ValidationArtifact(
            artifact_id="art_candidate_pass",
            model_version="echo-fusion-v2.1",
            dataset_id="holdout_ds",
            dataset_content_hash="sha256_dataset_hash",
            effective_sample_size=350,
            brier_score=0.185,
            directional_accuracy=62.5,
            log_loss=0.520,
        )
        art_pass.artifact_signature = art_pass.compute_signature()

        # 1. Superior candidate model: better Brier, higher accuracy, lower log loss
        rec_pass = ledger.evaluate_and_register_candidate(
            candidate_version="echo-fusion-v2.1",
            baseline_version="echo-signal-v1.0",
            dataset_hash="a1b2c3d4e5f6",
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
        assert rec_pass.is_promoted is True
        assert "PROMOTED" in rec_pass.promotion_verdict

        # 2. Inferior candidate model: worse Brier score and lower accuracy
        rec_fail = ledger.evaluate_and_register_candidate(
            candidate_version="echo-overfit-v0.9",
            baseline_version="echo-fusion-v2.1",
            dataset_hash="a1b2c3d4e5f6",
            evaluation_window="2026-06-01 to 2026-11-20",
            sample_size=350,
            candidate_brier=0.245,
            baseline_brier=0.185,
            candidate_acc=54.0,
            baseline_acc=62.5,
            candidate_log_loss=0.690,
            baseline_log_loss=0.520,
        )
        assert rec_fail.is_promoted is False
        assert "REJECTED" in rec_fail.promotion_verdict

        # 3. Persistence verification across reload
        reloaded_ledger = ExperimentLedger(ledger_file=ledger_path)
        exps = reloaded_ledger.list_experiments()
        assert len(exps) == 2
        assert exps[0].candidate_version == "echo-fusion-v2.1"
        assert exps[1].candidate_version == "echo-overfit-v0.9"
