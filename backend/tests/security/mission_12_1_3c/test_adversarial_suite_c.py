"""ECHO Intelligence — Mission 12.1.3C Dedicated Adversarial Test Suite.

Verifies complete closure of all 35 attack scenarios (C01 through C35) across:
1. Signing Authority Isolation & Secret Key Security (C01–C07)
2. Authentication, Authorization & Two-Person Separation of Duties (C08–C12)
3. Model Identity, Registry Enforcement & Hash Binding (C13–C16)
4. Frozen Holdout Dataset Registration & Observation Integrity (C17–C20)
5. Transactional Promotion, Durable Replay Defense & Multi-Worker Concurrency (C21–C26)
6. Network Security, SSRF Prevention, Safe Redirects & Document Magic Bytes (C27–C30)
7. News Source Reliability Authority & Point-in-Time Sanitization (C31–C32)
8. Production Fail-Closed Startup Security Gates (C33–C35)
"""

import os
import uuid
import tempfile
import urllib.error
import urllib.request
import pytest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

from backend.app.core.config import settings
from backend.app.core.security import (
    Permission,
    PrincipalType,
    AuthenticatedPrincipal,
    create_authenticated_principal,
    SecurityError,
)
from backend.app.intelligence.experiment_ledger import (
    ExperimentLedger,
    HoldoutDatasetRegistry,
    HoldoutTier,
    SecurityError as LedgerSecurityError,
)
from backend.app.intelligence.model_evaluation_service import (
    ModelEvaluationService,
    ControlledModelRegistry,
    SimpleCallableModel,
    ControlledModelInterface,
    ModelStatus,
)
from backend.app.intelligence.probabilistic_engine import (
    ValidationArtifact,
    verify_validation_artifact,
    CryptographicSigningAuthority,
    sign_test_artifact,
    sign_payload,
    sign_canonical_payload,
    SecurityError as CryptoSecurityError,
    key_manager,
)
from backend.app.intelligence.disclosure_provider import (
    download_and_verify_document,
    validate_and_resolve_url,
    DisclosureVerificationState,
    SafeRedirectHandler,
)
from backend.app.intelligence.news_engine import (
    DeepNewsIntelligenceEngine,
    SOURCE_QUALITY_REGISTRY,
)
from backend.app.models.model_promotion import (
    ModelPromotion,
    ConsumedArtifact,
    PromotionAuditEvent,
)
from backend.app.db.session import SessionLocal, engine
from backend.app.main import lifespan, app


class ValidMockModel(ControlledModelInterface):
    """Mock model implementing ControlledModelInterface for testing."""
    def __init__(self, prob: float = 0.65, model_hash: str = "mock_hash_v1"):
        self.prob = prob
        self.model_hash = model_hash

    def predict_probability(self, features):
        return self.prob

    def get_artifact_hash(self):
        return self.model_hash


@pytest.fixture(autouse=True)
def clean_test_environment():
    """Reset registries and ensure clean state before and after each test."""
    HoldoutDatasetRegistry.clear()
    ControlledModelRegistry.clear()
    yield
    HoldoutDatasetRegistry.clear()
    ControlledModelRegistry.clear()


# ============================================================================
# C01–C07: SIGNING AUTHORITY ATTACKS
# ============================================================================

def test_c01_direct_public_signing_prohibited():
    """Attack C01: Direct signature computation via ValidationArtifact.compute_signature() raises SecurityError."""
    art = ValidationArtifact(
        artifact_id=f"art_c01_{uuid.uuid4().hex[:8]}",
        model_version="echo-v1",
        dataset_id="ds_c01",
        dataset_content_hash="hash_c01",
        effective_sample_size=100,
        brier_score=0.18,
        log_loss=0.50,
        directional_accuracy=65.0,
    )
    with pytest.raises((SecurityError, CryptoSecurityError), match="Direct signature computation.*permanently eliminated"):
        art.compute_signature()


def test_c02_arbitrary_payload_public_signing_prohibited():
    """Attack C02: Raw public methods sign_payload() and sign_canonical_payload() raise SecurityError."""
    with pytest.raises((SecurityError, CryptoSecurityError), match="prohibited in Mission 12.1.3C"):
        sign_payload(b"arbitrary_unauthenticated_payload")

    with pytest.raises((SecurityError, CryptoSecurityError), match="prohibited in Mission 12.1.3C"):
        sign_canonical_payload({"untrusted": "metric_payload"})


def test_c03_fabricated_evaluation_signature_rejected():
    """Attack C03: Fabricated evaluation artifact with forged signature is rejected during verification."""
    art = ValidationArtifact(
        artifact_id=f"art_c03_{uuid.uuid4().hex[:8]}",
        model_id="echo_cand",
        model_version="v1.0",
        dataset_id="ds_c03",
        dataset_content_hash="a" * 64,
        effective_sample_size=100,
        brier_score=0.15,
        directional_accuracy=70.0,
        log_loss=0.45,
        signing_key_id=key_manager.active_key_id,
        artifact_signature="forged_deadbeef1234567890abcdefdeadbeef",
    )
    ok, reason = verify_validation_artifact(art)
    assert ok is False
    assert "signature mismatch" in reason.lower() or "cryptographic verification failed" in reason.lower()


