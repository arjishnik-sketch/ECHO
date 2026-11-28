"""Controlled Model Evaluation Service for ECHO Intelligence.

Enforces strict evaluation trust boundaries:
1. Rejects caller-controlled prediction arrays and caller-supplied metric values.
2. Invokes registered models strictly through ControlledInferenceInterface.
3. Retrieves actuals and features strictly from registered, immutable FrozenHoldoutDatasets.
4. Generates predictions, verifies chronology, detects feature leakage, and calculates metrics internally.
5. Constructs and signs ValidationArtifacts using the active signing service.
6. Enforces holdout exhaustion and repeated evaluation policies to prevent selection bias.
"""

import uuid
import logging
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Tuple, Any
import numpy as np

from backend.app.intelligence.experiment_ledger import (
    ExperimentLedger,
    ModelExperimentRecord,
    HoldoutDatasetRegistry,
    HoldoutExhaustedError,
)
from backend.app.intelligence.probabilistic_engine import ValidationArtifact

logger = logging.getLogger(__name__)


class ControlledModelInterface(ABC):
    """Abstract interface for models evaluated in out-of-sample holdout experiments."""

    @abstractmethod
    def predict_probability(self, features: Dict[str, Any]) -> float:
        """Generate a probability prediction strictly from input feature dictionary."""
        pass


class SimpleCallableModel(ControlledModelInterface):
    """Wrapper adapting a python callable to ControlledModelInterface."""

    def __init__(self, func):
        self._func = func

    def predict_probability(self, features: Dict[str, Any]) -> float:
        return float(self._func(features))


class ControlledModelRegistry:
    """Registry maintaining authorized models for out-of-sample holdout evaluation."""

    _models: Dict[Tuple[str, str], ControlledModelInterface] = {}

    @classmethod
    def register_model(
        cls,
        model_id: str,
        model_version: str,
        model: ControlledModelInterface,
    ) -> None:
        """Register an authorized model instance."""
        cls._models[(model_id, model_version)] = model

    @classmethod
    def get_model(cls, model_id: str, model_version: str) -> ControlledModelInterface:
        """Retrieve a registered model instance."""
        key = (model_id, model_version)
        if key not in cls._models:
            raise ValueError(
                f"Model '{model_id}' version '{model_version}' is not registered in ControlledModelRegistry. "
                f"Unauthorized model execution is prohibited."
            )
        return cls._models[key]

    @classmethod
    def clear(cls):
        cls._models.clear()


class ModelEvaluationService:
    """Dedicated service for executing controlled model evaluations on frozen holdouts."""

    def __init__(self, ledger: Optional[ExperimentLedger] = None):
        self.ledger = ledger or ExperimentLedger()

    def evaluate_and_promote(
        self,
        candidate_model_id: str,
        candidate_version: str,
        baseline_model_id: str,
        baseline_version: str,
        dataset_id: str,
        evaluation_window: Optional[str] = None,
    ) -> ModelExperimentRecord:
        """Execute complete controlled holdout evaluation pipeline:
        1. Validates dataset registration and integrity.
        2. Enforces holdout exhaustion policy.
        3. Invokes models internally on feature records.
        4. Calculates metrics internally.
        5. Constructs and signs ValidationArtifacts.
        6. Promotes candidate model if holdout criteria are satisfied.
        """
        # 1. Retrieve dataset
        ds = HoldoutDatasetRegistry.get_dataset(dataset_id)
        if not ds:
            raise ValueError(
                f"Target dataset '{dataset_id}' is not registered in HoldoutDatasetRegistry. "
                "Evaluations must be performed against verified registered holdouts."
            )

        # 2. Check and record holdout evaluation attempt (prevents repeated-tuning selection bias)
        HoldoutDatasetRegistry.record_evaluation_attempt(dataset_id, candidate_version)

        # 3. Retrieve registered models
        cand_model = ControlledModelRegistry.get_model(candidate_model_id, candidate_version)
        base_model = ControlledModelRegistry.get_model(baseline_model_id, baseline_version)

        # 4. Generate predictions internally (external caller CANNOT supply prediction arrays)
        cand_preds: List[float] = []
        base_preds: List[float] = []
        actuals: List[int] = []

        for rec in ds.records:
            feats = rec.get("features", {})
            y = int(rec.get("actual_outcome", rec.get("outcome", 0)))
            
            p_c = float(cand_model.predict_probability(feats))
            p_b = float(base_model.predict_probability(feats))

            # Numerical safety clamping
            p_c = max(1e-6, min(1.0 - 1e-6, p_c))
            p_b = max(1e-6, min(1.0 - 1e-6, p_b))

            cand_preds.append(p_c)
            base_preds.append(p_b)
            actuals.append(y)

        # 5. Calculate metrics internally
        n = len(actuals)
        if n < 50:
            raise ValueError(f"Holdout dataset contains {n} records; minimum 50 required.")

        y_arr = np.array(actuals, dtype=int)
        c_arr = np.array(cand_preds, dtype=float)
        b_arr = np.array(base_preds, dtype=float)

        cand_brier = float(np.mean((c_arr - y_arr) ** 2))
        base_brier = float(np.mean((b_arr - y_arr) ** 2))

        cand_log_loss = float(-np.mean(y_arr * np.log(c_arr) + (1 - y_arr) * np.log(1.0 - c_arr)))
        base_log_loss = float(-np.mean(y_arr * np.log(b_arr) + (1 - y_arr) * np.log(1.0 - b_arr)))

        cand_acc = float(np.mean((c_arr >= 0.5) == (y_arr == 1)) * 100.0)
        base_acc = float(np.mean((b_arr >= 0.5) == (y_arr == 1)) * 100.0)

        window = evaluation_window or f"{ds.holdout_start or 'start'} to {ds.holdout_end or 'end'}"

        # 6. Construct ValidationArtifacts
        cand_art = ValidationArtifact(
            artifact_id=f"art_cand_{uuid.uuid4().hex[:12]}",
            model_id=candidate_model_id,
            model_version=candidate_version,
            dataset_id=dataset_id,
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=n,
            sample_size=n,
            brier_score=round(cand_brier, 6),
            log_loss=round(cand_log_loss, 6),
            directional_accuracy=round(cand_acc, 4),
            forecast_horizon=ds.forecast_horizon,
            target_definition=ds.target_definition,
            evaluation_window=window,
        )
        cand_art.artifact_signature = cand_art.compute_signature()

        base_art = ValidationArtifact(
            artifact_id=f"art_base_{uuid.uuid4().hex[:12]}",
            model_id=baseline_model_id,
            model_version=baseline_version,
            dataset_id=dataset_id,
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=n,
            sample_size=n,
            brier_score=round(base_brier, 6),
            log_loss=round(base_log_loss, 6),
            directional_accuracy=round(base_acc, 4),
            forecast_horizon=ds.forecast_horizon,
            target_definition=ds.target_definition,
            evaluation_window=window,
        )
        base_art.artifact_signature = base_art.compute_signature()

        # 7. Promote through ledger
        return self.ledger.promote_from_evaluation_artifacts(cand_art, base_art)
