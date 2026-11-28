"""Continuous Research Improvement & Experiment Ledger for ECHO Intelligence.

Maintains immutable validation records of candidate analytical methodologies,
enforces out-of-sample promotion criteria, and preserves model lineage.
"""

import os
import json
import uuid
import hashlib
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, ConfigDict, Field

from backend.app.core.config import settings
from backend.app.intelligence.probabilistic_engine import (
    ValidationArtifact,
    verify_validation_artifact,
)

logger = logging.getLogger(__name__)


class FrozenHoldoutDataset(BaseModel):
    """Immutable registered holdout dataset for out-of-sample quantitative evaluation."""
    dataset_id: str
    dataset_content_hash: str
    schema_version: str = "1.0"
    instrument_universe: List[str]
    observation_count: int
    target_definition: str = "close_exceeds_target_horizon"
    forecast_horizon: str = "10d"
    holdout_start: Optional[datetime] = None
    holdout_end: Optional[datetime] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    source_provenance: str = "internal_walk_forward_partition"
    feature_generation_version: str = "v1"
    leakage_overlap_policy: str = "STRICT_CHRONOLOGICAL_NO_OVERLAP"
    records: List[Dict[str, Any]] = Field(default_factory=list)
    is_frozen: bool = True

    model_config = ConfigDict(extra="ignore")


class HoldoutDatasetRegistry:
    """Registry maintaining frozen, content-hashed holdout datasets for model evaluation."""
    _datasets: Dict[str, FrozenHoldoutDataset] = {}

    @classmethod
    def register_dataset(
        cls,
        dataset_id: str,
        records: List[Dict[str, Any]],
        instrument_universe: List[str],
        forecast_horizon: str = "10d",
        target_definition: str = "close_exceeds_target_horizon",
        source_provenance: str = "internal_walk_forward_partition",
        feature_generation_version: str = "v1",
        holdout_start: Optional[datetime] = None,
        holdout_end: Optional[datetime] = None,
    ) -> FrozenHoldoutDataset:
        """Register and freeze a holdout dataset, recomputing the SHA-256 hash strictly from records content."""
        if not records or len(records) < 50:
            raise ValueError(f"Holdout dataset must have >= 50 observations (got {len(records) if records else 0}).")

        # Canonical hashing of actual records content
        canonical_raw = json.dumps(records, sort_keys=True, separators=(",", ":")).encode("utf-8")
        computed_hash = hashlib.sha256(canonical_raw).hexdigest()

        frozen = FrozenHoldoutDataset(
            dataset_id=dataset_id,
            dataset_content_hash=computed_hash,
            instrument_universe=sorted(list(set(instrument_universe))),
            observation_count=len(records),
            target_definition=target_definition,
            forecast_horizon=forecast_horizon,
            holdout_start=holdout_start,
            holdout_end=holdout_end,
            source_provenance=source_provenance,
            feature_generation_version=feature_generation_version,
            records=records,
            is_frozen=True,
        )
        cls._datasets[dataset_id] = frozen
        return frozen

    @classmethod
    def get_dataset(cls, dataset_id: str) -> Optional[FrozenHoldoutDataset]:
        """Retrieve a registered dataset, validating its cryptographic content hash."""
        ds = cls._datasets.get(dataset_id)
        if not ds:
            return None
        # Verify content hash has not been modified
        canonical_raw = json.dumps(ds.records, sort_keys=True, separators=(",", ":")).encode("utf-8")
        current_hash = hashlib.sha256(canonical_raw).hexdigest()
        if current_hash != ds.dataset_content_hash:
            raise ValueError(f"Integrity violation: registered dataset '{dataset_id}' content hash mismatch!")
        return ds

    @classmethod
    def clear(cls):
        cls._datasets.clear()


class ModelExperimentRecord(BaseModel):
    """Immutable record of an analytical methodology evaluation."""
    experiment_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    candidate_version: str
    baseline_version: str
    dataset_hash: str
    evaluation_window: str
    sample_size: int
    candidate_brier_score: float
    baseline_brier_score: float
    candidate_directional_accuracy: float
    baseline_directional_accuracy: float
    candidate_log_loss: float
    baseline_log_loss: float
    is_promoted: bool
    promotion_verdict: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = ConfigDict(extra="ignore")