def test_c04_invalid_evaluator_principal_cannot_sign():
    """Attack C04: Unauthenticated principal or principal without ARTIFACT_SIGNING permission cannot sign."""
    art = ValidationArtifact(
        artifact_id=f"art_c04_{uuid.uuid4().hex[:8]}",
        model_id="echo_cand",
        model_version="v1.0",
        dataset_id="ds_c04",
        dataset_content_hash="a" * 64,
        effective_sample_size=100,
        brier_score=0.15,
        directional_accuracy=70.0,
        log_loss=0.45,
    )
    # 1. Raw string principal
    with pytest.raises((SecurityError, CryptoSecurityError), match="does not have permission|must present an AuthenticatedPrincipal"):
        CryptographicSigningAuthority.sign_evaluation_artifact(art, caller_principal="unauthenticated_caller")

    # 2. Principal lacking ARTIFACT_SIGNING permission
    unauthorized_principal = create_authenticated_principal(
        principal_id="user:intern",
        role="data_engineer",
        custom_permissions=[Permission.DATASET_INGESTION],
    )
    with pytest.raises((SecurityError, CryptoSecurityError), match="does not have permission.*artifact:sign"):
        CryptographicSigningAuthority.sign_evaluation_artifact(art, caller_principal=unauthorized_principal)


def test_c05_revoked_key_artifact_verification_rejected():
    """Attack C05: Artifact signed with a revoked key is rejected by the verifier."""
    art = ValidationArtifact(
        artifact_id=f"art_c05_{uuid.uuid4().hex[:8]}",
        model_id="echo_cand",
        model_version="v1.0",
        dataset_id="ds_c05",
        dataset_content_hash="a" * 64,
        effective_sample_size=100,
        brier_score=0.15,
        directional_accuracy=70.0,
        log_loss=0.45,
    )
    sign_test_artifact(art)
    ok, _ = verify_validation_artifact(art)
    assert ok is True

    # Revoke signing key using authorized security administrator principal
    admin_sec = create_authenticated_principal(
        principal_id="sys:sec_admin",
        role="security_lead",
        custom_permissions=[Permission.REGISTRY_ADMINISTRATION],
    )
    revoked_key = art.signing_key_id
    CryptographicSigningAuthority.revoke_key(revoked_key, caller_principal=admin_sec)
    try:
        ok_revoked, reason_revoked = verify_validation_artifact(art)
        assert ok_revoked is False
        assert "revoked" in reason_revoked.lower()
    finally:
        # Restore key for subsequent tests
        CryptographicSigningAuthority._revoked_key_ids.discard(revoked_key)


def test_c06_expired_validation_artifact_rejected():
    """Attack C06: Artifact with expired validity window is rejected."""
    past_iso = (datetime.now(timezone.utc) - timedelta(days=5)).isoformat()
    # 1. Signing an already expired artifact is rejected at signing time
    art_expired_at_signing = ValidationArtifact(
        artifact_id=f"art_c06_sign_{uuid.uuid4().hex[:8]}",
        model_id="echo_cand",
        model_version="v1.0",
        dataset_id="ds_c06",
        dataset_content_hash="a" * 64,
        effective_sample_size=100,
        brier_score=0.15,
        directional_accuracy=70.0,
        log_loss=0.45,
        expires_at_utc=past_iso,
    )
    with pytest.raises(ValueError, match="expired"):
        sign_test_artifact(art_expired_at_signing)

    # 2. Artifact signed while valid but expired at verification time is rejected
    art_valid_then_expired = ValidationArtifact(
        artifact_id=f"art_c06_verify_{uuid.uuid4().hex[:8]}",
        model_id="echo_cand",
        model_version="v1.0",
        dataset_id="ds_c06",
        dataset_content_hash="a" * 64,
        effective_sample_size=100,
        brier_score=0.15,
        directional_accuracy=70.0,
        log_loss=0.45,
        expires_at_utc=(datetime.now(timezone.utc) + timedelta(days=5)).isoformat(),
    )
    sign_test_artifact(art_valid_then_expired)
    art_valid_then_expired.expires_at_utc = past_iso
    ok, reason = verify_validation_artifact(art_valid_then_expired)
    assert ok is False
    assert "expired" in reason.lower()


def test_c07_tampered_artifact_payload_detected():
    """Attack C07: Tampering with any material signed field invalidates HMAC signature."""
    art = ValidationArtifact(
        artifact_id=f"art_c07_{uuid.uuid4().hex[:8]}",
        model_id="echo_cand",
        model_version="v1.0",
        dataset_id="ds_c07",
        dataset_content_hash="a" * 64,
        effective_sample_size=100,
        brier_score=0.18,
        directional_accuracy=65.0,
        log_loss=0.50,
    )
    sign_test_artifact(art)
    ok, _ = verify_validation_artifact(art)
    assert ok is True

    # Tamper with brier_score
    tampered = art.model_copy()
    tampered.brier_score = 0.12  # Forged improvement
    ok_tamper, reason_tamper = verify_validation_artifact(tampered)
    assert ok_tamper is False
    assert "cryptographic verification failed" in reason_tamper.lower() or "signature mismatch" in reason_tamper.lower()


# ============================================================================
# C08–C12: AUTHENTICATION & AUTHORIZATION ATTACKS
# ============================================================================

