"""Continuous Research Improvement & Experiment Ledger for ECHO Intelligence.

Maintains immutable validation records of candidate analytical methodologies,
enforces out-of-sample promotion criteria, and preserves model lineage.
"""

import os
import json
import uuid
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, ConfigDict, Field

from backend.app.core.config import settings

logger = logging.getLogger(__name__)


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
    ) -> ModelExperimentRecord:
        """Evaluate a candidate model against baseline under strict promotion rules:
        1. Must demonstrate at least 1.5% relative Brier score improvement over baseline.
        2. Must demonstrate non-inferior directional accuracy (within 0.5% tolerance).
        3. Must not worsen log loss by > 5% (tail risk constraint).
        4. Must meet minimum effective sample size (n >= 50).
        """
        # Relative Brier improvement
        relative_brier_improvement = (
            ((baseline_brier - candidate_brier) / max(1e-6, baseline_brier)) * 100.0
        )
        beats_brier = relative_brier_improvement >= 1.5
        beats_accuracy = candidate_acc >= (baseline_acc - 0.5)
        safe_tail_risk = candidate_log_loss <= (baseline_log_loss * 1.05)
        sufficient_sample = sample_size >= 50

        is_promoted = beats_brier and beats_accuracy and safe_tail_risk and sufficient_sample
        if is_promoted:
            verdict = (
                f"PROMOTED: Candidate {candidate_version} outperformed baseline {baseline_version} on holdout "
                f"(+{relative_brier_improvement:.2f}% Brier improvement, n={sample_size})."
            )
        else:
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
        """Compute metrics directly from independent holdout prediction arrays, preventing blind metric trust."""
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

        return self.evaluate_and_register_candidate(
            candidate_version=candidate_version,
            baseline_version=baseline_version,
            dataset_hash=dataset_hash,
            evaluation_window=evaluation_window,
            sample_size=n,
            candidate_brier=cand_brier,
            baseline_brier=base_brier,
            candidate_acc=cand_acc,
            baseline_acc=base_acc,
            candidate_log_loss=cand_log_loss,
            baseline_log_loss=base_log_loss,
        )

    def list_experiments(self) -> List[ModelExperimentRecord]:
        return list(self._experiments)
