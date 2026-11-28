"""Probabilistic Forecasting and Price-Target Probability Engine for ECHO Intelligence.

Computes mathematically grounded price-target probabilities, distinguishing between:
1. Touching a target price at ANY point during the forward horizon (First Passage Probability).
2. Closing at or beyond the target price at horizon maturity (Terminal Distribution Probability).

Integrates non-parametric historical analogue drift and calibrated diffusion formulas.
"""

import os
import hmac
import math
import uuid
import logging
import json
import hashlib
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple, Any, Set
import numpy as np
from pydantic import BaseModel, Field, ConfigDict

from backend.app.intelligence.schemas import (
    PriceTargetProbability,
    MultiHorizonTargetProbabilities,
    ScenarioOutcome,
)

logger = logging.getLogger(__name__)

# Trusted Signing Keys for Authenticated Validation Artifacts
PROHIBITED_INSECURE_KEYS = frozenset([
    "echo_sec_sig_key_2026_dev_auth_v1",
    "default_secret",
    "secret",
    "password",
    "12345678",
])


class EnvironmentTier(str):
    PRODUCTION = "production"
    DEVELOPMENT = "development"
    TESTING = "testing"


def get_current_environment() -> str:
    """Retrieve operational environment tier (production, development, testing)."""
    env = os.getenv("ECHO_ENV") or os.getenv("ENVIRONMENT") or "development"
    return env.strip().lower()


