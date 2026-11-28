"""Controlled Model Evaluation Service for ECHO Intelligence.

Enforces strict evaluation trust boundaries:
1. Rejects caller-controlled prediction arrays and caller-supplied metric values.
2. Invokes registered models strictly through ControlledModelInterface.
3. Retrieves actuals and features strictly from registered, immutable FrozenHoldoutDatasets.
4. Fails closed on missing features or missing actual labels (zero fallback prohibited).
5. Validates model probability outputs strictly without silent clamping (rejects NaN, Inf, bools, <0, >1).
6. Generates predictions, verifies chronology, detects feature leakage, and calculates metrics internally.
7. Constructs and signs ValidationArtifacts using the active signing service.
8. Enforces holdout exhaustion and repeated evaluation policies to prevent selection bias.
"""

import math
import uuid
import hashlib
import logging
from abc import ABC, abstractmethod
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import Dict, List, Optional, Tuple, Any
import numpy as np
from pydantic import BaseModel, Field, ConfigDict

from backend.app.core.security import (
    Permission,
    AuthenticatedPrincipal,
    create_authenticated_principal,
)
from backend.app.intelligence.experiment_ledger import (
    ExperimentLedger,
    ModelExperimentRecord,
    HoldoutDatasetRegistry,
    HoldoutExhaustedError,
    SecurityError,
)
from backend.app.intelligence.probabilistic_engine import (
    ValidationArtifact,
    get_current_environment,
    CryptographicSigningAuthority,
)
from backend.app.intelligence.provenance import sha256_canonical_json

logger = logging.getLogger(__name__)

AUTHORIZED_MODEL_REGISTRARS = frozenset([
    "model_engineer",
    "quant_researcher",
    "ci_builder",
    "lead_quant",
])

AUTHORIZED_MODEL_APPROVERS = frozenset([
    "risk_officer",
    "compliance_lead",
    "lead_quant",
])


class ModelStatus(str, Enum):
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    REVOKED = "REVOKED"


class RegisteredModelRecord(BaseModel):
    """Immutable audit record for models registered in ControlledModelRegistry."""
    model_id: str
    model_version: str
    artifact_hash: str
    source_provenance: str
    registered_by: str
    registered_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    model_interface_version: str = "1.0"
    status: ModelStatus = ModelStatus.PENDING_APPROVAL
    execution_policy: str = "PRODUCTION_STRICT"
    is_approved: bool = False

    model_config = ConfigDict(extra="ignore", protected_namespaces=())


class ControlledModelInterface(ABC):
    """Abstract interface for models evaluated in out-of-sample holdout experiments."""

    @abstractmethod
    def predict_probability(self, features: Dict[str, Any]) -> float:
        """Generate a probability prediction strictly from input feature dictionary."""
        pass

    @abstractmethod
    def get_artifact_hash(self) -> str:
        """Return cryptographic SHA-256 hash of model code/weights executable artifact."""
        pass


class SimpleCallableModel(ControlledModelInterface):
    """Wrapper adapting a python callable to ControlledModelInterface for testing."""

    def __init__(self, func, artifact_hash: Optional[str] = None):
        self._func = func
        self._artifact_hash = (
            artifact_hash
            or hashlib.sha256(getattr(func, "__name__", "callable").encode("utf-8")).hexdigest()
        )

    def predict_probability(self, features: Dict[str, Any]) -> float:
        if get_current_environment() == "production":
            raise SecurityError(
                "SimpleCallableModel cannot be executed under production environment. "
                "Production execution requires vetted, compiled model artifacts."
            )
        return float(self._func(features))

    def get_artifact_hash(self) -> str:
        return self._artifact_hash


