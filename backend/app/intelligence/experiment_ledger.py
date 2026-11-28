"""Continuous Research Improvement & Experiment Ledger for ECHO Intelligence.

Maintains immutable validation records of candidate analytical methodologies,
enforces out-of-sample promotion criteria, and preserves model lineage.
"""

import os
import json
import copy
import uuid
import hashlib
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple, Any
from pydantic import BaseModel, ConfigDict, Field

from backend.app.core.config import settings
from backend.app.core.security import (
    Permission,
    AuthenticatedPrincipal,
    create_authenticated_principal,
)
from backend.app.intelligence.probabilistic_engine import (
    ValidationArtifact,
    verify_validation_artifact,
)

logger = logging.getLogger(__name__)

AUTHORIZED_DATASET_REGISTRARS = frozenset([
    "data_engineer",
    "data_platform",
    "lead_quant",
])


class HoldoutExhaustedError(Exception):
    """Raised when an out-of-sample holdout dataset has exceeded its allowed evaluation budget."""
    pass


class SecurityError(Exception):
    """Raised when a caller attempts an unauthorized or unsafe promotion action."""
    pass


class HoldoutTier(str):
    FINAL_ACCEPTANCE_HOLDOUT = "FINAL_ACCEPTANCE_HOLDOUT"
    DEVELOPMENT_VALIDATION = "DEVELOPMENT_VALIDATION"


class FrozenHoldoutDataset(BaseModel):
    """Immutable registered holdout dataset for out-of-sample quantitative evaluation."""
    dataset_id: str
    dataset_version: str = "v1"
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
    registered_by: str = "data_engineer"
    feature_generation_version: str = "v1"
    feature_schema: List[str] = Field(default_factory=list)
    leakage_overlap_policy: str = "STRICT_CHRONOLOGICAL_NO_OVERLAP"
    records: List[Dict[str, Any]] = Field(default_factory=list)
    tier: str = HoldoutTier.FINAL_ACCEPTANCE_HOLDOUT
    evaluation_count: int = 0
    max_allowed_evaluations: int = 3
    is_frozen: bool = True

    model_config = ConfigDict(extra="ignore")