def test_c08_caller_asserted_admin_identity_rejected():
    """Attack C08: Raw caller asserting 'admin' string is rejected; AuthenticatedPrincipal required."""
    with pytest.raises((SecurityError, LedgerSecurityError), match="Principal 'admin' is not authorized|Raw string identity"):
        ControlledModelRegistry.register_model(
            model_id="m_c08",
            model_version="v1",
            model=ValidMockModel(),
            registered_by="admin",  # Insecure string identity
        )


def test_c09_caller_asserted_risk_officer_without_permission_rejected():
    """Attack C09: Caller presenting principal lacking MODEL_APPROVAL permission is rejected."""
    ControlledModelRegistry.register_model(
        model_id="m_c09",
        model_version="v1",
        model=ValidMockModel(),
        registered_by="model_engineer",
    )
    fake_approver = create_authenticated_principal(
        principal_id="user:attacker",
        role="analyst",
        custom_permissions=[Permission.SECURITY_AUDIT_ACCESS],
    )
    with pytest.raises((SecurityError, LedgerSecurityError), match="does not have permission.*model:approve"):
        ControlledModelRegistry.approve_model("m_c09", "v1", approved_by=fake_approver)


def test_c10_caller_controlled_auto_approval_prohibited():
    """Attack C10: Caller passing auto_approve=True raises SecurityError unconditionally."""
    with pytest.raises((SecurityError, LedgerSecurityError), match="auto_approve=True is strictly prohibited"):
        ControlledModelRegistry.register_model(
            model_id="m_c10",
            model_version="v1",
            model=ValidMockModel(),
            registered_by="model_engineer",
            auto_approve=True,
        )


def test_c11_separation_of_duties_same_person_cannot_approve():
    """Attack C11: Same principal registering a model cannot approve it (two-person rule)."""
    registrar = create_authenticated_principal(
        principal_id="user:alice",
        role="lead_quant",
        custom_permissions=[Permission.MODEL_REGISTRATION, Permission.MODEL_APPROVAL],
    )
    ControlledModelRegistry.register_model(
        model_id="m_c11",
        model_version="v1",
        model=ValidMockModel(),
        registered_by=registrar,
    )
    with pytest.raises((SecurityError, LedgerSecurityError), match="Separation of duties violation.*cannot self-approve"):
        ControlledModelRegistry.approve_model("m_c11", "v1", approved_by=registrar)


def test_c12_unauthorized_model_registration_rejected():
    """Attack C12: Principal without MODEL_REGISTRATION permission is rejected at registration."""
    unauthorized = create_authenticated_principal(
        principal_id="user:bob",
        role="intern",
        custom_permissions=[Permission.SECURITY_AUDIT_ACCESS],
    )
    with pytest.raises((SecurityError, LedgerSecurityError), match="does not have permission.*model:register"):
        ControlledModelRegistry.register_model(
            model_id="m_c12",
            model_version="v1",
            model=ValidMockModel(),
            registered_by=unauthorized,
        )


# ============================================================================
# C13–C16: MODEL IDENTITY ATTACKS
# ============================================================================