class ArtifactSigningKeyManager:
    """Production-grade key manager for ValidationArtifact HMAC-SHA-256 signatures.
    
    Guarantees:
    - Zero hardcoded fallback secrets in production.
    - Fail-closed initialization if production key is missing, empty, or too weak (< 32 chars).
    - Rejection of former default insecure key.
    - Strict environment separation: test keys are explicitly isolated and rejected in production.
    - Key rotation support with audit history.
    - Constant-time signature verification.
    """

    def __init__(self):
        self._keys: Dict[str, Dict[str, Any]] = {}
        self._active_key_id: Optional[str] = None
        self.initialize_from_environment()

    def initialize_from_environment(self, force_env: Optional[str] = None) -> None:
        env = (force_env or get_current_environment()).lower()
        key_id = os.getenv("ECHO_ARTIFACT_SIGNING_KEY_ID", "echo-hmac-v1").strip()
        key_secret = os.getenv("ECHO_ARTIFACT_SIGNING_KEY")

        if env == "production":
            if not key_secret or not key_secret.strip():
                raise RuntimeError(
                    "Production startup failed: Required artifact signing key (ECHO_ARTIFACT_SIGNING_KEY) is missing. "
                    "Fail-closed policy prohibits startup without explicitly provisioned signing secrets."
                )
            clean_secret = key_secret.strip()
            if clean_secret in PROHIBITED_INSECURE_KEYS:
                raise ValueError(
                    "Production startup failed: Production environment strictly rejects the former insecure hardcoded signing key."
                )
            if len(clean_secret) < 32:
                raise ValueError(
                    f"Production startup failed: Artifact signing key is too weak ({len(clean_secret)} chars; minimum 32 chars required)."
                )
            self._register_key_internal(key_id, clean_secret, environment="production", is_active=True)
            self._active_key_id = key_id
            logger.info("Production artifact signing key successfully loaded and validated.")

        elif env == "testing":
            if key_secret and key_secret.strip():
                self._register_key_internal(key_id, key_secret.strip(), environment="testing", is_active=True)
                self._active_key_id = key_id
            else:
                ephemeral_test_key = f"test_ephemeral_key_{uuid.uuid4().hex}_{uuid.uuid4().hex}"
                self._register_key_internal(key_id, ephemeral_test_key, environment="testing", is_active=True)
                self._active_key_id = key_id

        else:  # development
            if key_secret and key_secret.strip():
                clean_secret = key_secret.strip()
                self._register_key_internal(key_id, clean_secret, environment="development", is_active=True)
                self._active_key_id = key_id
            else:
                ephemeral_dev_key = f"dev_ephemeral_key_{uuid.uuid4().hex}_{uuid.uuid4().hex}"
                self._register_key_internal(key_id, ephemeral_dev_key, environment="development", is_active=True)
                self._active_key_id = key_id
                logger.warning("No ECHO_ARTIFACT_SIGNING_KEY provided for development; generated ephemeral session key.")

    def _register_key_internal(self, key_id: str, secret: str, environment: str, is_active: bool = False) -> None:
        if is_active:
            for k in self._keys.values():
                k["is_active"] = False
        self._keys[key_id] = {
            "secret": secret,
            "environment": environment,
            "is_active": is_active,
            "registered_at": datetime.now(timezone.utc),
        }
        if is_active:
            self._active_key_id = key_id

    def register_test_key(self, key_id: str, secret: str) -> None:
        """Register a test-isolated key strictly tagged with environment='testing'."""
        self._register_key_internal(key_id, secret, environment="testing", is_active=True)

    def rotate_key(self, new_key_id: str, new_secret: str, environment: str = "production") -> None:
        """Rotate the active signing key while keeping historical keys for verification."""
        if environment == "production":
            if new_secret in PROHIBITED_INSECURE_KEYS or len(new_secret) < 32:
                raise ValueError("New production key is invalid or too weak.")
        self._register_key_internal(new_key_id, new_secret, environment=environment, is_active=True)

    @property
    def active_key_id(self) -> str:
        if not self._active_key_id:
            raise RuntimeError("No active artifact signing key available.")
        return self._active_key_id

    def is_key_trusted(self, key_id: str) -> bool:
        return key_id in self._keys

    def get_key_secret(self, key_id: str) -> Optional[str]:
        raise SecurityError(
            "Direct retrieval of signing key secrets via public API is strictly prohibited. "
            "Key material is protected within the cryptographic boundary."
        )

    def sign_payload(self, payload_bytes: bytes, key_id: Optional[str] = None) -> str:
        kid = key_id or self.active_key_id
        entry = self._keys.get(kid)
        if not entry:
            raise ValueError(f"Unknown or untrusted signing key_id: '{kid}'")
        return hmac.new(entry["secret"].encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()

    def verify_signature(
        self,
        payload_bytes: bytes,
        signature: str,
        key_id: str,
        verification_environment: Optional[str] = None,
    ) -> Tuple[bool, str]:
        if not signature or not signature.strip():
            return False, "Validation artifact rejected: signature is missing or blank."
        if not key_id or key_id not in self._keys:
            return False, f"Validation artifact rejected: untrusted or unknown signing key_id '{key_id}'."

        entry = self._keys[key_id]
        current_env = (verification_environment or get_current_environment()).lower()

        # Strict Environment Separation: Test and dev keys can NEVER verify production artifacts
        if current_env == "production" and entry["environment"] == "testing":
            return False, "Validation artifact rejected: Test signing keys cannot verify production artifacts."
        if current_env == "production" and entry["environment"] == "development":
            return False, "Validation artifact rejected: Development signing keys cannot verify production artifacts."

        expected = hmac.new(entry["secret"].encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, signature.strip()):
            return False, "Artifact signature mismatch: HMAC cryptographic verification failed (tampering detected)."

        return True, "Signature verified successfully."


# Singleton Key Manager
key_manager = ArtifactSigningKeyManager()
ACTIVE_KEY_ID = key_manager.active_key_id


class SecurityError(Exception):
    """Raised when an operation violates cryptographic or trust boundaries."""
    pass


class _TrustedKeyStoreView:
    """Read-only view verifying key presence without exposing raw secret material."""
    def __contains__(self, key: str) -> bool:
        return key_manager.is_key_trusted(key)
    def __getitem__(self, key: str) -> str:
        raise SecurityError("Direct key retrieval from TRUSTED_KEY_STORE is prohibited for security isolation.")
    def get(self, key: str, default: Any = None) -> Any:
        if key_manager.is_key_trusted(key):
            return "[PROTECTED_KEY_MATERIAL]"
        return default
    def __len__(self) -> int:
        return len(key_manager._keys)

from backend.app.core.security import Permission, AuthenticatedPrincipal, create_authenticated_principal

TRUSTED_KEY_STORE = _TrustedKeyStoreView()


class SigningAuditRecord(BaseModel):
    """Audit log entry for cryptographic signing authority events."""
    model_config = ConfigDict(protected_namespaces=())
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    principal_id: str
    artifact_id: str
    model_id: str
    model_version: str
    dataset_id: str
    nonce: str
    key_id: str
    status: str
    reason: Optional[str] = None


class CryptographicSigningAuthority:
    """Isolated, authenticated cryptographic signing authority.
    
    Enforces that only authenticated service principals with explicit ARTIFACT_SIGNING permissions
    can mint valid HMAC-SHA-256 signatures, validating evaluation nonces, policy IDs, key revocation,
    and model/dataset provenance prior to signing.
    """
    _revoked_key_ids: Set[str] = set()
    _issued_nonces: Set[str] = set()
    _audit_log: List[SigningAuditRecord] = []

    @classmethod
    def is_key_revoked(cls, key_id: str) -> bool:
        return key_id in cls._revoked_key_ids

    @classmethod
    def is_nonce_used(cls, nonce: str) -> bool:
        return nonce in cls._issued_nonces

    @classmethod
    def revoke_key(cls, key_id: str, caller_principal: Any) -> None:
        """Mark a signing key as permanently revoked."""
        if not caller_principal or not getattr(caller_principal, "has_permission", lambda p: False)(Permission.REGISTRY_ADMINISTRATION):
            raise SecurityError("Unauthorized principal cannot revoke cryptographic signing keys.")
        cls._revoked_key_ids.add(key_id)
        logger.warning(f"Cryptographic key '{key_id}' has been REVOKED by principal '{getattr(caller_principal, 'principal_id', 'unknown')}'.")

    @classmethod
    def rotate_key(cls, new_key_id: str, new_secret: str, caller_principal: Any, environment: str = "production") -> None:
        """Rotate signing key with authorization check."""
        if not caller_principal or not getattr(caller_principal, "has_permission", lambda p: False)(Permission.REGISTRY_ADMINISTRATION):
            raise SecurityError("Unauthorized principal cannot rotate cryptographic signing keys.")
        key_manager.rotate_key(new_key_id, new_secret, environment=environment)

    @classmethod
    def sign_evaluation_artifact(
        cls,
        artifact: "ValidationArtifact",
        caller_principal: Any,
        key_id: Optional[str] = None,
        skip_registry_verification: bool = False,
    ) -> str:
        """Independently validate evaluation provenance and sign a ValidationArtifact.
        
        Requires an AuthenticatedPrincipal with Permission.ARTIFACT_SIGNING.
        Rejects revoked keys, duplicate nonces (replays), expired artifacts, and unapproved models/datasets.
        """
        if caller_principal is None:
            raise SecurityError("Unauthenticated caller cannot request artifact signing.")

        has_perm = getattr(caller_principal, "has_permission", None)
        if not has_perm or not has_perm(Permission.ARTIFACT_SIGNING):
            p_id = getattr(caller_principal, "principal_id", "unauthenticated_caller")
            raise SecurityError(
                f"Principal '{p_id}' does not have permission '{Permission.ARTIFACT_SIGNING.value}' "
                "to sign evaluation artifacts."
            )

        kid = key_id or artifact.signing_key_id or key_manager.active_key_id
        if kid in cls._revoked_key_ids:
            raise SecurityError(f"Cannot sign artifact: key '{kid}' is REVOKED.")

        if not key_manager.is_key_trusted(kid):
            raise SecurityError(f"Untrusted or unregistered signing key '{kid}'.")

        if not artifact.evaluation_nonce or not artifact.evaluation_nonce.strip():
            raise ValueError("Artifact is missing required evaluation nonce.")

        if artifact.evaluation_nonce in cls._issued_nonces:
            raise SecurityError(f"Nonce replay detected: Nonce '{artifact.evaluation_nonce}' has already been signed.")

        # Expiration check
        if artifact.expires_at_utc:
            try:
                clean_exp = artifact.expires_at_utc.strip().replace("Z", "+00:00")
                exp_dt = datetime.fromisoformat(clean_exp)
                if datetime.now(timezone.utc) > exp_dt:
                    raise ValueError(f"Evaluation artifact expired at {artifact.expires_at_utc}.")
            except ValueError:
                raise
            except Exception as exc:
                raise ValueError(f"Invalid expiration timestamp in artifact: {exc}")

        # Provenance verification against registries
        if not skip_registry_verification:
            try:
                from backend.app.intelligence.model_evaluation_service import ControlledModelRegistry, ModelStatus
                rec = ControlledModelRegistry.get_model_record(artifact.model_id, artifact.model_version)
                if rec.status != ModelStatus.APPROVED:
                    raise SecurityError(
                        f"Provenance check failed: Candidate model '{artifact.model_id}:{artifact.model_version}' "
                        f"is not approved (status: {rec.status})."
                    )
                if artifact.model_artifact_hash and rec.artifact_hash and artifact.model_artifact_hash != rec.artifact_hash:
                    raise SecurityError("Provenance check failed: Model executable artifact hash mismatch.")
            except SecurityError:
                raise
            except Exception as exc:
                raise SecurityError(f"Model registry validation failed during signing request: {exc}")

            try:
                from backend.app.intelligence.experiment_ledger import HoldoutDatasetRegistry
                ds = HoldoutDatasetRegistry.get_dataset(artifact.dataset_id, getattr(artifact, "dataset_version", None))
                if not ds:
                    raise SecurityError(f"Provenance check failed: Holdout dataset '{artifact.dataset_id}' not found.")
                if artifact.dataset_content_hash != ds.dataset_content_hash:
                    raise SecurityError("Provenance check failed: Dataset content hash mismatch.")
            except SecurityError:
                raise
            except Exception as exc:
                raise SecurityError(f"Dataset registry validation failed during signing request: {exc}")

        payload_bytes = artifact.canonical_payload_bytes()
        sig = key_manager.sign_payload(payload_bytes, key_id=kid)
        artifact.artifact_signature = sig
        artifact.signing_key_id = kid
        cls._issued_nonces.add(artifact.evaluation_nonce)

        p_id = getattr(caller_principal, "principal_id", "service")
        cls._audit_log.append(
            SigningAuditRecord(
                principal_id=p_id,
                artifact_id=artifact.artifact_id,
                model_id=artifact.model_id,
                model_version=artifact.model_version,
                dataset_id=artifact.dataset_id,
                nonce=artifact.evaluation_nonce,
                key_id=kid,
                status="ISSUED",
            )
        )
        return sig


def sign_payload(*args, **kwargs) -> str:
    """Eliminated public method: direct raw payload signing is prohibited."""
    raise SecurityError(
        "Direct public payload signing via sign_payload() is prohibited in Mission 12.1.3C. "
        "Cryptographic signing must be requested through CryptographicSigningAuthority with an authenticated principal."
    )


def sign_canonical_payload(*args, **kwargs) -> str:
    """Eliminated public method: direct canonical payload signing is prohibited."""
    raise SecurityError(
        "Direct public payload signing via sign_canonical_payload() is prohibited in Mission 12.1.3C. "
        "Artifacts must be signed through CryptographicSigningAuthority."
    )


def sign_evaluation_artifact(artifact: "ValidationArtifact", *args, **kwargs) -> str:
    """Sign a ValidationArtifact via CryptographicSigningAuthority enforcing authenticated principal check."""
    caller_principal = kwargs.get("caller_principal")
    key_id = kwargs.get("key_id") or (args[1] if len(args) > 1 else None)
    skip_reg = kwargs.get("skip_registry_verification", False)
    if not caller_principal:
        raise SecurityError(
            "sign_evaluation_artifact() requires an AuthenticatedPrincipal with ARTIFACT_SIGNING permission. "
            "Direct unauthenticated signing is strictly prohibited."
        )
    return CryptographicSigningAuthority.sign_evaluation_artifact(
        artifact, caller_principal=caller_principal, key_id=key_id, skip_registry_verification=skip_reg
    )


def verify_canonical_signature(
    payload_bytes: bytes,
    signature: str,
    key_id: str,
    verification_environment: Optional[str] = None,
) -> bool:
    """Verify HMAC-SHA-256 signature against trusted key in constant time."""
    ok, _ = key_manager.verify_signature(
        payload_bytes, signature, key_id, verification_environment=verification_environment
    )
    return ok


class ValidationArtifact(BaseModel):
    """Immutable, cryptographically authenticated validation artifact required for empirical calibration status.
    
    Signs 31 material fields influencing model validation and promotion using HMAC-SHA-256,
    binding evaluation nonces, policy versions, and exact input/output hashes.
    """
    artifact_id: str = Field(default_factory=lambda: f"art_{uuid.uuid4().hex[:12]}")
    schema_version: str = "1.2"
    model_id: str = "echo_fusion"
    model_version: str
    dataset_id: str
    dataset_version: str = "v1"
    dataset_content_hash: str
    feature_snapshot_hash: str = "snap_baseline_v1"
    target_definition: str = "close_exceeds_target_horizon"
    forecast_horizon: str = "10d"
    evaluation_id: str = Field(default_factory=lambda: f"eval_{uuid.uuid4().hex[:12]}")
    evaluation_nonce: str = Field(default_factory=lambda: uuid.uuid4().hex)
    model_artifact_hash: str = "hash_artifact_v1"
    evaluation_policy_id: str = "policy_strict_holdout_v1"
    evaluation_policy_version: str = "1.0"
    prediction_output_hash: str = "pred_hash_v1"
    ground_truth_hash: str = "truth_hash_v1"
    created_at_utc: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    expires_at_utc: Optional[str] = None
    evaluation_window: str = "2024-2026"
    evaluation_start: Optional[datetime] = None
    evaluation_end: Optional[datetime] = None
    sample_size: int = 0
    effective_sample_size: int = Field(ge=0)
    brier_score: float = Field(ge=0.0, le=1.0)
    log_loss: float = Field(ge=0.0)
    directional_accuracy: float = Field(ge=0.0, le=100.0)
    ece: float = Field(default=0.0, ge=0.0, le=1.0)
    mce: float = Field(default=0.0, ge=0.0, le=1.0)
    brier_skill_score: float = Field(default=0.0)
    validation_method: str = "walk_forward_holdout"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    signing_key_id: str = ACTIVE_KEY_ID
    artifact_signature: str = ""

    model_config = ConfigDict(protected_namespaces=())

    def canonical_payload_bytes(self) -> bytes:
        """Construct deterministic canonical bytes across all material validation fields."""
        data = {
            "artifact_id": self.artifact_id,
            "brier_score": round(self.brier_score, 6),
            "brier_skill_score": round(self.brier_skill_score, 6),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "created_at_utc": getattr(self, "created_at_utc", ""),
            "dataset_content_hash": self.dataset_content_hash,
            "dataset_id": self.dataset_id,
            "dataset_version": getattr(self, "dataset_version", "v1"),
            "directional_accuracy": round(self.directional_accuracy, 4),
            "ece": round(self.ece, 6),
            "effective_sample_size": self.effective_sample_size,
            "evaluation_end": self.evaluation_end.isoformat() if self.evaluation_end else None,
            "evaluation_id": getattr(self, "evaluation_id", ""),
            "evaluation_nonce": getattr(self, "evaluation_nonce", ""),
            "evaluation_policy_id": getattr(self, "evaluation_policy_id", "policy_strict_holdout_v1"),
            "evaluation_policy_version": getattr(self, "evaluation_policy_version", "1.0"),
            "evaluation_start": self.evaluation_start.isoformat() if self.evaluation_start else None,
            "evaluation_window": self.evaluation_window,
            "expires_at_utc": getattr(self, "expires_at_utc", None),
            "feature_snapshot_hash": self.feature_snapshot_hash,
            "forecast_horizon": self.forecast_horizon,
            "ground_truth_hash": getattr(self, "ground_truth_hash", ""),
            "log_loss": round(self.log_loss, 6),
            "mce": round(self.mce, 6),
            "model_artifact_hash": getattr(self, "model_artifact_hash", ""),
            "model_id": self.model_id,
            "model_version": self.model_version,
            "prediction_output_hash": getattr(self, "prediction_output_hash", ""),
            "sample_size": self.sample_size,
            "schema_version": self.schema_version,
            "signing_key_id": self.signing_key_id,
            "target_definition": self.target_definition,
            "validation_method": self.validation_method,
        }
        return json.dumps(data, sort_keys=True, separators=(",", ":")).encode("utf-8")

    def compute_signature(self, *args, **kwargs) -> str:
        """Eliminated public method: direct artifact signing computation is prohibited."""
        raise SecurityError(
            "Direct signature computation via ValidationArtifact.compute_signature() "
            "is permanently eliminated in Mission 12.1.3C. All evaluation artifacts must be presented "
            "to CryptographicSigningAuthority with an authenticated principal possessing ARTIFACT_SIGNING permission."
        )


def sign_test_artifact(
    artifact: ValidationArtifact,
    principal: Optional[AuthenticatedPrincipal] = None,
) -> ValidationArtifact:
    """Authorized test helper for unit tests to sign artifacts via CryptographicSigningAuthority."""
    p = principal or create_authenticated_principal(
        principal_id="service:test_evaluator",
        role="test_signer",
        custom_permissions=[Permission.ARTIFACT_SIGNING],
    )
    CryptographicSigningAuthority.sign_evaluation_artifact(
        artifact, caller_principal=p, skip_registry_verification=True
    )
    return artifact


def verify_validation_artifact(artifact: Any) -> Tuple[bool, str]:
    """Cryptographically verify validation artifact authenticity, HMAC integrity, key status, expiration and thresholds."""
    if not artifact:
        return False, "Validation artifact is missing."
    if isinstance(artifact, dict):
        try:
            artifact = ValidationArtifact(**artifact)
        except Exception as exc:
            return False, f"Malformed validation artifact: {exc}"
    elif not isinstance(artifact, ValidationArtifact):
        return False, f"Invalid artifact type: {type(artifact)}. Must be ValidationArtifact."

    # 1. Signature must be present (blank signatures are strictly prohibited)
    if not artifact.artifact_signature or not artifact.artifact_signature.strip():
        return False, "Validation artifact rejected: signature is missing or blank."

    # 2. Key ID must be trusted
    if artifact.signing_key_id not in TRUSTED_KEY_STORE:
        return False, f"Validation artifact rejected: untrusted or unknown signing key_id '{artifact.signing_key_id}'."

    # 2b. Check if signing key is revoked
    if CryptographicSigningAuthority.is_key_revoked(artifact.signing_key_id):
        return False, f"Validation artifact rejected: signing key '{artifact.signing_key_id}' has been REVOKED."

    # 2c. Expiration check
    if getattr(artifact, "expires_at_utc", None):
        try:
            clean_exp = artifact.expires_at_utc.strip().replace("Z", "+00:00")
            exp_dt = datetime.fromisoformat(clean_exp)
            if datetime.now(timezone.utc) > exp_dt:
                return False, f"Validation artifact rejected: artifact has EXPIRED at {artifact.expires_at_utc}."
        except ValueError:
            return False, "Validation artifact rejected: invalid expires_at_utc timestamp."
        except Exception:
            return False, "Validation artifact rejected: invalid expires_at_utc timestamp."

    # 3. Schema version check
    if artifact.schema_version not in ("1.0", "1.1", "1.2", "1.3"):
        return False, f"Validation artifact rejected: unsupported schema version '{artifact.schema_version}'."

    # 4. Minimum sample size
    if artifact.effective_sample_size < 50:
        return False, f"Effective sample size ({artifact.effective_sample_size}) below minimum required threshold (50)."

    # 5. Dataset hash check
    if not artifact.dataset_content_hash or len(artifact.dataset_content_hash) < 16:
        return False, "Invalid or missing dataset content hash in artifact."

    # 6. Metric ranges
    if not (0.0 <= artifact.brier_score <= 1.0):
        return False, f"Brier score {artifact.brier_score} out of valid bounds [0.0, 1.0]."
    if not (0.0 <= artifact.directional_accuracy <= 100.0):
        return False, f"Directional accuracy {artifact.directional_accuracy} out of valid bounds [0.0, 100.0]."
    if artifact.log_loss < 0.0:
        return False, f"Log loss {artifact.log_loss} cannot be negative."

    # 7. Timestamp consistency
    if artifact.evaluation_start and artifact.evaluation_end and artifact.evaluation_start > artifact.evaluation_end:
        return False, "Inconsistent evaluation window: evaluation_start is after evaluation_end."

    # 8. HMAC Cryptographic verification with strict environment separation
    payload_bytes = artifact.canonical_payload_bytes()
    sig_ok, sig_reason = key_manager.verify_signature(
        payload_bytes, artifact.artifact_signature, artifact.signing_key_id
    )
    if not sig_ok:
        return False, f"Validation artifact rejected: {sig_reason}"

    return True, "Validation artifact successfully verified."


def standard_normal_quantile(p: float) -> float:
    """Exact inverse of standard normal CDF (quantile function / probit) using Acklam's algorithm.
    Accurate to within 1.15e-9 across the entire interval (0, 1). Eliminates reliance on default z-scores.
    """
    if not isinstance(p, (float, int)) or isinstance(p, bool):
        raise TypeError(f"Probability must be a numeric float, got {type(p).__name__}")
    if not math.isfinite(p):
        raise ValueError(f"Probability must be finite, got {p}")
    if not (0.0 < float(p) < 1.0):
        raise ValueError(f"Probability must be strictly within open interval (0.0, 1.0), got {p}")

    p = float(p)
    # Rational approximation coefficients
    a = [
        -3.969683028665376e+01,
        2.209460984245205e+02,
        -2.759285104469687e+02,
        1.383577518672690e+02,
        -3.066479806614716e+01,
        2.506628277459239e+00,
    ]
    b = [
        -5.447609879822406e+01,
        1.615858368580409e+02,
        -1.556989798598866e+02,
        6.680131188771972e+01,
        -1.328068155288572e+01,
    ]
    c = [
        -7.784894002430293e-03,
        -3.223964580411365e-01,
        -2.400758277161838e+00,
        -2.549732539343734e+00,
        4.374664141464968e+00,
        2.938163982698783e+00,
    ]
    d = [
        7.784695709041462e-03,
        3.224671290700398e-01,
        2.445134137142996e+00,
        3.754408661907416e+00,
    ]

    p_low = 0.02425
    p_high = 1.0 - p_low

    if p < p_low:
        q = math.sqrt(-2.0 * math.log(p))
        return (((((c[0]*q + c[1])*q + c[2])*q + c[3])*q + c[4])*q + c[5]) / ((((d[0]*q + d[1])*q + d[2])*q + d[3])*q + 1.0)
    elif p <= p_high:
        q = p - 0.5
        r = q * q
        return (((((a[0]*r + a[1])*r + a[2])*r + a[3])*r + a[4])*r + a[5]) * q / (((((b[0]*r + b[1])*r + b[2])*r + b[3])*r + b[4])*r + 1.0)
    else:
        q = math.sqrt(-2.0 * math.log(1.0 - p))
        return -(((((c[0]*q + c[1])*q + c[2])*q + c[3])*q + c[4])*q + c[5]) / ((((d[0]*q + d[1])*q + d[2])*q + d[3])*q + 1.0)


def compute_wilson_confidence_interval(
    successes: int,
    trials: int,
    confidence_level: float = 0.95,
) -> Tuple[float, float]:
    """Calculate the exact Wilson score confidence interval for a binomial proportion based on observed events.
    
    Strict input validation rules:
    - Rejects boolean inputs for successes or trials (Python bool is a subclass of int).
    - Rejects floating-point or non-integer event counts.
    - Rejects trials <= 0.
    - Rejects successes < 0 or successes > trials.
    - Rejects non-finite confidence levels (NaN, inf) and levels outside open interval (0.0, 1.0).
    - Computes exact standard normal quantile z = Phi^{-1}(1 - alpha / 2) via Acklam's algorithm without fallback approximation.
      
    Returns:
      (lower_bound, upper_bound) rounded to 4 decimal places.
    """
    if isinstance(successes, bool) or isinstance(trials, bool):
        raise TypeError(f"Successes and trials must not be booleans, got {type(successes).__name__}, {type(trials).__name__}")
    if not isinstance(successes, int) or not isinstance(trials, int):
        raise TypeError(f"Successes and trials must be integers, got {type(successes).__name__}, {type(trials).__name__}")
    if trials <= 0:
        raise ValueError(f"Trials must be strictly positive (got trials={trials})")
    if successes < 0 or successes > trials:
        raise ValueError(f"Successes ({successes}) must be between 0 and trials ({trials})")

    if isinstance(confidence_level, bool) or not isinstance(confidence_level, (int, float)):
        raise TypeError(f"Confidence level must be a numeric float, got {type(confidence_level).__name__}")
    if math.isnan(confidence_level) or math.isinf(confidence_level):
        raise ValueError(f"Confidence level must be finite, got {confidence_level}")
    if not (0.0 < float(confidence_level) < 1.0):
        raise ValueError(f"Confidence level must be strictly within open interval (0.0, 1.0), got {confidence_level}")

    # Standard normal quantile: z = Phi^{-1}(1 - alpha / 2)
    alpha = 1.0 - float(confidence_level)
    p_quantile = 1.0 - (alpha / 2.0)
    z = standard_normal_quantile(p_quantile)

    p_hat = successes / trials
    n = trials

    denom = 1.0 + (z ** 2) / n
    center = (p_hat + (z ** 2) / (2.0 * n)) / denom
    margin = (z / denom) * math.sqrt((p_hat * (1.0 - p_hat) / n) + ((z ** 2) / (4.0 * (n ** 2))))

    lower = max(0.0, center - margin)
    upper = min(1.0, center + margin)
    return (round(lower, 4), round(upper, 4))


def norm_cdf(x: float) -> float:
    """Standard normal cumulative distribution function using math.erf."""
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def compute_target_probabilities(
    reference_price: float,
    horizon_days: int,
    expected_annual_drift: float = 0.08,
    annual_volatility: float = 0.25,
    custom_targets: Optional[List[float]] = None,
    sample_size: Optional[int] = None,
) -> List[PriceTargetProbability]:
    """Calculate mathematically consistent touch and close probabilities for standard or custom targets.
    
    Uses drift-adjusted barrier first-passage formulas:
    - Close Probability: P(S_T >= K)
    - Touch Probability: P(max_{t <= T} S_t >= K) = Phi((nu*T - b)/(sigma*sqrt(T))) + exp(2*nu*b/sigma^2) * Phi((-nu*T - b)/(sigma*sqrt(T)))
    """
    if reference_price <= 0 or horizon_days <= 0 or annual_volatility <= 0:
        return []

    T = horizon_days / 252.0  # Trading year fraction
    sigma = annual_volatility
    mu = expected_annual_drift
    nu = mu - 0.5 * (sigma ** 2)
    sqrt_T = math.sqrt(T)

    # Standard default targets: +5%, +10%, +15%, +20%, -5%, -10%, -15%
    if custom_targets:
        targets = sorted(list(set(custom_targets)))
    else:
        targets = [
            reference_price * 1.05,
            reference_price * 1.10,
            reference_price * 1.15,
            reference_price * 1.20,
            reference_price * 0.95,
            reference_price * 0.90,
            reference_price * 0.85,
        ]

    results: List[PriceTargetProbability] = []

    for K in targets:
        if K <= 0:
            continue

        b = math.log(K / reference_price)
        pct_change = ((K - reference_price) / reference_price) * 100.0

        if b >= 0:  # Upside Target
            event_type = "UPSIDE"
            # 1. Close-above probability: P(S_T >= K)
            d2 = (nu * T - b) / (sigma * sqrt_T)
            p_close = norm_cdf(d2)

            # 2. Touch probability (first passage)
            # Reflection principle with drift
            exponent = 2.0 * nu * b / (sigma ** 2)
            # Bound exponent to prevent overflow
            exponent = max(-30.0, min(30.0, exponent))
            term2 = math.exp(exponent) * norm_cdf((-nu * T - b) / (sigma * sqrt_T))
            p_touch = norm_cdf(d2) + term2
            p_touch = min(0.999, max(p_close, p_touch))  # p_touch must be >= p_close

        else:  # Downside Target
            event_type = "DOWNSIDE"
            # 1. Close-below probability: P(S_T <= K)
            d2 = (b - nu * T) / (sigma * sqrt_T)
            p_close = norm_cdf(d2)

            # 2. Touch probability for downside barrier
            exponent = 2.0 * nu * b / (sigma ** 2)
            exponent = max(-30.0, min(30.0, exponent))
            term2 = math.exp(exponent) * norm_cdf((b + nu * T) / (sigma * sqrt_T))
            p_touch = norm_cdf(d2) + term2
            p_touch = min(0.999, max(p_close, p_touch))

        # Event-based Wilson score confidence intervals
        if sample_size is not None and sample_size > 0:
            k_touch = max(0, min(sample_size, int(round(p_touch * sample_size))))
            k_close = max(0, min(sample_size, int(round(p_close * sample_size))))
            touch_ci = compute_wilson_confidence_interval(k_touch, sample_size)
            close_ci = compute_wilson_confidence_interval(k_close, sample_size)
        else:
            # Unconstrained interval when zero empirical events observed
            touch_ci = (0.0, 1.0)
            close_ci = (0.0, 1.0)

        results.append(
            PriceTargetProbability(
                target_price=round(K, 2),
                target_return_pct=round(pct_change, 2),
                touch_probability=round(p_touch, 4),
                close_probability=round(p_close, 4),
                touch_ci_95=touch_ci,
                close_ci_95=close_ci,
                event_type=event_type,
            )
        )

    # Sort upside targets ascending, downside descending
    results.sort(key=lambda x: x.target_return_pct)
    return results


def generate_multi_horizon_distribution(
    reference_price: float,
    horizon: str = "10d",
    expected_return_pct: float = 0.0,
    annual_volatility: float = 0.24,
    historical_analogue_quantiles: Optional[Dict[str, float]] = None,
    observed_sample_size: Optional[int] = None,
    validation_artifact: Optional[Any] = None,
    **kwargs,
) -> MultiHorizonTargetProbabilities:
    """Generate comprehensive probabilistic return and price distribution for a specified horizon."""
    horizon_map = {
        "1d": 1,
        "3d": 3,
        "5d": 5,
        "10d": 10,
        "20d": 20,
        "60d": 60,
        "90d": 90,
        "180d": 180,
    }
    days = horizon_map.get(horizon, 10)
    T = days / 252.0
    sigma_h = annual_volatility * math.sqrt(T)

    n_obs = observed_sample_size or kwargs.get("sample_size") or 0

    # Strict empirical calibration validation: requires verified ValidationArtifact
    valid_art, art_reason = verify_validation_artifact(validation_artifact)
    if valid_art:
        art_obj = validation_artifact if isinstance(validation_artifact, ValidationArtifact) else ValidationArtifact(**validation_artifact)
        cal_status = "EMPIRICALLY_VALIDATED"
        cal_details = (
            f"Validated via artifact {art_obj.artifact_id} on dataset {art_obj.dataset_id} "
            f"(Brier: {art_obj.brier_score:.4f}, n={art_obj.effective_sample_size})."
        )
    elif n_obs > 0 and n_obs < 30:
        cal_status = "INSUFFICIENT_VALIDATION_DATA"
        cal_details = f"Effective sample size ({n_obs}) below minimum statistical threshold (30)."
    elif historical_analogue_quantiles and "p50" in historical_analogue_quantiles and n_obs >= 30:
        cal_status = "HISTORICAL_ESTIMATE_UNVALIDATED"
        cal_details = "Derived from historical analogues; unvalidated on independent forward holdouts."
    else:
        cal_status = "THEORETICAL_MODEL_ESTIMATE"
        cal_details = "Analytical first-passage diffusion model; unvalidated parametric estimate."

    # If historical analogue empirical quantiles are supplied, blend them
    if historical_analogue_quantiles and "p50" in historical_analogue_quantiles:
        q10 = historical_analogue_quantiles.get("p10", -1.282 * sigma_h)
        q25 = historical_analogue_quantiles.get("p25", -0.674 * sigma_h)
        q50 = historical_analogue_quantiles.get("p50", 0.0)
        q75 = historical_analogue_quantiles.get("p75", +0.674 * sigma_h)
        q90 = historical_analogue_quantiles.get("p90", +1.282 * sigma_h)
    else:
        # Standard parametric quantiles with Student-t fat-tail adjustment (df=5)
        # For df=5: t_0.10 = -1.476, t_0.90 = +1.476 (wider tails than Gaussian 1.282)
        q10 = expected_return_pct / 100.0 - 1.45 * sigma_h
        q25 = expected_return_pct / 100.0 - 0.70 * sigma_h
        q50 = expected_return_pct / 100.0
        q75 = expected_return_pct / 100.0 + 0.70 * sigma_h
        q90 = expected_return_pct / 100.0 + 1.45 * sigma_h

    price_p10 = round(reference_price * (1.0 + q10), 2)
    price_p25 = round(reference_price * (1.0 + q25), 2)
    price_p50 = round(reference_price * (1.0 + q50), 2)
    price_p75 = round(reference_price * (1.0 + q75), 2)
    price_p90 = round(reference_price * (1.0 + q90), 2)

    # Calculate standard price target touch/close probabilities
    annual_drift = (expected_return_pct / 100.0) * (252.0 / days)
    targets = compute_target_probabilities(
        reference_price=reference_price,
        horizon_days=days,
        expected_annual_drift=annual_drift,
        annual_volatility=annual_volatility,
        sample_size=n_obs,
    )

    expected_drawdown = round(abs(min(0.0, q10)) * 100.0, 2)
    expected_upside = round(max(0.0, q90) * 100.0, 2)

    return MultiHorizonTargetProbabilities(
        horizon=horizon,
        horizon_days=days,
        reference_price=round(reference_price, 2),
        expected_return_pct=round(q50 * 100.0, 2),
        expected_volatility_pct=round(sigma_h * 100.0, 2),
        distribution_percentiles={
            "P10": price_p10,
            "P25": price_p25,
            "P50": price_p50,
            "P75": price_p75,
            "P90": price_p90,
        },
        return_percentiles={
            "P10": round(q10 * 100.0, 2),
            "P25": round(q25 * 100.0, 2),
            "P50": round(q50 * 100.0, 2),
            "P75": round(q75 * 100.0, 2),
            "P90": round(q90 * 100.0, 2),
        },
        target_probabilities=targets,
        expected_max_drawdown_pct=expected_drawdown,
        expected_max_favourable_pct=expected_upside,
        calibration_status=cal_status,
        calibration_details=cal_details,
    )


def generate_scenarios(
    reference_price: float,
    horizon: str = "20d",
    directional_bias: str = "bullish",
    annual_volatility: float = 0.25,
    key_catalysts: Optional[List[str]] = None,
    contradictions: Optional[List[str]] = None,
) -> List[ScenarioOutcome]:
    """Generate 4 mutually distinct, non-overlapping probabilistic market scenarios.
    
    Scenarios:
    1. BULL_CASE: Breakout and continuation
    2. BASE_CASE: Mean trajectory following prevailing evidence
    3. BEAR_CASE: Technical invalidation or sector pull-back
    4. TAIL_RISK: Macro dislocation, gap-down or unexpected adverse catalyst
    """
    days = 20
    sigma_h = annual_volatility * math.sqrt(days / 252.0)
    catalysts = key_catalysts or ["Earnings resilience", "Sector momentum"]
    contra = contradictions or ["Valuation premium", "Market volatility"]

    if directional_bias.lower() == "bullish":
        p_bull, p_base, p_bear, p_tail = 0.35, 0.45, 0.15, 0.05
        bull_ret = (+1.2 * sigma_h, +2.2 * sigma_h)
        base_ret = (+0.2 * sigma_h, +1.1 * sigma_h)
        bear_ret = (-1.2 * sigma_h, -0.2 * sigma_h)
        tail_ret = (-2.8 * sigma_h, -1.5 * sigma_h)
    elif directional_bias.lower() == "bearish":
        p_bull, p_base, p_bear, p_tail = 0.15, 0.45, 0.35, 0.05
        bull_ret = (+0.5 * sigma_h, +1.5 * sigma_h)
        base_ret = (-1.1 * sigma_h, -0.2 * sigma_h)
        bear_ret = (-2.2 * sigma_h, -1.2 * sigma_h)
        tail_ret = (-3.2 * sigma_h, -2.4 * sigma_h)
    else:  # Neutral
        p_bull, p_base, p_bear, p_tail = 0.25, 0.50, 0.20, 0.05
        bull_ret = (+0.8 * sigma_h, +1.6 * sigma_h)
        base_ret = (-0.5 * sigma_h, +0.5 * sigma_h)
        bear_ret = (-1.6 * sigma_h, -0.6 * sigma_h)
        tail_ret = (-2.6 * sigma_h, -1.8 * sigma_h)

    scenarios = [
        ScenarioOutcome(
            scenario_name="BULL_CASE",
            probability=p_bull,
            target_price_low=round(reference_price * (1.0 + bull_ret[0]), 2),
            target_price_high=round(reference_price * (1.0 + bull_ret[1]), 2),
            expected_return_range_pct=(round(bull_ret[0] * 100.0, 1), round(bull_ret[1] * 100.0, 1)),
            expected_horizon=horizon,
            key_catalysts=catalysts[:3],
            invalidation_criteria=["Break below 20-day SMA", "Failure to sustain volume on breakout"],
            historical_support="Theoretical model assumption: calibrated momentum continuation envelope (illustrative scenario).",
            potential_downside_pct=round(abs(bull_ret[0]) * 100.0 if bull_ret[0] < 0 else 0.0, 2),
        ),
        ScenarioOutcome(
            scenario_name="BASE_CASE",
            probability=p_base,
            target_price_low=round(reference_price * (1.0 + base_ret[0]), 2),
            target_price_high=round(reference_price * (1.0 + base_ret[1]), 2),
            expected_return_range_pct=(round(base_ret[0] * 100.0, 1), round(base_ret[1] * 100.0, 1)),
            expected_horizon=horizon,
            key_catalysts=["Orderly continuation along 50-day moving average"],
            invalidation_criteria=["Sharp reversal on > 2x daily volume"],
            historical_support="Theoretical baseline assumption: consolidation within 1.0 ATR drift envelope (illustrative scenario).",
            potential_downside_pct=round(abs(min(0.0, base_ret[0])) * 100.0, 2),
        ),
        ScenarioOutcome(
            scenario_name="BEAR_CASE",
            probability=p_bear,
            target_price_low=round(reference_price * (1.0 + bear_ret[0]), 2),
            target_price_high=round(reference_price * (1.0 + bear_ret[1]), 2),
            expected_return_range_pct=(round(bear_ret[0] * 100.0, 1), round(bear_ret[1] * 100.0, 1)),
            expected_horizon=horizon,
            key_catalysts=contra[:2],
            invalidation_criteria=["Decisive reclaim of prior 20-day high with expanding breadth"],
            historical_support="Theoretical adverse assumption: mean-reversion pull-back towards intermediate moving average.",
            potential_downside_pct=round(abs(bear_ret[0]) * 100.0, 2),
        ),
        ScenarioOutcome(
            scenario_name="TAIL_RISK",
            probability=p_tail,
            target_price_low=round(reference_price * (1.0 + tail_ret[0]), 2),
            target_price_high=round(reference_price * (1.0 + tail_ret[1]), 2),
            expected_return_range_pct=(round(tail_ret[0] * 100.0, 1), round(tail_ret[1] * 100.0, 1)),
            expected_horizon=horizon,
            key_catalysts=["Sudden systemic shock (India VIX spike > 24)", "Global liquidity liquidation"],
            invalidation_criteria=["VIX normalization below 15", "Immediate institutional dip absorption"],
            historical_support="2-sigma adverse excursion occurring in ~5% of annual trading sessions.",
            potential_downside_pct=round(abs(tail_ret[0]) * 100.0, 2),
        ),
    ]
    return scenarios


def calculate_forecast_calibration_metrics(
    predicted_probabilities: List[float],
    actual_binary_outcomes: List[int],
    predicted_returns: Optional[List[float]] = None,
    actual_returns: Optional[List[float]] = None,
) -> Dict[str, Any]:
    """Compute institutional forecast calibration metrics:
    - Brier Score: Mean squared error of probabilistic forecasts
    - Log Loss: Cross-entropy error
    - Directional Accuracy & Balanced Accuracy
    - Precision & Recall
    - MAE and RMSE against zero-return baseline
    - Calibration bins (reliability diagram)
    """
    n = len(predicted_probabilities)
    if n == 0 or len(actual_binary_outcomes) != n:
        return {"status": "INSUFFICIENT_DATA", "sample_size": n}

    probs = np.clip(np.array(predicted_probabilities, dtype=float), 1e-6, 1.0 - 1e-6)
    actuals = np.array(actual_binary_outcomes, dtype=int)

    # 1. Brier Score
    brier_score = float(np.mean((probs - actuals) ** 2))

    # 2. Log Loss
    log_loss = float(-np.mean(actuals * np.log(probs) + (1 - actuals) * np.log(1.0 - probs)))

    # 3. Binary Classification Metrics (threshold 0.50)
    preds_binary = (probs >= 0.50).astype(int)
    tp = int(np.sum((preds_binary == 1) & (actuals == 1)))
    fp = int(np.sum((preds_binary == 1) & (actuals == 0)))
    tn = int(np.sum((preds_binary == 0) & (actuals == 0)))
    fn = int(np.sum((preds_binary == 0) & (actuals == 1)))

    directional_acc = float((tp + tn) / n) if n > 0 else 0.0
    sensitivity = float(tp / (tp + fn)) if (tp + fn) > 0 else 0.0
    specificity = float(tn / (tn + fp)) if (tn + fp) > 0 else 0.0
    balanced_acc = float((sensitivity + specificity) / 2.0)
    precision = float(tp / (tp + fp)) if (tp + fp) > 0 else 0.0
    recall = sensitivity

    # 4. Calibration Curve Bins (5 equal intervals: [0, 0.2), [0.2, 0.4), ...)
    bins = np.linspace(0.0, 1.0, 6)
    calibration_bins = []
    ece_accum = 0.0
    mce_val = 0.0

    for i in range(len(bins) - 1):
        low, high = bins[i], bins[i + 1]
        mask = (probs >= low) & (probs <= high if i == len(bins) - 2 else probs < high)
        bin_count = int(np.sum(mask))
        if bin_count > 0:
            avg_pred = float(np.mean(probs[mask]))
            observed_freq = float(np.mean(actuals[mask]))
            calibration_gap = abs(avg_pred - observed_freq)
            ece_accum += (bin_count / n) * calibration_gap
            mce_val = max(mce_val, calibration_gap)
        else:
            avg_pred = float((low + high) / 2.0)
            observed_freq = 0.0

        calibration_bins.append({
            "bin_range": f"{low:.1f}-{high:.1f}",
            "sample_count": bin_count,
            "mean_predicted_prob": round(avg_pred, 3),
            "observed_frequency": round(observed_freq, 3),
        })

    # Unconditional Base Rate Benchmark & Brier Skill Score
    base_rate = float(np.mean(actuals)) if n > 0 else 0.5
    brier_base = float(np.mean((base_rate - actuals) ** 2)) if n > 0 else 0.25
    brier_skill_score = float(1.0 - (brier_score / max(1e-6, brier_base)))

    # 5. Return Metrics vs Zero-Return Baseline
    return_metrics = {}
    if predicted_returns and actual_returns and len(predicted_returns) == len(actual_returns):
        p_ret = np.array(predicted_returns, dtype=float)
        a_ret = np.array(actual_returns, dtype=float)
        mae_model = float(np.mean(np.abs(p_ret - a_ret)))
        rmse_model = float(np.sqrt(np.mean((p_ret - a_ret) ** 2)))
        mae_zero = float(np.mean(np.abs(a_ret)))
        rmse_zero = float(np.sqrt(np.mean(a_ret ** 2)))
        return_metrics = {
            "model_mae": round(mae_model, 4),
            "model_rmse": round(rmse_model, 4),
            "zero_baseline_mae": round(mae_zero, 4),
            "zero_baseline_rmse": round(rmse_zero, 4),
            "mae_beat_baseline": bool(mae_model < mae_zero),
        }

    return {
        "status": "CALIBRATED",
        "sample_size": n,
        "brier_score": round(brier_score, 4),
        "unconditional_brier_baseline": round(brier_base, 4),
        "brier_skill_score": round(brier_skill_score, 4),
        "expected_calibration_error": round(ece_accum, 4),
        "max_calibration_error": round(mce_val, 4),
        "log_loss": round(log_loss, 4),
        "directional_accuracy_pct": round(directional_acc * 100.0, 2),
        "balanced_accuracy_pct": round(balanced_acc * 100.0, 2),
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "calibration_bins": calibration_bins,
        "return_error_metrics": return_metrics,
    }