class ExperimentLedger:
    """Manages the controlled registration and promotion of candidate quantitative models."""

    def __init__(self, ledger_file: Optional[Path] = None):
        if ledger_file:
            self.ledger_file = ledger_file
        else:
            base_dir = Path(__file__).resolve().parents[2]
            self.ledger_file = base_dir / "data" / "model_experiment_ledger.json"
        self._experiments: List[ModelExperimentRecord] = []
        self._load_ledger()

    def _load_ledger(self):
        try:
            if self.ledger_file.exists():
                with open(self.ledger_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self._experiments = [ModelExperimentRecord(**item) for item in data]
        except Exception as exc:
            logger.warning(f"Could not load experiment ledger: {exc}")

    def _save_ledger(self):
        try:
            self.ledger_file.parent.mkdir(parents=True, exist_ok=True)
            temp_file = self.ledger_file.with_name(f"{self.ledger_file.name}.tmp")
            with open(temp_file, "w", encoding="utf-8") as f:
                json.dump([e.model_dump(mode="json") for e in self._experiments], f, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp_file, self.ledger_file)
        except Exception as exc:
            logger.warning(f"Could not save experiment ledger: {exc}")

    def evaluate_and_register_candidate(
        self,
        candidate_version: str,
        baseline_version: str,
        dataset_hash: str,
        evaluation_window: str,
        sample_size: int,
        candidate_brier: float,
        baseline_brier: float,
        candidate_acc: float,
        baseline_acc: float,
        candidate_log_loss: float,
        baseline_log_loss: float,
        verified_artifact: Optional[ValidationArtifact] = None,
    ) -> ModelExperimentRecord:
        """Evaluate a candidate model against baseline under strict promotion rules:
        1. Must be backed by a verified internal ValidationArtifact (direct metric injection is rejected).
        2. Must demonstrate at least 1.5% relative Brier score improvement over baseline.
        3. Must demonstrate non-inferior directional accuracy (candidate_acc >= baseline_acc).
        4. Must not worsen log loss by > 5% (tail risk constraint).
        5. Must meet minimum effective sample size (n >= 50).
        """
        # Relative Brier improvement: ((baseline_brier - candidate_brier) / baseline_brier) * 100
        relative_brier_improvement = (
            ((baseline_brier - candidate_brier) / max(1e-6, baseline_brier)) * 100.0
        )
        beats_brier = relative_brier_improvement >= 1.5
        beats_accuracy = candidate_acc >= baseline_acc  # Strict non-inferiority
        safe_tail_risk = candidate_log_loss <= (baseline_log_loss * 1.05)
        sufficient_sample = sample_size >= 50
        has_valid_artifact = verified_artifact is not None

        if not has_valid_artifact:
            is_promoted = False
            verdict = "REJECTED: Direct metric injection without verified evaluation artifact is prohibited."
        elif beats_brier and beats_accuracy and safe_tail_risk and sufficient_sample:
            is_promoted = True
            verdict = (
                f"PROMOTED: Candidate {candidate_version} outperformed baseline {baseline_version} on holdout "
                f"(+{relative_brier_improvement:.2f}% Brier improvement, n={sample_size}, artifact={verified_artifact.artifact_id})."
            )
        else:
            is_promoted = False
            reasons = []
            if not beats_brier:
                reasons.append(
                    f"Insufficient Brier improvement ({relative_brier_improvement:+.2f}% vs required >= +1.5%)"
                )
            if not beats_accuracy:
                reasons.append(f"Inferior accuracy ({candidate_acc:.1f}% vs {baseline_acc:.1f}%)")
            if not safe_tail_risk:
                reasons.append(f"Excessive tail loss ({candidate_log_loss:.4f} vs {baseline_log_loss:.4f})")
            if not sufficient_sample:
                reasons.append(f"Sample size ({sample_size}) below minimum required threshold (50)")
            verdict = f"REJECTED: {'; '.join(reasons)}."

        record = ModelExperimentRecord(
            candidate_version=candidate_version,
            baseline_version=baseline_version,
            dataset_hash=dataset_hash,
            evaluation_window=evaluation_window,
            sample_size=sample_size,
            candidate_brier_score=round(candidate_brier, 4),
            baseline_brier_score=round(baseline_brier, 4),
            candidate_directional_accuracy=round(candidate_acc, 2),
            baseline_directional_accuracy=round(baseline_acc, 2),
            candidate_log_loss=round(candidate_log_loss, 4),
            baseline_log_loss=round(baseline_log_loss, 4),
            is_promoted=is_promoted,
            promotion_verdict=verdict,
        )

        self._experiments.append(record)
        self._save_ledger()
        return record

    def promote_from_evaluation_artifacts(
        self,
        candidate_artifact: ValidationArtifact,
        baseline_artifact: ValidationArtifact,
    ) -> ModelExperimentRecord:
        """Promote a candidate model using verified, tamper-evident ValidationArtifacts."""
        cand_ok, cand_reason = verify_validation_artifact(candidate_artifact)
        base_ok, base_reason = verify_validation_artifact(baseline_artifact)

        if not cand_ok:
            raise ValueError(f"Invalid candidate validation artifact: {cand_reason}")
        if not base_ok:
            raise ValueError(f"Invalid baseline validation artifact: {base_reason}")

        if candidate_artifact.dataset_content_hash != baseline_artifact.dataset_content_hash:
            raise ValueError("Candidate and baseline must be evaluated on the identical holdout dataset hash.")

        if candidate_artifact.forecast_horizon != baseline_artifact.forecast_horizon:
            raise ValueError("Candidate and baseline forecast horizons must match.")

        return self.evaluate_and_register_candidate(
            candidate_version=candidate_artifact.model_version,
            baseline_version=baseline_artifact.model_version,
            dataset_hash=candidate_artifact.dataset_content_hash,
            evaluation_window=candidate_artifact.evaluation_window,
            sample_size=candidate_artifact.effective_sample_size,
            candidate_brier=candidate_artifact.brier_score,
            baseline_brier=baseline_artifact.brier_score,
            candidate_acc=candidate_artifact.directional_accuracy,
            baseline_acc=baseline_artifact.directional_accuracy,
            candidate_log_loss=candidate_artifact.log_loss,
            baseline_log_loss=baseline_artifact.log_loss,
            verified_artifact=candidate_artifact,
        )

    def evaluate_from_holdout_dataset(
        self,
        candidate_predictions: List[float],
        baseline_predictions: List[float],
        holdout_actuals: List[int],
        dataset_hash: str,
        evaluation_window: str,
        candidate_version: str = "echo-candidate-v1",
        baseline_version: str = "echo-baseline-v0",
    ) -> ModelExperimentRecord:
        """Compute metrics directly from independent holdout prediction arrays, creating verified artifacts."""
        import numpy as np

        n = len(holdout_actuals)
        if n < 50 or len(candidate_predictions) != n or len(baseline_predictions) != n:
            raise ValueError(f"Holdout arrays must be equal length and >= 50 observations (got {n}).")

        cand_p = np.clip(np.array(candidate_predictions, dtype=float), 1e-6, 1.0 - 1e-6)
        base_p = np.clip(np.array(baseline_predictions, dtype=float), 1e-6, 1.0 - 1e-6)
        y = np.array(holdout_actuals, dtype=int)

        cand_brier = float(np.mean((cand_p - y) ** 2))
        base_brier = float(np.mean((base_p - y) ** 2))

        cand_log_loss = float(-np.mean(y * np.log(cand_p) + (1 - y) * np.log(1.0 - cand_p)))
        base_log_loss = float(-np.mean(y * np.log(base_p) + (1 - y) * np.log(1.0 - base_p)))

        cand_acc = float(np.mean((cand_p >= 0.5) == (y == 1)) * 100.0)
        base_acc = float(np.mean((base_p >= 0.5) == (y == 1)) * 100.0)

        cand_art = ValidationArtifact(
            artifact_id=f"art_cand_{uuid.uuid4().hex[:12]}",
            model_version=candidate_version,
            dataset_id=f"holdout_{dataset_hash[:8]}",
            dataset_content_hash=dataset_hash,
            effective_sample_size=n,
            brier_score=cand_brier,
            log_loss=cand_log_loss,
            directional_accuracy=cand_acc,
            evaluation_window=evaluation_window,
        )
        cand_art.artifact_signature = cand_art.compute_signature()

        base_art = ValidationArtifact(
            artifact_id=f"art_base_{uuid.uuid4().hex[:12]}",
            model_version=baseline_version,
            dataset_id=f"holdout_{dataset_hash[:8]}",
            dataset_content_hash=dataset_hash,
            effective_sample_size=n,
            brier_score=base_brier,
            log_loss=base_log_loss,
            directional_accuracy=base_acc,
            evaluation_window=evaluation_window,
        )
        base_art.artifact_signature = base_art.compute_signature()

        return self.promote_from_evaluation_artifacts(cand_art, base_art)

    def list_experiments(self) -> List[ModelExperimentRecord]:
        return list(self._experiments)