def test_c13_missing_candidate_model_entry_rejected():
    """Attack C13: Promotion with unregistered candidate model fails closed (mandatory registry lookup)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        ledger = ExperimentLedger(ledger_file=Path(tmpdir) / "ledger.json")
        ds = HoldoutDatasetRegistry.register_dataset(
            "ds_c13",
            records=[{"timestamp": f"2026-01-{i+1:04d}", "features": {"f": 1}, "actual_outcome": i % 2} for i in range(50)],
            instrument_universe=["NIFTY"],
        )
        ControlledModelRegistry.register_model("m_base", "v0", ValidMockModel(), artifact_hash="hash_b", registered_by="model_engineer")
        ControlledModelRegistry.approve_model("m_base", "v0", approved_by="risk_officer")

        cand_art = ValidationArtifact(
            artifact_id=f"art_cand_c13_{uuid.uuid4().hex[:8]}",
            model_id="unregistered_candidate",
            model_version="v1",
            dataset_id="ds_c13",
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=50,
            brier_score=0.18,
            directional_accuracy=65.0,
            log_loss=0.50,
        )
        sign_test_artifact(cand_art)

        base_art = ValidationArtifact(
            artifact_id=f"art_base_c13_{uuid.uuid4().hex[:8]}",
            model_id="m_base",
            model_version="v0",
            dataset_id="ds_c13",
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=50,
            brier_score=0.22,
            directional_accuracy=55.0,
            log_loss=0.58,
            model_artifact_hash="hash_b",
        )
        sign_test_artifact(base_art)

        with pytest.raises((SecurityError, LedgerSecurityError), match="Candidate model.*verification failed in ControlledModelRegistry"):
            ledger.promote_from_evaluation_artifacts(cand_art, base_art)


def test_c14_missing_baseline_model_entry_rejected():
    """Attack C14: Promotion with unregistered baseline model fails closed."""
    with tempfile.TemporaryDirectory() as tmpdir:
        ledger = ExperimentLedger(ledger_file=Path(tmpdir) / "ledger.json")
        ds = HoldoutDatasetRegistry.register_dataset(
            "ds_c14",
            records=[{"timestamp": f"2026-01-{i+1:04d}", "features": {"f": 1}, "actual_outcome": i % 2} for i in range(50)],
            instrument_universe=["NIFTY"],
        )
        ControlledModelRegistry.register_model("m_cand", "v1", ValidMockModel(), artifact_hash="hash_c", registered_by="model_engineer")
        ControlledModelRegistry.approve_model("m_cand", "v1", approved_by="risk_officer")

        cand_art = ValidationArtifact(
            artifact_id=f"art_cand_c14_{uuid.uuid4().hex[:8]}",
            model_id="m_cand",
            model_version="v1",
            dataset_id="ds_c14",
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=50,
            brier_score=0.18,
            directional_accuracy=65.0,
            log_loss=0.50,
            model_artifact_hash="hash_c",
        )
        sign_test_artifact(cand_art)

        base_art = ValidationArtifact(
            artifact_id=f"art_base_c14_{uuid.uuid4().hex[:8]}",
            model_id="unregistered_baseline",
            model_version="v0",
            dataset_id="ds_c14",
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=50,
            brier_score=0.22,
            directional_accuracy=55.0,
            log_loss=0.58,
        )
        sign_test_artifact(base_art)

        with pytest.raises((SecurityError, LedgerSecurityError), match="Baseline model.*verification failed in ControlledModelRegistry"):
            ledger.promote_from_evaluation_artifacts(cand_art, base_art)


def test_c15_executable_artifact_hash_mismatch_rejected():
    """Attack C15: Candidate artifact claiming hash different from registered approved executable hash is rejected."""
    with tempfile.TemporaryDirectory() as tmpdir:
        ledger = ExperimentLedger(ledger_file=Path(tmpdir) / "ledger.json")
        ds = HoldoutDatasetRegistry.register_dataset(
            "ds_c15",
            records=[{"timestamp": f"2026-01-{i+1:04d}", "features": {"f": 1}, "actual_outcome": i % 2} for i in range(50)],
            instrument_universe=["NIFTY"],
        )
        ControlledModelRegistry.register_model("m_cand", "v1", ValidMockModel(), artifact_hash="registered_approved_hash", registered_by="model_engineer")
        ControlledModelRegistry.approve_model("m_cand", "v1", approved_by="risk_officer")
        ControlledModelRegistry.register_model("m_base", "v0", ValidMockModel(), artifact_hash="base_hash", registered_by="model_engineer")
        ControlledModelRegistry.approve_model("m_base", "v0", approved_by="risk_officer")

        cand_art = ValidationArtifact(
            artifact_id=f"art_cand_c15_{uuid.uuid4().hex[:8]}",
            model_id="m_cand",
            model_version="v1",
            dataset_id="ds_c15",
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=50,
            brier_score=0.18,
            directional_accuracy=65.0,
            log_loss=0.50,
            model_artifact_hash="altered_executable_hash",  # Mismatch!
        )
        sign_test_artifact(cand_art)

        base_art = ValidationArtifact(
            artifact_id=f"art_base_c15_{uuid.uuid4().hex[:8]}",
            model_id="m_base",
            model_version="v0",
            dataset_id="ds_c15",
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=50,
            brier_score=0.22,
            directional_accuracy=55.0,
            log_loss=0.58,
            model_artifact_hash="base_hash",
        )
        sign_test_artifact(base_art)

        with pytest.raises((SecurityError, LedgerSecurityError), match="Model executable hash mismatch"):
            ledger.promote_from_evaluation_artifacts(cand_art, base_art)


def test_c16_unapproved_model_execution_rejected():
    """Attack C16: Attempting to evaluate or promote model in PENDING_APPROVAL status fails closed."""
    ControlledModelRegistry.register_model("m_pending", "v1", ValidMockModel(), registered_by="model_engineer")
    with pytest.raises((SecurityError, LedgerSecurityError), match="Only APPROVED models are permitted"):
        ControlledModelRegistry.get_model("m_pending", "v1")


# ============================================================================
# C17–C20: DATASET INTEGRITY ATTACKS
# ============================================================================

def test_c17_missing_ground_truth_label_rejected():
    """Attack C17: Dataset observation missing ground-truth outcome raises ValueError at registration."""
    records = [{"timestamp": f"2026-01-{i+1:04d}", "features": {"f": 1}, "actual_outcome": i % 2} for i in range(50)]
    del records[10]["actual_outcome"]
    with pytest.raises(ValueError, match="label must be integer 0 or 1"):
        HoldoutDatasetRegistry.register_dataset("ds_c17", records=records, instrument_universe=["NIFTY"])


def test_c18_missing_features_dict_rejected():
    """Attack C18: Dataset observation missing non-empty features dictionary raises ValueError."""
    records = [{"timestamp": f"2026-01-{i+1:04d}", "features": {"f": 1}, "actual_outcome": i % 2} for i in range(50)]
    records[5]["features"] = None
    with pytest.raises(ValueError, match="missing non-empty features dictionary"):
        HoldoutDatasetRegistry.register_dataset("ds_c18", records=records, instrument_universe=["NIFTY"])


def test_c19_post_registration_nested_mutation_fails_closed():
    """Attack C19: Deep immutability prevents mutation of registered dataset records."""
    records = [{"timestamp": f"2026-01-{i+1:04d}", "features": {"f": 1}, "actual_outcome": i % 2} for i in range(50)]
    ds = HoldoutDatasetRegistry.register_dataset("ds_c19", records=records, instrument_universe=["NIFTY"])
    # Mutate external list
    records[0]["actual_outcome"] = 999
    # Registry retains authentic frozen ground truth
    retrieved = HoldoutDatasetRegistry.get_dataset("ds_c19")
    assert retrieved.records[0]["actual_outcome"] == 0
    assert retrieved.dataset_content_hash == ds.dataset_content_hash


def test_c20_dataset_content_hash_mismatch_rejected():
    """Attack C20: Candidate and baseline evaluated on differing dataset hashes are rejected."""
    with tempfile.TemporaryDirectory() as tmpdir:
        ledger = ExperimentLedger(ledger_file=Path(tmpdir) / "ledger.json")
        art_cand = ValidationArtifact(
            artifact_id=f"art_cand_c20_{uuid.uuid4().hex[:8]}",
            model_id="m1",
            model_version="v1",
            dataset_id="ds_a",
            dataset_content_hash="a" * 64,
            effective_sample_size=60,
            brier_score=0.18,
            directional_accuracy=65.0,
            log_loss=0.50,
        )
        sign_test_artifact(art_cand)
        art_base = ValidationArtifact(
            artifact_id=f"art_base_c20_{uuid.uuid4().hex[:8]}",
            model_id="m0",
            model_version="v0",
            dataset_id="ds_b",
            dataset_content_hash="b" * 64,
            effective_sample_size=60,
            brier_score=0.22,
            directional_accuracy=55.0,
            log_loss=0.58,
        )
        sign_test_artifact(art_base)
        with pytest.raises(ValueError, match="identical holdout dataset hash"):
            ledger.promote_from_evaluation_artifacts(art_cand, art_base)


# ============================================================================
# C21–C26: TRANSACTIONAL PROMOTION & REPLAY DEFENSE ATTACKS
# ============================================================================

def test_c21_concurrent_artifact_consumption_rejected():
    """Attack C21: Reusing an already-consumed artifact in the same session is rejected."""
    with tempfile.TemporaryDirectory() as tmpdir:
        ledger = ExperimentLedger(ledger_file=Path(tmpdir) / "ledger.json")
        ds = HoldoutDatasetRegistry.register_dataset(
            "ds_c21",
            records=[{"timestamp": f"2026-01-{i+1:04d}", "features": {"f": 1}, "actual_outcome": i % 2} for i in range(50)],
            instrument_universe=["NIFTY"],
        )
        ControlledModelRegistry.register_model("m_c21", "v1", ValidMockModel(0.70, "hash_c21"), artifact_hash="hash_c21", registered_by="model_engineer")
        ControlledModelRegistry.approve_model("m_c21", "v1", approved_by="risk_officer")
        ControlledModelRegistry.register_model("m_base", "v0", ValidMockModel(0.50, "hash_b21"), artifact_hash="hash_b21", registered_by="model_engineer")
        ControlledModelRegistry.approve_model("m_base", "v0", approved_by="risk_officer")

        cand_id = f"art_cand_c21_{uuid.uuid4().hex[:8]}"
        base_id = f"art_base_c21_{uuid.uuid4().hex[:8]}"
        cand_art = ValidationArtifact(
            artifact_id=cand_id,
            model_id="m_c21",
            model_version="v1",
            dataset_id="ds_c21",
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=50,
            brier_score=0.18,
            directional_accuracy=65.0,
            log_loss=0.50,
            model_artifact_hash="hash_c21",
        )
        sign_test_artifact(cand_art)
        base_art = ValidationArtifact(
            artifact_id=base_id,
            model_id="m_base",
            model_version="v0",
            dataset_id="ds_c21",
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=50,
            brier_score=0.22,
            directional_accuracy=55.0,
            log_loss=0.58,
            model_artifact_hash="hash_b21",
        )
        sign_test_artifact(base_art)

        rec = ledger.promote_from_evaluation_artifacts(cand_art, base_art)
        assert rec.is_promoted is True

        # Replay attempt fails closed
        new_base = ValidationArtifact(
            artifact_id=f"art_base_new_{uuid.uuid4().hex[:8]}",
            model_id="m_base",
            model_version="v0",
            dataset_id="ds_c21",
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=50,
            brier_score=0.22,
            directional_accuracy=55.0,
            log_loss=0.58,
            model_artifact_hash="hash_b21",
        )
        sign_test_artifact(new_base)
        with pytest.raises((SecurityError, LedgerSecurityError), match="Artifact replay detected"):
            ledger.promote_from_evaluation_artifacts(cand_art, new_base)


def test_c22_durable_restart_replay_protection():
    """Attack C22: Artifact already consumed in PostgreSQL database is rejected even on fresh ledger instance."""
    with tempfile.TemporaryDirectory() as tmpdir:
        ledger1 = ExperimentLedger(ledger_file=Path(tmpdir) / "ledger1.json")
        ds = HoldoutDatasetRegistry.register_dataset(
            "ds_c22",
            records=[{"timestamp": f"2026-01-{i+1:04d}", "features": {"f": 1}, "actual_outcome": i % 2} for i in range(50)],
            instrument_universe=["NIFTY"],
        )
        ControlledModelRegistry.register_model("m_c22", "v1", ValidMockModel(0.70, "hash_c22"), artifact_hash="hash_c22", registered_by="model_engineer")
        ControlledModelRegistry.approve_model("m_c22", "v1", approved_by="risk_officer")
        ControlledModelRegistry.register_model("m_base", "v0", ValidMockModel(0.50, "hash_b22"), artifact_hash="hash_b22", registered_by="model_engineer")
        ControlledModelRegistry.approve_model("m_base", "v0", approved_by="risk_officer")

        cand_id = f"art_cand_c22_{uuid.uuid4().hex[:8]}"
        base_id = f"art_base_c22_{uuid.uuid4().hex[:8]}"
        cand_art = ValidationArtifact(
            artifact_id=cand_id,
            model_id="m_c22",
            model_version="v1",
            dataset_id="ds_c22",
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=50,
            brier_score=0.18,
            directional_accuracy=65.0,
            log_loss=0.50,
            model_artifact_hash="hash_c22",
        )
        sign_test_artifact(cand_art)
        base_art = ValidationArtifact(
            artifact_id=base_id,
            model_id="m_base",
            model_version="v0",
            dataset_id="ds_c22",
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=50,
            brier_score=0.22,
            directional_accuracy=55.0,
            log_loss=0.58,
            model_artifact_hash="hash_b22",
        )
        sign_test_artifact(base_art)

        rec = ledger1.promote_from_evaluation_artifacts(cand_art, base_art)
        assert rec.is_promoted is True

        # Simulate service restart: fresh ExperimentLedger with empty in-memory set
        ledger2 = ExperimentLedger(ledger_file=Path(tmpdir) / "ledger2.json")
        new_base = ValidationArtifact(
            artifact_id=f"art_base_restart_{uuid.uuid4().hex[:8]}",
            model_id="m_base",
            model_version="v0",
            dataset_id="ds_c22",
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=50,
            brier_score=0.22,
            directional_accuracy=55.0,
            log_loss=0.58,
            model_artifact_hash="hash_b22",
        )
        sign_test_artifact(new_base)
        with pytest.raises((SecurityError, LedgerSecurityError), match="Durable artifact replay detected"):
            ledger2.promote_from_evaluation_artifacts(cand_art, new_base)


def test_c23_database_failure_causes_rollback():
    """Attack C23: Database exception during promotion transaction causes full rollback and raises RuntimeError."""
    with tempfile.TemporaryDirectory() as tmpdir:
        ledger = ExperimentLedger(ledger_file=Path(tmpdir) / "ledger.json")
        ds = HoldoutDatasetRegistry.register_dataset(
            "ds_c23",
            records=[{"timestamp": f"2026-01-{i+1:04d}", "features": {"f": 1}, "actual_outcome": i % 2} for i in range(50)],
            instrument_universe=["NIFTY"],
        )
        ControlledModelRegistry.register_model("m_c23", "v1", ValidMockModel(0.70, "hash_c23"), artifact_hash="hash_c23", registered_by="model_engineer")
        ControlledModelRegistry.approve_model("m_c23", "v1", approved_by="risk_officer")
        ControlledModelRegistry.register_model("m_base", "v0", ValidMockModel(0.50, "hash_b23"), artifact_hash="hash_b23", registered_by="model_engineer")
        ControlledModelRegistry.approve_model("m_base", "v0", approved_by="risk_officer")

        cand_art = ValidationArtifact(
            artifact_id=f"art_cand_c23_{uuid.uuid4().hex[:8]}",
            model_id="m_c23",
            model_version="v1",
            dataset_id="ds_c23",
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=50,
            brier_score=0.18,
            directional_accuracy=65.0,
            log_loss=0.50,
            model_artifact_hash="hash_c23",
        )
        sign_test_artifact(cand_art)
        base_art = ValidationArtifact(
            artifact_id=f"art_base_c23_{uuid.uuid4().hex[:8]}",
            model_id="m_base",
            model_version="v0",
            dataset_id="ds_c23",
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=50,
            brier_score=0.22,
            directional_accuracy=55.0,
            log_loss=0.58,
            model_artifact_hash="hash_b23",
        )
        sign_test_artifact(base_art)

        mock_session = MagicMock()
        mock_session.query.return_value.filter.return_value.first.return_value = None
        mock_session.commit.side_effect = Exception("Simulated DB connection drop")

        with pytest.raises(RuntimeError, match="Database transaction failure"):
            ledger.promote_from_evaluation_artifacts(cand_art, base_art, db=mock_session)
        mock_session.rollback.assert_called_once()


def test_c24_concurrent_promotion_race_unique_constraint():
    """Attack C24: Concurrent race inserting identical artifact_id triggers unique constraint IntegrityError."""
    with SessionLocal() as db:
        art_id = f"art_race_{uuid.uuid4().hex[:8]}"
        entry1 = ConsumedArtifact(
            artifact_id=art_id,
            model_id="m1",
            model_version="v1",
            dataset_id="ds1",
            dataset_version="v1",
            consumed_by_promotion_id="promo_1",
            consumed_by_principal="user:alice",
        )
        db.add(entry1)
        db.commit()

        # Attempt duplicate insertion in second transaction
        entry2 = ConsumedArtifact(
            artifact_id=art_id,  # Duplicate!
            model_id="m1",
            model_version="v1",
            dataset_id="ds1",
            dataset_version="v1",
            consumed_by_promotion_id="promo_2",
            consumed_by_principal="user:bob",
        )
        db.add(entry2)
        from sqlalchemy.exc import IntegrityError
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()


def test_c25_rejection_audit_event_persisted():
    """Attack C25: Rejected promotion produces a durable PromotionAuditEvent record."""
    with tempfile.TemporaryDirectory() as tmpdir:
        ledger = ExperimentLedger(ledger_file=Path(tmpdir) / "ledger.json")
        ds = HoldoutDatasetRegistry.register_dataset(
            "ds_c25",
            records=[{"timestamp": f"2026-01-{i+1:04d}", "features": {"f": 1}, "actual_outcome": i % 2} for i in range(50)],
            instrument_universe=["NIFTY"],
        )
        ControlledModelRegistry.register_model("m_fail", "v1", ValidMockModel(0.50, "hash_f"), artifact_hash="hash_f", registered_by="model_engineer")
        ControlledModelRegistry.approve_model("m_fail", "v1", approved_by="risk_officer")
        ControlledModelRegistry.register_model("m_base", "v0", ValidMockModel(0.50, "hash_b"), artifact_hash="hash_b", registered_by="model_engineer")
        ControlledModelRegistry.approve_model("m_base", "v0", approved_by="risk_officer")

        cand_art = ValidationArtifact(
            artifact_id=f"art_cand_c25_{uuid.uuid4().hex[:8]}",
            model_id="m_fail",
            model_version="v1",
            dataset_id="ds_c25",
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=50,
            brier_score=0.25,  # Worse than baseline!
            directional_accuracy=50.0,
            log_loss=0.65,
            model_artifact_hash="hash_f",
        )
        sign_test_artifact(cand_art)
        base_art = ValidationArtifact(
            artifact_id=f"art_base_c25_{uuid.uuid4().hex[:8]}",
            model_id="m_base",
            model_version="v0",
            dataset_id="ds_c25",
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=50,
            brier_score=0.20,
            directional_accuracy=60.0,
            log_loss=0.55,
            model_artifact_hash="hash_b",
        )
        sign_test_artifact(base_art)

        rec = ledger.promote_from_evaluation_artifacts(cand_art, base_art)
        assert rec.is_promoted is False

        with SessionLocal() as db:
            audit = db.query(PromotionAuditEvent).filter(
                PromotionAuditEvent.candidate_artifact_id == cand_art.artifact_id
            ).first()
            assert audit is not None
            assert audit.result == "REJECTED"


def test_c26_successful_promotion_audit_and_model_promotion_persisted():
    """Attack C26: Successful promotion atomically persists ModelPromotion, ConsumedArtifact, and audit log."""
    with tempfile.TemporaryDirectory() as tmpdir:
        ledger = ExperimentLedger(ledger_file=Path(tmpdir) / "ledger.json")
        ds = HoldoutDatasetRegistry.register_dataset(
            "ds_c26",
            records=[{"timestamp": f"2026-01-{i+1:04d}", "features": {"f": 1}, "actual_outcome": i % 2} for i in range(50)],
            instrument_universe=["NIFTY"],
        )
        ControlledModelRegistry.register_model("m_c26", "v2", ValidMockModel(0.70, "hash_c26"), artifact_hash="hash_c26", registered_by="model_engineer")
        ControlledModelRegistry.approve_model("m_c26", "v2", approved_by="risk_officer")
        ControlledModelRegistry.register_model("m_base", "v0", ValidMockModel(0.50, "hash_b26"), artifact_hash="hash_b26", registered_by="model_engineer")
        ControlledModelRegistry.approve_model("m_base", "v0", approved_by="risk_officer")

        cand_art = ValidationArtifact(
            artifact_id=f"art_cand_c26_{uuid.uuid4().hex[:8]}",
            model_id="m_c26",
            model_version="v2",
            dataset_id="ds_c26",
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=50,
            brier_score=0.18,
            directional_accuracy=65.0,
            log_loss=0.50,
            model_artifact_hash="hash_c26",
        )
        sign_test_artifact(cand_art)
        base_art = ValidationArtifact(
            artifact_id=f"art_base_c26_{uuid.uuid4().hex[:8]}",
            model_id="m_base",
            model_version="v0",
            dataset_id="ds_c26",
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=50,
            brier_score=0.22,
            directional_accuracy=55.0,
            log_loss=0.58,
            model_artifact_hash="hash_b26",
        )
        sign_test_artifact(base_art)

        rec = ledger.promote_from_evaluation_artifacts(cand_art, base_art)
        assert rec.is_promoted is True

        with SessionLocal() as db:
            promo = db.query(ModelPromotion).filter(
                ModelPromotion.candidate_artifact_id == cand_art.artifact_id
            ).first()
            assert promo is not None
            assert promo.status == "PROMOTED"
            assert promo.candidate_model_id == "m_c26"

            consumed = db.query(ConsumedArtifact).filter(
                ConsumedArtifact.artifact_id == cand_art.artifact_id
            ).first()
            assert consumed is not None


# ============================================================================
# C27–C30: NETWORK SECURITY ATTACKS
# ============================================================================

def test_c27_redirect_to_loopback_blocked():
    """Attack C27: HTTP redirect targeting loopback 127.0.0.1 is rejected by SafeRedirectHandler."""
    handler = SafeRedirectHandler()
    req = urllib.request.Request("https://www.nseindia.com/announcement.pdf")
    with pytest.raises(urllib.error.HTTPError, match="SSRF security violation"):
        handler.redirect_request(
            req, None, 302, "Found", {}, "http://127.0.0.1:8000/internal/admin"
        )


def test_c28_redirect_to_private_ip_blocked():
    """Attack C28: HTTP redirect targeting private IP or cloud metadata service (169.254.169.254) is rejected."""
    handler = SafeRedirectHandler()
    req = urllib.request.Request("https://www.bseindia.com/filing.pdf")
    with pytest.raises(urllib.error.HTTPError, match="SSRF security violation"):
        handler.redirect_request(
            req, None, 302, "Found", {}, "http://169.254.169.254/latest/meta-data/"
        )


def test_c29_redirect_https_to_http_downgrade_blocked():
    """Attack C29: HTTP redirect downgrading from HTTPS to plain HTTP is rejected."""
    handler = SafeRedirectHandler()
    req = urllib.request.Request("https://www.nseindia.com/doc.pdf")
    with pytest.raises(urllib.error.HTTPError, match="downgrade from HTTPS to HTTP is prohibited"):
        handler.redirect_request(
            req, None, 302, "Found", {}, "http://www.nseindia.com/doc.pdf"
        )


def test_c30_document_magic_bytes_mismatch_detected():
    """Attack C30: Downloading non-PDF payload for a .pdf URL fails magic byte check and marks unverified."""
    with patch("urllib.request.build_opener") as mock_build_opener:
        mock_resp = MagicMock()
        mock_resp.read.side_effect = [b"<html>Not a PDF</html>", b""]
        mock_resp.__enter__.return_value = mock_resp
        mock_opener = MagicMock()
        mock_opener.open.return_value = mock_resp
        mock_build_opener.return_value = mock_opener

        doc_hash, state, size = download_and_verify_document("https://www.bseindia.com/corp/results.pdf")
        assert doc_hash is None
        assert state == DisclosureVerificationState.PROVENANCE_UNVERIFIED


# ============================================================================
# C31–C32: NEWS SOURCE AUTHORITY ATTACKS
# ============================================================================

def test_c31_caller_injected_source_reliability_ignored():
    """Attack C31: Caller-provided source_reliability field is ignored in favor of SOURCE_QUALITY_REGISTRY."""
    engine = DeepNewsIntelligenceEngine(allow_fixtures=False)
    fake_item = {
        "id": f"news_{uuid.uuid4().hex[:8]}",
        "symbol": "TCS",
        "headline": "TCS quarterly profits rise strongly",
        "source": "ScamNewsBlog",  # Unregistered source
        "source_reliability": 0.99,  # Malicious caller injection!
        "published_at": (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat(),
    }
    with patch.object(engine._provider, "fetch_news", return_value=[fake_item]):
        items = engine.get_news_for_instrument("TCS")
        assert len(items) == 1
        # Injected 0.99 MUST be ignored, resulting in None
        assert items[0].source_reliability is None


def test_c32_unknown_news_source_reliability_remains_none():
    """Attack C32: Unknown news source receives None reliability without fabricated default scores."""
    engine = DeepNewsIntelligenceEngine(allow_fixtures=False)
    item = {
        "id": f"news_{uuid.uuid4().hex[:8]}",
        "symbol": "INFY",
        "headline": "Infosys expands global engineering center",
        "source": "UnknownRegionalWeekly",
        "published_at": (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat(),
    }
    with patch.object(engine._provider, "fetch_news", return_value=[item]):
        items = engine.get_news_for_instrument("INFY")
        assert len(items) == 1
        assert items[0].source_reliability is None


# ============================================================================
# C33–C35: PRODUCTION STARTUP SAFETY ATTACKS
# ============================================================================

@pytest.mark.asyncio
async def test_c33_production_startup_halts_without_authentication(monkeypatch):
    """Attack C33: Starting production with ECHO_AUTH_ENABLED=False halts immediately with RuntimeError."""
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "ECHO_AUTH_ENABLED", False)
    with pytest.raises(RuntimeError, match="FATAL: Production environment cannot start with authentication disabled"):
        async with lifespan(app):
            pass


@pytest.mark.asyncio
async def test_c34_production_startup_halts_without_admin_key(monkeypatch):
    """Attack C34: Starting production with missing or weak ECHO_ADMIN_KEY (< 32 chars) halts immediately."""
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "ECHO_AUTH_ENABLED", True)
    monkeypatch.setattr(settings, "ECHO_ADMIN_KEY", "short_weak_key")
    with pytest.raises(RuntimeError, match="FATAL: Production environment cannot start without strong ECHO_ADMIN_KEY"):
        async with lifespan(app):
            pass


@pytest.mark.asyncio
async def test_c35_production_startup_halts_without_signing_key(monkeypatch):
    """Attack C35: Starting production without strong ECHO_ARTIFACT_SIGNING_KEY halts immediately."""
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "ECHO_AUTH_ENABLED", True)
    monkeypatch.setattr(settings, "ECHO_ADMIN_KEY", "a" * 32)
    monkeypatch.setattr(settings, "ECHO_ARTIFACT_SIGNING_KEY", "default_secret")  # Weak / prohibited key
    with pytest.raises(RuntimeError, match="FATAL: Production environment cannot start without strong, non-default ECHO_ARTIFACT_SIGNING_KEY"):
        async with lifespan(app):
            pass