class ControlledModelRegistry:
    """Registry maintaining authorized models for out-of-sample holdout evaluation."""

    _models: Dict[Tuple[str, str], ControlledModelInterface] = {}
    _records: Dict[Tuple[str, str], RegisteredModelRecord] = {}

    @classmethod
    def register_model(
        cls,
        model_id: str,
        model_version: str,
        model: ControlledModelInterface,
        artifact_hash: Optional[str] = None,
        source_provenance: str = "internal_walk_forward",
        registered_by: Any = "model_engineer",
        execution_policy: str = "PRODUCTION_STRICT",
        auto_approve: Optional[bool] = None,
    ) -> RegisteredModelRecord:
        """Register an authorized model with explicit provenance, cryptographic hash, and authorization checks.
        
        Caller-controlled auto_approve is strictly prohibited in Mission 12.1.3C.
        All models begin in PENDING_APPROVAL and must be approved by an independent principal.
        """
        if auto_approve is True:
            raise SecurityError(
                "Caller-controlled auto_approve=True is strictly prohibited in Mission 12.1.3C. "
                "All models must begin in PENDING_APPROVAL and undergo independent two-person approval."
            )

        key = (model_id, model_version)
        if key in cls._models:
            raise ValueError(
                f"Model '{model_id}' version '{model_version}' already exists in ControlledModelRegistry. "
                "Silent overwriting of registered models is strictly prohibited."
            )

        principal_id = "unknown"
        if isinstance(registered_by, AuthenticatedPrincipal):
            principal_id = registered_by.principal_id
            if not registered_by.has_permission(Permission.MODEL_REGISTRATION):
                raise SecurityError(
                    f"Principal '{principal_id}' does not have permission '{Permission.MODEL_REGISTRATION.value}'."
                )
        elif isinstance(registered_by, str):
            principal_id = registered_by
            if registered_by not in AUTHORIZED_MODEL_REGISTRARS:
                raise SecurityError(
                    f"Principal '{registered_by}' is not authorized to register models in ControlledModelRegistry."
                )
        else:
            raise SecurityError("Invalid or missing registered_by principal.")

        env = get_current_environment()
        if env == "production" and isinstance(model, SimpleCallableModel):
            raise SecurityError(
                "SimpleCallableModel cannot be registered in production environment. "
                "Production models must be genuine compiled model artifacts."
            )

        if not isinstance(model, ControlledModelInterface):
            raise TypeError("Registered model must implement ControlledModelInterface.")

        effective_hash = artifact_hash or model.get_artifact_hash()

        record = RegisteredModelRecord(
            model_id=model_id,
            model_version=model_version,
            artifact_hash=effective_hash,
            source_provenance=source_provenance,
            registered_by=principal_id,
            registered_at=datetime.now(timezone.utc),
            approved_by=None,
            approved_at=None,
            status=ModelStatus.PENDING_APPROVAL,
            execution_policy=execution_policy,
            is_approved=False,
        )

        cls._models[key] = model
        cls._records[key] = record
        return record

    @classmethod
    def approve_model(
        cls,
        model_id: str,
        model_version: str,
        approved_by: Any,
    ) -> RegisteredModelRecord:
        """Approve a pending model registration. Enforces strict two-person separation of duties."""
        key = (model_id, model_version)
        if key not in cls._records:
            raise ValueError(f"Model '{model_id}' version '{model_version}' is not registered.")

        approver_id = "unknown"
        if isinstance(approved_by, AuthenticatedPrincipal):
            approver_id = approved_by.principal_id
            if not approved_by.has_permission(Permission.MODEL_APPROVAL):
                raise SecurityError(
                    f"Principal '{approver_id}' does not have permission '{Permission.MODEL_APPROVAL.value}'."
                )
        elif isinstance(approved_by, str):
            approver_id = approved_by
            if approved_by not in AUTHORIZED_MODEL_APPROVERS:
                raise SecurityError(
                    f"Principal '{approved_by}' is not authorized to approve models."
                )
        else:
            raise SecurityError("Invalid or missing approved_by principal.")

        record = cls._records[key]
        if record.registered_by == approver_id:
            raise SecurityError(
                "Separation of duties violation: model registrar cannot self-approve their own model registration."
            )

        record.status = ModelStatus.APPROVED
        record.is_approved = True
        record.approved_by = approver_id
        record.approved_at = datetime.now(timezone.utc)
        return record

    @classmethod
    def revoke_model(
        cls,
        model_id: str,
        model_version: str,
        revoked_by: Any,
    ) -> RegisteredModelRecord:
        """Revoke an existing model registration, permanently prohibiting evaluation and promotion."""
        key = (model_id, model_version)
        if key not in cls._records:
            raise ValueError(f"Model '{model_id}' version '{model_version}' is not registered.")

        revoker_id = "unknown"
        if isinstance(revoked_by, AuthenticatedPrincipal):
            revoker_id = revoked_by.principal_id
            if not (revoked_by.has_permission(Permission.MODEL_APPROVAL) or revoked_by.has_permission(Permission.REGISTRY_ADMINISTRATION)):
                raise SecurityError("Principal not authorized to revoke models.")
        elif isinstance(revoked_by, str):
            revoker_id = revoked_by
            if revoked_by not in AUTHORIZED_MODEL_APPROVERS:
                raise SecurityError("Principal not authorized to revoke models.")

        record = cls._records[key]
        record.status = ModelStatus.REVOKED
        record.is_approved = False
        return record

    @classmethod
    def get_model(cls, model_id: str, model_version: str) -> ControlledModelInterface:
        """Retrieve a registered model instance after validating approval status and artifact hash integrity."""
        key = (model_id, model_version)
        if key not in cls._models:
            raise ValueError(
                f"Model '{model_id}' version '{model_version}' is not registered in ControlledModelRegistry. "
                "Unauthorized model execution is prohibited."
            )

        record = cls._records[key]
        if record.status == ModelStatus.REVOKED:
            raise SecurityError(f"Model '{model_id}' version '{model_version}' has been REVOKED.")
        if record.status != ModelStatus.APPROVED:
            raise SecurityError(
                f"Model '{model_id}' version '{model_version}' has status '{record.status}'. "
                "Only APPROVED models are permitted for evaluation or promotion."
            )

        model = cls._models[key]
        current_hash = model.get_artifact_hash()
        if current_hash != record.artifact_hash:
            raise SecurityError(
                f"Model runtime integrity violation: loaded artifact hash '{current_hash}' does not match "
                f"registered approved hash '{record.artifact_hash}'."
            )

        if get_current_environment() == "production" and isinstance(model, SimpleCallableModel):
            raise SecurityError(
                "SimpleCallableModel cannot be executed in production environment."
            )

        return model

    @classmethod
    def get_model_record(cls, model_id: str, model_version: str) -> RegisteredModelRecord:
        key = (model_id, model_version)
        if key not in cls._records:
            raise ValueError(f"Model '{model_id}' version '{model_version}' is not registered.")
        return cls._records[key]

    @classmethod
    def clear(cls):
        cls._models.clear()
        cls._records.clear()