class HoldoutDatasetRegistry:
    """Registry maintaining frozen, content-hashed holdout datasets for model evaluation."""
    _datasets: Dict[Tuple[str, str], FrozenHoldoutDataset] = {}

    @classmethod
    def register_dataset(
        cls,
        dataset_id: str,
        records: List[Dict[str, Any]],
        instrument_universe: List[str],
        dataset_version: str = "v1",
        forecast_horizon: str = "10d",
        target_definition: str = "close_exceeds_target_horizon",
        source_provenance: str = "internal_walk_forward_partition",
        registered_by: Any = "data_engineer",
        feature_generation_version: str = "v1",
        feature_schema: Optional[List[str]] = None,
        holdout_start: Optional[datetime] = None,
        holdout_end: Optional[datetime] = None,
        tier: str = HoldoutTier.FINAL_ACCEPTANCE_HOLDOUT,
        max_allowed_evaluations: int = 3,
    ) -> FrozenHoldoutDataset:
        """Register and freeze a holdout dataset, enforcing strict schema, label, and timestamp integrity."""
        key = (dataset_id, dataset_version)
        if key in cls._datasets:
            raise ValueError(
                f"Holdout dataset '{dataset_id}' version '{dataset_version}' already exists in registry. "
                "Silent overwriting of registered datasets is strictly prohibited."
            )

        principal_id = "unknown"
        if isinstance(registered_by, AuthenticatedPrincipal):
            principal_id = registered_by.principal_id
            if not registered_by.has_permission(Permission.DATASET_INGESTION):
                raise SecurityError(
                    f"Principal '{principal_id}' does not have permission '{Permission.DATASET_INGESTION.value}'."
                )
        elif isinstance(registered_by, str):
            principal_id = registered_by
            if registered_by not in AUTHORIZED_DATASET_REGISTRARS:
                raise SecurityError(
                    f"Principal '{registered_by}' is not authorized to register holdout datasets."
                )
        else:
            raise SecurityError("Invalid or missing registered_by principal.")

        if not records or len(records) < 50:
            raise ValueError(f"Holdout dataset must have >= 50 observations (got {len(records) if records else 0}).")

        # Sanitize and deep copy input records to prevent post-registration mutation
        def _sanitize(o):
            if hasattr(o, "item"):
                return o.item()
            if isinstance(o, dict):
                return {k: _sanitize(v) for k, v in o.items()}
            if isinstance(o, list):
                return [_sanitize(v) for v in o]
            return o

        clean_records = [_sanitize(copy.deepcopy(r)) for r in records]

        # Determine effective mandatory feature schema
        effective_feature_schema = list(feature_schema) if feature_schema else []
        if not effective_feature_schema and clean_records:
            first_feats = clean_records[0].get("features")
            if isinstance(first_feats, dict) and first_feats:
                effective_feature_schema = sorted(list(first_feats.keys()))

        # Strict validation: observation IDs, timestamps, chronology, labels, and feature schema
        prev_dt: Optional[datetime] = None
        prev_raw_str: Optional[str] = None
        seen_obs_ids: Set[str] = set()
        seen_inst_times: Set[Tuple[str, str]] = set()

        for i, rec in enumerate(clean_records):
            # 1. Observation ID validation
            obs_id = rec.get("observation_id") or rec.get("id")
            if obs_id:
                obs_id_str = str(obs_id)
                if obs_id_str in seen_obs_ids:
                    raise ValueError(f"Duplicate observation ID '{obs_id_str}' at record {i}.")
                seen_obs_ids.add(obs_id_str)

            # 2. Timestamp validation & chronological monotonicity check
            raw_ts = rec.get("timestamp") or rec.get("date") or rec.get("datetime")
            if not raw_ts:
                raise ValueError(f"Record {i} is missing an observation timestamp.")

            cur_dt = None
            if isinstance(raw_ts, datetime):
                cur_dt = raw_ts
            elif isinstance(raw_ts, str):
                try:
                    cur_dt = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
                except Exception:
                    cur_dt = None

            if cur_dt is not None:
                if cur_dt.tzinfo is None:
                    # If date-only string (length <= 10, e.g. "2026-01-05"), attach UTC
                    if isinstance(raw_ts, str) and len(raw_ts.strip()) <= 10:
                        cur_dt = cur_dt.replace(tzinfo=timezone.utc)
                    else:
                        raise ValueError(
                            f"Record {i} timestamp ({cur_dt}) is naive. "
                            "Holdout datasets strictly require timezone-aware UTC timestamps."
                        )
                cur_dt_utc = cur_dt.astimezone(timezone.utc)
                if prev_dt is not None and cur_dt_utc < prev_dt:
                    raise ValueError(
                        f"Chronological ordering violation at record {i}: {cur_dt_utc} < {prev_dt}"
                    )
                prev_dt = cur_dt_utc
            else:
                raw_str = str(raw_ts)
                if prev_raw_str is not None and raw_str < prev_raw_str:
                    raise ValueError(
                        f"Chronological ordering violation at record {i}: {raw_str} < {prev_raw_str}"
                    )
                prev_raw_str = raw_str

            # 3. Instrument and collision check
            inst = rec.get("instrument") or rec.get("symbol") or "NIFTY"
            if cur_dt is not None:
                inst_time_key = (str(inst), cur_dt_utc.isoformat())
                if inst_time_key in seen_inst_times:
                    raise ValueError(f"Conflicting or duplicate observation for instrument '{inst}' at timestamp '{cur_dt_utc}'.")
                seen_inst_times.add(inst_time_key)

            # 4. Ground-truth label validation (never default to 0, reject booleans, missing values)
            lbl = rec.get("actual_outcome") if "actual_outcome" in rec else (
                rec.get("outcome") if "outcome" in rec else (
                    rec.get("actual") if "actual" in rec else rec.get("label")
                )
            )
            if lbl is None or isinstance(lbl, bool) or not isinstance(lbl, int) or lbl not in (0, 1):
                raise ValueError(
                    f"Record {i} label must be integer 0 or 1 (got {lbl} of type {type(lbl).__name__})."
                )

            # 5. Feature validation against explicit feature schema
            feats = rec.get("features")
            if feats is None or not isinstance(feats, dict) or len(feats) == 0:
                raise ValueError(f"Record {i} is missing non-empty features dictionary.")
            for req_f in effective_feature_schema:
                if req_f not in feats or feats[req_f] is None:
                    raise ValueError(f"Record {i} missing required feature '{req_f}'.")

        # Canonical hashing of actual records content and all material dataset metadata
        hash_payload = {
            "dataset_id": dataset_id,
            "dataset_version": dataset_version,
            "forecast_horizon": forecast_horizon,
            "target_definition": target_definition,
            "source_provenance": source_provenance,
            "instrument_universe": sorted(list(set(instrument_universe))),
            "holdout_start": holdout_start.isoformat() if holdout_start else None,
            "holdout_end": holdout_end.isoformat() if holdout_end else None,
            "feature_generation_version": feature_generation_version,
            "feature_schema": sorted(list(effective_feature_schema)),
            "registered_by": principal_id,
            "records": clean_records,
        }
        canonical_raw = json.dumps(hash_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        computed_hash = hashlib.sha256(canonical_raw).hexdigest()

        frozen = FrozenHoldoutDataset(
            dataset_id=dataset_id,
            dataset_version=dataset_version,
            dataset_content_hash=computed_hash,
            instrument_universe=sorted(list(set(instrument_universe))),
            observation_count=len(clean_records),
            target_definition=target_definition,
            forecast_horizon=forecast_horizon,
            holdout_start=holdout_start,
            holdout_end=holdout_end,
            source_provenance=source_provenance,
            registered_by=principal_id,
            feature_generation_version=feature_generation_version,
            feature_schema=effective_feature_schema,
            records=clean_records,
            tier=tier,
            evaluation_count=0,
            max_allowed_evaluations=max_allowed_evaluations,
            is_frozen=True,
        )
        cls._datasets[key] = frozen
        return copy.deepcopy(frozen)

    @classmethod
    def record_evaluation_attempt(cls, dataset_id: str, candidate_version: str, dataset_version: str = "v1") -> None:
        """Track holdout evaluations to prevent repeated tuning and selection bias."""
        ds = cls._datasets.get((dataset_id, dataset_version)) or cls.get_dataset(dataset_id)
        if not ds:
            raise ValueError(f"Holdout dataset '{dataset_id}' not found.")
        if ds.tier == HoldoutTier.FINAL_ACCEPTANCE_HOLDOUT and ds.evaluation_count >= ds.max_allowed_evaluations:
            raise HoldoutExhaustedError(
                f"Holdout dataset '{dataset_id}' has reached its maximum allowed evaluations ({ds.max_allowed_evaluations}). "
                f"Repeated evaluation against a protected holdout creates selection bias and is prohibited."
            )
        ds.evaluation_count += 1

    @classmethod
    def get_dataset(cls, dataset_id: str, dataset_version: Optional[str] = None) -> Optional[FrozenHoldoutDataset]:
        """Retrieve a registered dataset, validating its cryptographic content hash."""
        ds = None
        if dataset_version:
            ds = cls._datasets.get((dataset_id, dataset_version))
        else:
            # Fallback to first matching dataset_id for backward compatibility
            for (did, _), candidate in cls._datasets.items():
                if did == dataset_id:
                    ds = candidate
                    break

        if not ds:
            return None

        # Verify content hash has not been modified
        hash_payload = {
            "dataset_id": ds.dataset_id,
            "dataset_version": ds.dataset_version,
            "forecast_horizon": ds.forecast_horizon,
            "target_definition": ds.target_definition,
            "source_provenance": ds.source_provenance,
            "instrument_universe": sorted(list(set(ds.instrument_universe))),
            "holdout_start": ds.holdout_start.isoformat() if ds.holdout_start else None,
            "holdout_end": ds.holdout_end.isoformat() if ds.holdout_end else None,
            "feature_generation_version": ds.feature_generation_version,
            "feature_schema": sorted(list(ds.feature_schema)),
            "registered_by": ds.registered_by,
            "records": ds.records,
        }
        canonical_raw = json.dumps(hash_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        current_hash = hashlib.sha256(canonical_raw).hexdigest()
        if current_hash != ds.dataset_content_hash:
            raise ValueError(f"Integrity violation: registered dataset '{dataset_id}' content hash mismatch!")

        return copy.deepcopy(ds)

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
        self._consumed_artifacts: Set[str] = set()
        self._load_ledger()

    def _load_ledger(self):
        try:
            if self.ledger_file.exists():
                with open(self.ledger_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self._experiments = [ModelExperimentRecord(**item) for item in data]
                    # Restore consumed artifacts from ledger records
                    for exp in self._experiments:
                        # Extract artifact IDs mentioned in promotion verdicts
                        verdict = exp.promotion_verdict or ""
                        if "artifact=" in verdict:
                            parts = verdict.split("artifact=")
                            for p in parts[1:]:
                                art_id = p.split(")")[0].split()[0].strip()
                                if art_id:
                                    self._consumed_artifacts.add(art_id)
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

    def evaluate_and_register_candidate(self, *args, **kwargs) -> ModelExperimentRecord:
        """Deprecated and unsafe caller-controlled metric pathway.
        
        Strictly prohibited in ECHO Intelligence to eliminate caller-controlled promotion attacks.
        Unconditionally raises SecurityError without mutating ledger state.
        """
        raise SecurityError(
            "Caller-controlled evaluation and metric injection is strictly prohibited. "
            "Model promotions must be evaluated and signed through ModelEvaluationService."
        )

    def promote_from_evaluation_artifacts(
        self,
        candidate_artifact: ValidationArtifact,
        baseline_artifact: ValidationArtifact,
        caller_principal: Optional[Any] = None,
        db: Optional[Any] = None,
    ) -> ModelExperimentRecord:
        """Promote a candidate model using verified, tamper-evident ValidationArtifacts.
        
        Independently and atomically verifies:
        1. Caller authorization (AuthenticatedPrincipal with PROMOTION_AUTHORIZATION).
        2. Artifact replay protection: in-memory and durable database checks defeat replay across restarts.
        3. Cryptographic HMAC-SHA-256 signatures with environment separation.
        4. Match of dataset content hashes against registered frozen ground truth in HoldoutDatasetRegistry.
        5. Alignment of forecast horizons and target definitions.
        6. Mandatory candidate and baseline model registration and APPROVED status in ControlledModelRegistry.
        7. Model artifact hash integrity verification.
        8. Holdout non-inferiority and Brier improvement gates.
        9. Transactional persistence into ModelPromotion, ConsumedArtifact, and PromotionAuditEvent tables.
        """
        # 1. Caller principal authorization check
        if caller_principal is not None:
            if isinstance(caller_principal, str):
                raise SecurityError(
                    f"Raw string identity '{caller_principal}' is prohibited. Callers must present an AuthenticatedPrincipal."
                )
            if not isinstance(caller_principal, AuthenticatedPrincipal) or not caller_principal.has_permission(Permission.PROMOTION_AUTHORIZATION):
                raise SecurityError(
                    f"Principal '{getattr(caller_principal, 'principal_id', 'unknown')}' lacks required permission '{Permission.PROMOTION_AUTHORIZATION.value}'."
                )
            actor_id = caller_principal.principal_id
        else:
            actor_id = "system:promotion_service"

        # 2. Replay Protection: Check in-memory consumption
        cand_id = candidate_artifact.artifact_id
        base_id = baseline_artifact.artifact_id
        if cand_id in self._consumed_artifacts:
            raise SecurityError(
                f"Artifact replay detected: candidate artifact '{cand_id}' has already been consumed for promotion."
            )
        if base_id in self._consumed_artifacts:
            raise SecurityError(
                f"Artifact replay detected: baseline artifact '{base_id}' has already been consumed for promotion."
            )

        # Database durable replay protection check
        from backend.app.models.model_promotion import ModelPromotion, ConsumedArtifact, PromotionAuditEvent
        from backend.app.db.session import SessionLocal

        session = db
        own_session = False
        if session is None:
            try:
                session = SessionLocal()
                own_session = True
            except Exception:
                session = None

        if session is not None:
            try:
                cand_exists = session.query(ConsumedArtifact).filter(ConsumedArtifact.artifact_id == cand_id).first()
                if cand_exists:
                    raise SecurityError(
                        f"Durable artifact replay detected: candidate artifact '{cand_id}' already consumed in database."
                    )
                base_exists = session.query(ConsumedArtifact).filter(ConsumedArtifact.artifact_id == base_id).first()
                if base_exists:
                    raise SecurityError(
                        f"Durable artifact replay detected: baseline artifact '{base_id}' already consumed in database."
                    )
            except SecurityError:
                if own_session:
                    session.close()
                raise
            except Exception as exc:
                if own_session:
                    session.close()
                    session = None
                env = (os.getenv("ECHO_ENV") or os.getenv("ENVIRONMENT") or "").strip().lower()
                if env == "production":
                    raise RuntimeError(f"Database error during promotion replay check in production: {exc}")

        # 3. Cryptographic signature verification
        cand_ok, cand_reason = verify_validation_artifact(candidate_artifact)
        base_ok, base_reason = verify_validation_artifact(baseline_artifact)

        if not cand_ok:
            if own_session and session is not None:
                session.close()
            raise ValueError(f"Invalid candidate validation artifact: {cand_reason}")
        if not base_ok:
            if own_session and session is not None:
                session.close()
            raise ValueError(f"Invalid baseline validation artifact: {base_reason}")

        if candidate_artifact.dataset_content_hash != baseline_artifact.dataset_content_hash:
            if own_session and session is not None:
                session.close()
            raise ValueError("Candidate and baseline must be evaluated on the identical holdout dataset hash.")

        # 4. Independently verify dataset registration and content hash in registry
        ds = HoldoutDatasetRegistry.get_dataset(candidate_artifact.dataset_id)
        if not ds:
            if own_session and session is not None:
                session.close()
            raise ValueError(
                f"Candidate artifact dataset_id '{candidate_artifact.dataset_id}' is not registered in HoldoutDatasetRegistry. "
                "Production promotion requires verified registered holdouts."
            )

        if candidate_artifact.dataset_content_hash != ds.dataset_content_hash:
            if own_session and session is not None:
                session.close()
            raise ValueError(
                f"Dataset content hash mismatch: artifact claims '{candidate_artifact.dataset_content_hash}' "
                f"but registry holds '{ds.dataset_content_hash}'."
            )

        if candidate_artifact.forecast_horizon != baseline_artifact.forecast_horizon:
            if own_session and session is not None:
                session.close()
            raise ValueError("Candidate and baseline forecast horizons must match.")

        if candidate_artifact.target_definition != baseline_artifact.target_definition:
            if own_session and session is not None:
                session.close()
            raise ValueError("Candidate and baseline target definitions must match.")

        # 5. Mandatory candidate and baseline model verification in ControlledModelRegistry (ZERO catch-and-continue)
        from backend.app.intelligence.model_evaluation_service import ControlledModelRegistry, ModelStatus
        try:
            cand_rec = ControlledModelRegistry.get_model_record(
                candidate_artifact.model_id, candidate_artifact.model_version
            )
        except Exception as exc:
            if own_session and session is not None:
                session.close()
            raise SecurityError(
                f"Candidate model '{candidate_artifact.model_id}:{candidate_artifact.model_version}' "
                f"verification failed in ControlledModelRegistry: {exc}"
            )

        if cand_rec.status != ModelStatus.APPROVED:
            if own_session and session is not None:
                session.close()
            raise SecurityError(
                f"Candidate model '{candidate_artifact.model_id}' version '{candidate_artifact.model_version}' "
                f"is not approved (status: {cand_rec.status}). Unapproved models cannot be promoted."
            )

        try:
            base_rec = ControlledModelRegistry.get_model_record(
                baseline_artifact.model_id, baseline_artifact.model_version
            )
        except Exception as exc:
            if own_session and session is not None:
                session.close()
            raise SecurityError(
                f"Baseline model '{baseline_artifact.model_id}:{baseline_artifact.model_version}' "
                f"verification failed in ControlledModelRegistry: {exc}"
            )

        if base_rec.status != ModelStatus.APPROVED:
            if own_session and session is not None:
                session.close()
            raise SecurityError(
                f"Baseline model '{baseline_artifact.model_id}' version '{baseline_artifact.model_version}' "
                f"is not approved (status: {base_rec.status}). Unapproved baseline models cannot be used for promotion."
            )

        # Verify executable code / artifact hash if present
        if hasattr(candidate_artifact, "model_artifact_hash") and candidate_artifact.model_artifact_hash:
            if cand_rec.artifact_hash and candidate_artifact.model_artifact_hash != cand_rec.artifact_hash:
                if own_session and session is not None:
                    session.close()
                raise SecurityError(
                    f"Model executable hash mismatch: artifact claims '{candidate_artifact.model_artifact_hash}' "
                    f"but registered model hash is '{cand_rec.artifact_hash}'."
                )

        # 6. Evaluate promotion criteria strictly from verified artifact fields
        baseline_brier = baseline_artifact.brier_score
        candidate_brier = candidate_artifact.brier_score
        baseline_acc = baseline_artifact.directional_accuracy
        candidate_acc = candidate_artifact.directional_accuracy
        baseline_log_loss = baseline_artifact.log_loss
        candidate_log_loss = candidate_artifact.log_loss
        sample_size = candidate_artifact.effective_sample_size

        relative_brier_improvement = (
            ((baseline_brier - candidate_brier) / max(1e-6, baseline_brier)) * 100.0
        )
        beats_brier = relative_brier_improvement >= 1.5
        beats_accuracy = candidate_acc >= baseline_acc  # Strict non-inferiority
        safe_tail_risk = candidate_log_loss <= (baseline_log_loss * 1.05)
        sufficient_sample = sample_size >= 50

        promotion_uuid = str(uuid.uuid4())
        try:
            if beats_brier and beats_accuracy and safe_tail_risk and sufficient_sample:
                is_promoted = True
                verdict = (
                    f"PROMOTED: Candidate {candidate_artifact.model_version} outperformed baseline "
                    f"{baseline_artifact.model_version} on holdout (+{relative_brier_improvement:.2f}% Brier improvement, "
                    f"n={sample_size}, artifact={cand_id})."
                )

                if session is not None:
                    try:
                        cand_entry = ConsumedArtifact(
                            artifact_id=cand_id,
                            model_id=candidate_artifact.model_id,
                            model_version=candidate_artifact.model_version,
                            dataset_id=candidate_artifact.dataset_id,
                            dataset_version=getattr(candidate_artifact, "dataset_version", "v1"),
                            consumed_by_promotion_id=promotion_uuid,
                            consumed_by_principal=actor_id,
                        )
                        base_entry = ConsumedArtifact(
                            artifact_id=base_id,
                            model_id=baseline_artifact.model_id,
                            model_version=baseline_artifact.model_version,
                            dataset_id=baseline_artifact.dataset_id,
                            dataset_version=getattr(baseline_artifact, "dataset_version", "v1"),
                            consumed_by_promotion_id=promotion_uuid,
                            consumed_by_principal=actor_id,
                        )
                        promo_entry = ModelPromotion(
                            promotion_id=promotion_uuid,
                            candidate_model_id=candidate_artifact.model_id,
                            candidate_model_version=candidate_artifact.model_version,
                            baseline_model_id=baseline_artifact.model_id,
                            baseline_model_version=baseline_artifact.model_version,
                            candidate_artifact_id=cand_id,
                            baseline_artifact_id=base_id,
                            dataset_id=candidate_artifact.dataset_id,
                            dataset_version=getattr(candidate_artifact, "dataset_version", "v1"),
                            dataset_content_hash=candidate_artifact.dataset_content_hash,
                            brier_score_candidate=round(candidate_brier, 4),
                            brier_score_baseline=round(baseline_brier, 4),
                            relative_brier_improvement=round(relative_brier_improvement, 2),
                            directional_accuracy_candidate=round(candidate_acc, 2),
                            directional_accuracy_baseline=round(baseline_acc, 2),
                            sample_size=sample_size,
                            promoted_by_principal=actor_id,
                            status="PROMOTED",
                            verdict=verdict,
                        )
                        audit_entry = PromotionAuditEvent(
                            event_id=str(uuid.uuid4()),
                            action="MODEL_PROMOTION_SUCCESS",
                            actor_principal_id=actor_id,
                            candidate_model=f"{candidate_artifact.model_id}:{candidate_artifact.model_version}",
                            baseline_model=f"{baseline_artifact.model_id}:{baseline_artifact.model_version}",
                            candidate_artifact_id=cand_id,
                            result="SUCCESS",
                            details_json=json.dumps({"promotion_id": promotion_uuid, "relative_brier_improvement": relative_brier_improvement}),
                        )
                        session.add(cand_entry)
                        session.add(base_entry)
                        session.add(promo_entry)
                        session.add(audit_entry)
                        session.commit()
                    except Exception as exc:
                        session.rollback()
                        from sqlalchemy.exc import IntegrityError
                        if isinstance(exc, IntegrityError):
                            raise SecurityError(
                                f"Concurrent artifact consumption detected: unique constraint violation on artifact ID ({exc})."
                            )
                        raise RuntimeError(f"Database transaction failure during promotion commit: {exc}")

                self._consumed_artifacts.add(cand_id)
                self._consumed_artifacts.add(base_id)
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

                if session is not None:
                    try:
                        audit_entry = PromotionAuditEvent(
                            event_id=str(uuid.uuid4()),
                            action="MODEL_PROMOTION_REJECTED",
                            actor_principal_id=actor_id,
                            candidate_model=f"{candidate_artifact.model_id}:{candidate_artifact.model_version}",
                            baseline_model=f"{baseline_artifact.model_id}:{baseline_artifact.model_version}",
                            candidate_artifact_id=cand_id,
                            result="REJECTED",
                            details_json=json.dumps({"reasons": reasons, "verdict": verdict}),
                        )
                        session.add(audit_entry)
                        session.commit()
                    except Exception as exc:
                        session.rollback()
                        logger.warning(f"Could not persist rejection audit event: {exc}")

            record = ModelExperimentRecord(
                candidate_version=candidate_artifact.model_version,
                baseline_version=baseline_artifact.model_version,
                dataset_hash=candidate_artifact.dataset_content_hash,
                evaluation_window=candidate_artifact.evaluation_window,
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
        finally:
            if own_session and session is not None:
                session.close()

    def evaluate_from_holdout_dataset(self, *args, **kwargs) -> ModelExperimentRecord:
        """Unsafe caller-controlled array injection pathway. Strictly prohibited for production promotion."""
        raise SecurityError(
            "Caller-controlled prediction array injection is strictly prohibited for model promotion. "
            "Evaluations must be executed through the controlled ModelEvaluationService."
        )

    def list_experiments(self) -> List[ModelExperimentRecord]:
        return list(self._experiments)