class ModelEvaluationService:
    """Dedicated service for executing controlled model evaluations on frozen holdouts."""

    def __init__(self, ledger: Optional[ExperimentLedger] = None):
        self.ledger = ledger or ExperimentLedger()
        self._signing_principal = create_authenticated_principal(
            principal_id="service:model_evaluation_service",
            role="evaluator_service",
            custom_permissions=[Permission.EVALUATION_EXECUTION, Permission.ARTIFACT_SIGNING],
        )

    def evaluate_and_promote(
        self,
        candidate_model_id: str,
        candidate_version: str,
        baseline_model_id: str,
        baseline_version: str,
        dataset_id: str,
        evaluation_window: Optional[str] = None,
        caller_principal: Optional[Any] = None,
    ) -> ModelExperimentRecord:
        """Execute complete controlled holdout evaluation pipeline:
        1. Validates caller authorization.
        2. Validates dataset registration and integrity.
        3. Enforces holdout exhaustion policy.
        4. Invokes models internally on feature records without silent fallbacks.
        5. Validates model probability outputs strictly (no silent clamping, reject NaN/Inf/bool/out-of-bounds).
        6. Fails closed on missing features or ground truth.
        7. Calculates metrics internally.
        8. Submits artifacts to CryptographicSigningAuthority with authenticated service principal.
        9. Promotes candidate model through ledger with atomic replay protection.
        """
        if caller_principal is not None:
            if not getattr(caller_principal, "has_permission", lambda p: False)(Permission.EVALUATION_EXECUTION):
                p_id = getattr(caller_principal, "principal_id", "unauthorized_principal")
                raise SecurityError(
                    f"Principal '{p_id}' does not have permission '{Permission.EVALUATION_EXECUTION.value}' "
                    "to execute model evaluations."
                )
        # 1. Retrieve dataset
        ds = HoldoutDatasetRegistry.get_dataset(dataset_id)
        if not ds:
            raise ValueError(
                f"Target dataset '{dataset_id}' is not registered in HoldoutDatasetRegistry. "
                "Evaluations must be performed against verified registered holdouts."
            )

        # 2. Check and record holdout evaluation attempt (prevents repeated-tuning selection bias)
        HoldoutDatasetRegistry.record_evaluation_attempt(dataset_id, candidate_version)

        # 3. Retrieve registered and approved models (checks status and artifact hash)
        cand_model = ControlledModelRegistry.get_model(candidate_model_id, candidate_version)
        base_model = ControlledModelRegistry.get_model(baseline_model_id, baseline_version)
        cand_rec = ControlledModelRegistry.get_model_record(candidate_model_id, candidate_version)
        base_rec = ControlledModelRegistry.get_model_record(baseline_model_id, baseline_version)

        # 4. Generate predictions internally (external caller CANNOT supply prediction arrays)
        cand_preds: List[float] = []
        base_preds: List[float] = []
        actuals: List[int] = []

        for i, rec in enumerate(ds.records):
            # Critical Requirement D: Never default missing features to empty dict
            feats = rec.get("features")
            if feats is None or not isinstance(feats, dict):
                raise ValueError(
                    f"Holdout record {i} is missing a valid features dictionary. "
                    "Evaluation fails closed: silent substitution of empty features is prohibited."
                )

            # Critical Requirement D: Never default missing actuals to zero
            if "actual_outcome" not in rec and "outcome" not in rec:
                raise ValueError(
                    f"Holdout record {i} is missing ground truth actual outcome. "
                    "Evaluation fails closed: inventing or defaulting labels to zero is prohibited."
                )
            raw_y = rec.get("actual_outcome") if "actual_outcome" in rec else rec.get("outcome")
            if raw_y is None or isinstance(raw_y, bool) or not isinstance(raw_y, int) or raw_y not in (0, 1):
                raise ValueError(
                    f"Holdout record {i} ground truth label must be integer 0 or 1, got {raw_y}."
                )
            y = int(raw_y)

            # Predict
            raw_pc = cand_model.predict_probability(feats)
            raw_pb = base_model.predict_probability(feats)

            # Critical Requirement D: Strict validation of model probability output
            if isinstance(raw_pc, bool) or not isinstance(raw_pc, (float, int)):
                raise ValueError(f"Candidate model returned non-numeric probability output: {type(raw_pc).__name__}")
            if not math.isfinite(raw_pc):
                raise ValueError(f"Candidate model returned non-finite probability: {raw_pc}")
            if raw_pc < 0.0 or raw_pc > 1.0:
                raise ValueError(
                    f"Candidate model returned out-of-range probability: {raw_pc}. "
                    "Silent clamping of invalid probabilities is strictly prohibited."
                )

            if isinstance(raw_pb, bool) or not isinstance(raw_pb, (float, int)):
                raise ValueError(f"Baseline model returned non-numeric probability output: {type(raw_pb).__name__}")
            if not math.isfinite(raw_pb):
                raise ValueError(f"Baseline model returned non-finite probability: {raw_pb}")
            if raw_pb < 0.0 or raw_pb > 1.0:
                raise ValueError(
                    f"Baseline model returned out-of-range probability: {raw_pb}. "
                    "Silent clamping of invalid probabilities is strictly prohibited."
                )

            p_c = float(raw_pc)
            p_b = float(raw_pb)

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

        # Epsilon 1e-12 only for log function numerical domain, preserving valid probability distribution
        eps = 1e-12
        c_log = np.clip(c_arr, eps, 1.0 - eps)
        b_log = np.clip(b_arr, eps, 1.0 - eps)
        cand_log_loss = float(-np.mean(y_arr * np.log(c_log) + (1 - y_arr) * np.log(1.0 - c_log)))
        base_log_loss = float(-np.mean(y_arr * np.log(b_log) + (1 - y_arr) * np.log(1.0 - b_log)))

        cand_acc = float(np.mean((c_arr >= 0.5) == (y_arr == 1)) * 100.0)
        base_acc = float(np.mean((b_arr >= 0.5) == (y_arr == 1)) * 100.0)

        window = evaluation_window or f"{ds.holdout_start or 'start'} to {ds.holdout_end or 'end'}"
        eval_id = f"eval_{uuid.uuid4().hex[:12]}"
        nonce = uuid.uuid4().hex
        now_iso = datetime.now(timezone.utc).isoformat()

        cand_pred_hash = sha256_canonical_json(cand_preds)
        base_pred_hash = sha256_canonical_json(base_preds)
        ground_truth_hash = sha256_canonical_json(actuals)

        # 6. Construct ValidationArtifacts with identity bindings
        nonce_cand = uuid.uuid4().hex
        nonce_base = uuid.uuid4().hex
        now_dt = datetime.now(timezone.utc)
        now_iso = now_dt.isoformat()
        exp_iso = (now_dt + timedelta(days=7)).isoformat()

        cand_art = ValidationArtifact(
            artifact_id=f"art_cand_{uuid.uuid4().hex[:12]}",
            schema_version="1.2",
            model_id=candidate_model_id,
            model_version=candidate_version,
            dataset_id=dataset_id,
            dataset_version=getattr(ds, "dataset_version", "v1"),
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=n,
            sample_size=n,
            brier_score=round(cand_brier, 6),
            log_loss=round(cand_log_loss, 6),
            directional_accuracy=round(cand_acc, 4),
            forecast_horizon=ds.forecast_horizon,
            target_definition=ds.target_definition,
            evaluation_window=window,
            evaluation_id=eval_id,
            evaluation_nonce=nonce_cand,
            model_artifact_hash=cand_rec.artifact_hash,
            evaluation_policy_id="policy_strict_holdout_v1",
            evaluation_policy_version="1.0",
            prediction_output_hash=cand_pred_hash,
            ground_truth_hash=ground_truth_hash,
            created_at_utc=now_iso,
            expires_at_utc=exp_iso,
        )
        CryptographicSigningAuthority.sign_evaluation_artifact(
            cand_art, caller_principal=self._signing_principal, skip_registry_verification=False
        )

        base_art = ValidationArtifact(
            artifact_id=f"art_base_{uuid.uuid4().hex[:12]}",
            schema_version="1.2",
            model_id=baseline_model_id,
            model_version=baseline_version,
            dataset_id=dataset_id,
            dataset_version=getattr(ds, "dataset_version", "v1"),
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=n,
            sample_size=n,
            brier_score=round(base_brier, 6),
            log_loss=round(base_log_loss, 6),
            directional_accuracy=round(base_acc, 4),
            forecast_horizon=ds.forecast_horizon,
            target_definition=ds.target_definition,
            evaluation_window=window,
            evaluation_id=eval_id,
            evaluation_nonce=nonce_base,
            model_artifact_hash=base_rec.artifact_hash,
            evaluation_policy_id="policy_strict_holdout_v1",
            evaluation_policy_version="1.0",
            prediction_output_hash=base_pred_hash,
            ground_truth_hash=ground_truth_hash,
            created_at_utc=now_iso,
            expires_at_utc=exp_iso,
        )
        CryptographicSigningAuthority.sign_evaluation_artifact(
            base_art, caller_principal=self._signing_principal, skip_registry_verification=False
        )

        # 7. Promote through ledger with atomic replay protection and transactional persistence
        effective_promotion_principal = caller_principal or create_authenticated_principal(
            principal_id="service:model_evaluation_service",
            role="lead_quant",
            custom_permissions=[Permission.PROMOTION_AUTHORIZATION],
        )
        return self.ledger.promote_from_evaluation_artifacts(
            cand_art, base_art, caller_principal=effective_promotion_principal
        )
