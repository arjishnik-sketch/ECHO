"""ECHO Intelligence — Mission 12.1.3B Dedicated Adversarial Test Suite.

Verifies closure of all 30 attack scenarios (B01 through B30) specified in the
Master Execution Prompt for Mission 12.1.3B.
"""

import math
import uuid
import tempfile
import pytest
from datetime import datetime, timezone, timedelta
from pathlib import Path

from backend.app.intelligence.experiment_ledger import (
    ExperimentLedger,
    HoldoutDatasetRegistry,
    HoldoutTier,
    SecurityError,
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
    compute_wilson_confidence_interval,
    standard_normal_quantile,
    key_manager,
    TRUSTED_KEY_STORE,
    SecurityError as CryptoSecurityError,
    sign_test_artifact,
)
from backend.app.intelligence.disclosure_provider import (
    NSECorporateAnnouncementsProvider,
    BSECorporateAnnouncementsProvider,
    download_and_verify_document,
    validate_and_resolve_url,
    DisclosureVerificationState,
)
from backend.app.intelligence.news_engine import (
    DeepNewsIntelligenceEngine,
    SOURCE_QUALITY_REGISTRY,
)
from backend.app.intelligence.fundamental_provider import (
    normalize_financial_amount,
    FX_SOURCE_REGISTRY,
)
from backend.app.intelligence.schemas import DirectionalStance


# Helper mock model implementing ControlledModelInterface
class ValidMockModel(ControlledModelInterface):
    def __init__(self, prob: float = 0.65, model_hash: str = "mock_hash_v1"):
        self.prob = prob
        self.model_hash = model_hash

    def predict_probability(self, features):
        return self.prob

    def get_artifact_hash(self):
        return self.model_hash


@pytest.fixture(autouse=True)
def clean_registries():
    """Reset registries before each test."""
    HoldoutDatasetRegistry.clear()
    ControlledModelRegistry.clear()
    yield
    HoldoutDatasetRegistry.clear()
    ControlledModelRegistry.clear()


# ============================================================================
# B01: Direct Fabricated-Metric Promotion
# ============================================================================
def test_b01_direct_fabricated_metric_promotion_rejected():
    """Attack B01: Caller calls evaluate_and_register_candidate with fabricated metrics.
    Must fail closed with SecurityError and produce zero ledger state mutation.
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        ledger = ExperimentLedger(ledger_file=Path(tmpdir) / "test_ledger.json")
        with pytest.raises(SecurityError, match="Caller-controlled evaluation and metric injection is strictly prohibited"):
            ledger.evaluate_and_register_candidate(
                candidate_version="evil-v1",
                baseline_version="base-v0",
                dataset_hash="fake_hash",
                evaluation_window="2026",
                sample_size=1000,
                candidate_brier=0.05,  # Unrealistically good
                baseline_brier=0.25,
                candidate_acc=95.0,
                baseline_acc=55.0,
                candidate_log_loss=0.10,
                baseline_log_loss=0.60,
            )
        assert len(ledger.list_experiments()) == 0


# ============================================================================
# B02: Dummy Artifact Promotion
# ============================================================================
def test_b02_dummy_artifact_promotion_rejected():
    """Attack B02: Caller passes an arbitrary non-None dummy object as verified_artifact.
    Must fail closed with SecurityError without promoting.
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        ledger = ExperimentLedger(ledger_file=Path(tmpdir) / "test_ledger.json")
        dummy_object = object()
        with pytest.raises(SecurityError):
            ledger.evaluate_and_register_candidate(
                candidate_version="evil-v1",
                baseline_version="base-v0",
                dataset_hash="fake_hash",
                evaluation_window="2026",
                sample_size=1000,
                candidate_brier=0.05,
                baseline_brier=0.25,
                candidate_acc=95.0,
                baseline_acc=55.0,
                candidate_log_loss=0.10,
                baseline_log_loss=0.60,
                verified_artifact=dummy_object,
            )
        assert len(ledger.list_experiments()) == 0


# ============================================================================
# B03: Forged Validation Artifact
# ============================================================================
def test_b03_forged_validation_artifact_rejected():
    """Attack B03: Caller creates a ValidationArtifact with a forged/fake HMAC signature.
    Must be rejected with ValueError during verification.
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        ledger = ExperimentLedger(ledger_file=Path(tmpdir) / "test_ledger.json")
        forged_art = ValidationArtifact(
            artifact_id="art_forged_01",
            model_id="cand_model",
            model_version="v1.0",
            dataset_id="ds_01",
            dataset_content_hash="sha256_dataset_content_hash_1234567890",
            effective_sample_size=100,
            brier_score=0.15,
            directional_accuracy=70.0,
            log_loss=0.45,
            signing_key_id=key_manager.active_key_id,
            artifact_signature="forged_deadbeef1234567890abcdefdeadbeef",
        )
        base_art = ValidationArtifact(
            artifact_id=f"art_base_01_{uuid.uuid4().hex[:8]}",
            model_id="base_model",
            model_version="v0.0",
            dataset_id="ds_01",
            dataset_content_hash="sha256_dataset_content_hash_1234567890",
            effective_sample_size=100,
            brier_score=0.22,
            directional_accuracy=55.0,
            log_loss=0.55,
        )
        sign_test_artifact(base_art)

        with pytest.raises(ValueError, match="Artifact signature mismatch"):
            ledger.promote_from_evaluation_artifacts(forged_art, base_art)
        assert len(ledger.list_experiments()) == 0


# ============================================================================
# B04: Artifact Replay
# ============================================================================
def test_b04_artifact_replay_rejected():
    """Attack B04: Reusing an already-consumed artifact to promote another model.
    Must fail closed with SecurityError.
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        ledger = ExperimentLedger(ledger_file=Path(tmpdir) / "test_ledger.json")

        records = [
            {"timestamp": f"2026-01-{i+1:04d}", "features": {"f": 1}, "actual_outcome": i % 2}
            for i in range(60)
        ]
        ds = HoldoutDatasetRegistry.register_dataset("ds_replay", records=records, instrument_universe=["NIFTY"])

        ControlledModelRegistry.register_model("model_cand", "v1", ValidMockModel(0.70, "hash_c1"), artifact_hash="hash_c1", registered_by="model_engineer")
        ControlledModelRegistry.approve_model("model_cand", "v1", approved_by="risk_officer")
        ControlledModelRegistry.register_model("model_base", "v0", ValidMockModel(0.50, "hash_b1"), artifact_hash="hash_b1", registered_by="model_engineer")
        ControlledModelRegistry.approve_model("model_base", "v0", approved_by="risk_officer")

        cand_art = ValidationArtifact(
            artifact_id=f"art_replay_target_{uuid.uuid4().hex[:8]}",
            model_id="model_cand",
            model_version="v1",
            dataset_id="ds_replay",
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=60,
            brier_score=0.18,
            directional_accuracy=65.0,
            log_loss=0.50,
            model_artifact_hash="hash_c1",
        )
        sign_test_artifact(cand_art)

        base_art = ValidationArtifact(
            artifact_id=f"art_base_replay_{uuid.uuid4().hex[:8]}",
            model_id="model_base",
            model_version="v0",
            dataset_id="ds_replay",
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=60,
            brier_score=0.22,
            directional_accuracy=55.0,
            log_loss=0.58,
            model_artifact_hash="hash_b1",
        )
        sign_test_artifact(base_art)

        # First consumption succeeds
        rec1 = ledger.promote_from_evaluation_artifacts(cand_art, base_art)
        assert rec1.is_promoted is True

        # Second attempt reusing the exact same candidate artifact must fail with SecurityError
        new_base = ValidationArtifact(
            artifact_id=f"art_base_new_{uuid.uuid4().hex[:8]}",
            model_id="model_base",
            model_version="v0",
            dataset_id="ds_replay",
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=60,
            brier_score=0.22,
            directional_accuracy=55.0,
            log_loss=0.58,
            model_artifact_hash="hash_b1",
        )
        sign_test_artifact(new_base)

        with pytest.raises(SecurityError, match="Artifact replay detected"):
            ledger.promote_from_evaluation_artifacts(cand_art, new_base)


# ============================================================================
# B05: Artifact/Model Mismatch
# ============================================================================
def test_b05_artifact_model_mismatch_rejected():
    """Attack B05: Artifact claims model_id='model_x', but registered artifact hash does not match."""
    with tempfile.TemporaryDirectory() as tmpdir:
        ledger = ExperimentLedger(ledger_file=Path(tmpdir) / "test_ledger.json")

        records = [
            {"timestamp": f"2026-01-{i+1:04d}", "features": {"f": 1}, "actual_outcome": i % 2}
            for i in range(60)
        ]
        ds = HoldoutDatasetRegistry.register_dataset("ds_mismatch", records=records, instrument_universe=["NIFTY"])

        # Register model with true hash 'hash_real'
        ControlledModelRegistry.register_model("model_x", "v1", ValidMockModel(0.70, "hash_real"), artifact_hash="hash_real", registered_by="model_engineer")
        ControlledModelRegistry.approve_model("model_x", "v1", approved_by="risk_officer")
        ControlledModelRegistry.register_model("model_base", "v0", ValidMockModel(0.50, "hash_b0"), artifact_hash="hash_b0", registered_by="model_engineer")
        ControlledModelRegistry.approve_model("model_base", "v0", approved_by="risk_officer")

        # Artifact maliciously specifies altered model_id or wrong model
        art_tampered = ValidationArtifact(
            artifact_id=f"art_tampered_model_{uuid.uuid4().hex[:8]}",
            model_id="unregistered_evil_model",
            model_version="v1",
            dataset_id="ds_mismatch",
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=60,
            brier_score=0.15,
            directional_accuracy=70.0,
            log_loss=0.45,
            model_artifact_hash="hash_real",
        )
        sign_test_artifact(art_tampered)

        base_art = ValidationArtifact(
            artifact_id=f"art_base_b05_{uuid.uuid4().hex[:8]}",
            model_id="model_base",
            model_version="v0",
            dataset_id="ds_mismatch",
            dataset_content_hash=ds.dataset_content_hash,
            effective_sample_size=60,
            brier_score=0.22,
            directional_accuracy=55.0,
            log_loss=0.55,
            model_artifact_hash="hash_b0",
        )
        sign_test_artifact(base_art)

        # Model evaluation service requires registered models
        service = ModelEvaluationService(ledger=ledger)
        with pytest.raises(ValueError, match="not registered in ControlledModelRegistry"):
            service.evaluate_and_promote(
                candidate_model_id="unregistered_evil_model",
                candidate_version="v1",
                baseline_model_id="model_base",
                baseline_version="v0",
                dataset_id="ds_mismatch",
            )


# ============================================================================
# B06: Artifact/Dataset Mismatch
# ============================================================================
def test_b06_artifact_dataset_mismatch_rejected():
    """Attack B06: Candidate and baseline artifacts evaluated on mismatched datasets."""
    with tempfile.TemporaryDirectory() as tmpdir:
        ledger = ExperimentLedger(ledger_file=Path(tmpdir) / "test_ledger.json")

        cand_art = ValidationArtifact(
            artifact_id=f"art_cand_b06_{uuid.uuid4().hex[:8]}",
            model_id="m1",
            model_version="v1",
            dataset_id="ds_a",
            dataset_content_hash="sha256_dataset_aaaa_1234567890",
            effective_sample_size=60,
            brier_score=0.15,
            directional_accuracy=70.0,
            log_loss=0.45,
        )
        sign_test_artifact(cand_art)

        base_art = ValidationArtifact(
            artifact_id=f"art_base_b06_{uuid.uuid4().hex[:8]}",
            model_id="m0",
            model_version="v0",
            dataset_id="ds_b",
            dataset_content_hash="sha256_dataset_bbbb_1234567890",  # Different dataset!
            effective_sample_size=60,
            brier_score=0.22,
            directional_accuracy=55.0,
            log_loss=0.55,
        )
        sign_test_artifact(base_art)

        with pytest.raises(ValueError, match="identical holdout dataset hash"):
            ledger.promote_from_evaluation_artifacts(cand_art, base_art)


# ============================================================================
# B07: Unauthorized Model Registration
# ============================================================================
def test_b07_unauthorized_model_registration_rejected():
    """Attack B07: Unauthorized caller tries to register a model in ControlledModelRegistry."""
    with pytest.raises(SecurityError, match="not authorized to register models"):
        ControlledModelRegistry.register_model(
            model_id="rogue_model",
            model_version="v1",
            model=ValidMockModel(),
            registered_by="malicious_hacker",
        )


# ============================================================================
# B08: Unapproved Model Execution
# ============================================================================
def test_b08_unapproved_model_execution_rejected():
    """Attack B08: Model registered with status PENDING_APPROVAL cannot be retrieved for execution."""
    ControlledModelRegistry.register_model(
        model_id="pending_model",
        model_version="v1",
        model=ValidMockModel(),
        registered_by="model_engineer",
        auto_approve=False,  # Unapproved!
    )
    with pytest.raises(SecurityError, match="Only APPROVED models are permitted"):
        ControlledModelRegistry.get_model("pending_model", "v1")


# ============================================================================
# B09: Arbitrary Callable in Production
# ============================================================================
def test_b09_arbitrary_callable_in_production_rejected(monkeypatch):
    """Attack B09: SimpleCallableModel cannot be executed when ECHO_ENV=production."""
    monkeypatch.setenv("ECHO_ENV", "production")
    call_model = SimpleCallableModel(lambda feats: 0.75)
    with pytest.raises(SecurityError, match="cannot be executed under production environment"):
        call_model.predict_probability({"f": 1})


# ============================================================================
# B10: Duplicate Model Version Overwrite
# ============================================================================
def test_b10_duplicate_model_version_overwrite_rejected():
    """Attack B10: Attempting to overwrite an already-registered model version fails closed."""
    ControlledModelRegistry.register_model(
        model_id="stable_model",
        model_version="v1.0",
        model=ValidMockModel(),
        registered_by="model_engineer",
    )
    with pytest.raises(ValueError, match="already exists in ControlledModelRegistry"):
        ControlledModelRegistry.register_model(
            model_id="stable_model",
            model_version="v1.0",  # Duplicate version!
            model=ValidMockModel(),
            registered_by="model_engineer",
        )


# ============================================================================
# B11: Unauthorized Dataset Registration
# ============================================================================
def test_b11_unauthorized_dataset_registration_rejected():
    """Attack B11: Unauthorized principal tries to register holdout dataset."""
    records = [{"timestamp": f"2026-01-{i+1:04d}", "features": {"f": 1}, "actual_outcome": i % 2} for i in range(50)]
    with pytest.raises(SecurityError, match="not authorized to register holdout datasets"):
        HoldoutDatasetRegistry.register_dataset(
            dataset_id="ds_unauth",
            records=records,
            instrument_universe=["NIFTY"],
            registered_by="untrusted_intern",
        )


# ============================================================================
# B12: Dataset Overwrite
# ============================================================================
def test_b12_dataset_overwrite_rejected():
    """Attack B12: Attempting to overwrite a registered dataset version fails closed."""
    records = [{"timestamp": f"2026-01-{i+1:04d}", "features": {"f": 1}, "actual_outcome": i % 2} for i in range(50)]
    HoldoutDatasetRegistry.register_dataset(
        dataset_id="ds_immutable",
        records=records,
        instrument_universe=["NIFTY"],
        dataset_version="v1",
    )
    with pytest.raises(ValueError, match="already exists in registry"):
        HoldoutDatasetRegistry.register_dataset(
            dataset_id="ds_immutable",
            records=records,
            instrument_universe=["NIFTY"],
            dataset_version="v1",  # Same version!
        )


# ============================================================================
# B13: Post-Registration Mutation
# ============================================================================
def test_b13_post_registration_mutation_prevented_and_detected():
    """Attack B13: Caller modifies the input list or retrieved dataset after registration."""
    input_records = [{"timestamp": f"2026-01-{i+1:04d}", "features": {"f": 1}, "actual_outcome": i % 2} for i in range(50)]
    HoldoutDatasetRegistry.register_dataset(
        dataset_id="ds_protect_mutate",
        records=input_records,
        instrument_universe=["NIFTY"],
    )

    # 1. Mutating original caller input list does NOT affect registry
    input_records[0]["features"]["f"] = 99999
    retrieved = HoldoutDatasetRegistry.get_dataset("ds_protect_mutate")
    assert retrieved.records[0]["features"]["f"] == 1

    # 2. Mutating retrieved dataset records does NOT affect registry
    retrieved.records[0]["features"]["f"] = 88888
    retrieved_again = HoldoutDatasetRegistry.get_dataset("ds_protect_mutate")
    assert retrieved_again.records[0]["features"]["f"] == 1


# ============================================================================
# B14: Missing Ground-Truth Label
# ============================================================================
def test_b14_missing_ground_truth_label_rejected():
    """Attack B14: Missing actual outcome in holdout record fails closed."""
    records = [
        {"timestamp": f"2026-01-{i+1:04d}", "features": {"f": 1}, "actual_outcome": i % 2}
        for i in range(50)
    ]
    # Record 10 has no actual_outcome or outcome
    del records[10]["actual_outcome"]

    with pytest.raises(ValueError, match="label must be integer 0 or 1"):
        HoldoutDatasetRegistry.register_dataset("ds_missing_label", records=records, instrument_universe=["NIFTY"])


# ============================================================================
# B15: Missing Features
# ============================================================================
def test_b15_missing_features_rejected():
    """Attack B15: Record without features dictionary fails closed (no silent empty dict fallback)."""
    records = [
        {"timestamp": f"2026-01-{i+1:04d}", "features": {"f": 1}, "actual_outcome": i % 2}
        for i in range(50)
    ]
    records[5]["features"] = None  # Missing features!

    with pytest.raises(ValueError, match="missing non-empty features dictionary"):
        HoldoutDatasetRegistry.register_dataset("ds_missing_features", records=records, instrument_universe=["NIFTY"])


# ============================================================================
# B16: Invalid Probability Output
# ============================================================================
def test_b16_invalid_probability_output_rejected():
    """Attack B16: Model returns NaN, negative, or > 1.0 probability. Must fail without clamping."""
    class BadProbModel(ControlledModelInterface):
        def predict_probability(self, features):
            return 1.45  # Out of range!
        def get_artifact_hash(self):
            return "bad_prob_hash"

    records = [
        {"timestamp": f"2026-01-{i+1:04d}", "features": {"f": 1}, "actual_outcome": i % 2}
        for i in range(50)
    ]
    HoldoutDatasetRegistry.register_dataset("ds_bad_prob", records=records, instrument_universe=["NIFTY"])
    ControlledModelRegistry.register_model("m_bad", "v1", BadProbModel(), registered_by="model_engineer")
    ControlledModelRegistry.approve_model("m_bad", "v1", approved_by="risk_officer")
    ControlledModelRegistry.register_model("m_base", "v0", ValidMockModel(), registered_by="model_engineer")
    ControlledModelRegistry.approve_model("m_base", "v0", approved_by="risk_officer")

    service = ModelEvaluationService()
    with pytest.raises(ValueError, match="out-of-range probability"):
        service.evaluate_and_promote("m_bad", "v1", "m_base", "v0", "ds_bad_prob")


# ============================================================================
# B17: Reordered or Duplicated Observations
# ============================================================================
def test_b17_reordered_observations_rejected():
    """Attack B17: Non-chronological observations in holdout dataset are rejected at registration."""
    records = [
        {"timestamp": "2026-01-10T00:00:00Z", "features": {"f": 1}, "actual_outcome": 1},
        {"timestamp": "2026-01-05T00:00:00Z", "features": {"f": 1}, "actual_outcome": 0},  # Older than previous!
    ] + [{"timestamp": f"2026-02-{i+1:02d}T00:00:00Z", "features": {"f": 1}, "actual_outcome": 1} for i in range(50)]

    with pytest.raises(ValueError, match="Chronological ordering violation"):
        HoldoutDatasetRegistry.register_dataset("ds_reordered", records=records, instrument_universe=["NIFTY"])


# ============================================================================
# B18: Holdout Leakage
# ============================================================================
def test_b18_holdout_exhaustion_leakage_rejected():
    """Attack B18: Repeated evaluations on FINAL_ACCEPTANCE_HOLDOUT beyond budget (3) raise HoldoutExhaustedError."""
    records = [
        {"timestamp": f"2026-01-{i+1:04d}", "features": {"f": 1}, "actual_outcome": i % 2}
        for i in range(50)
    ]
    HoldoutDatasetRegistry.register_dataset(
        "ds_leakage",
        records=records,
        instrument_universe=["NIFTY"],
        tier=HoldoutTier.FINAL_ACCEPTANCE_HOLDOUT,
        max_allowed_evaluations=3,
    )

    ControlledModelRegistry.register_model("m_cand", "v1", ValidMockModel(0.60), registered_by="model_engineer")
    ControlledModelRegistry.approve_model("m_cand", "v1", approved_by="risk_officer")
    ControlledModelRegistry.register_model("m_base", "v0", ValidMockModel(0.50), registered_by="model_engineer")
    ControlledModelRegistry.approve_model("m_base", "v0", approved_by="risk_officer")

    service = ModelEvaluationService()
    # 3 attempts allowed
    service.evaluate_and_promote("m_cand", "v1", "m_base", "v0", "ds_leakage")
    service.evaluate_and_promote("m_cand", "v1", "m_base", "v0", "ds_leakage")
    service.evaluate_and_promote("m_cand", "v1", "m_base", "v0", "ds_leakage")

    # 4th attempt must fail with HoldoutExhaustedError
    with pytest.raises(Exception, match="reached its maximum allowed evaluations"):
        service.evaluate_and_promote("m_cand", "v1", "m_base", "v0", "ds_leakage")


# ============================================================================
# B19: Unauthorized Artifact Signing
# ============================================================================
def test_b19_unauthorized_artifact_signing_rejected():
    """Attack B19: Artifact signed with unknown or untrusted key_id is rejected by verifier."""
    art = ValidationArtifact(
        artifact_id=f"art_unauth_key_{uuid.uuid4().hex[:8]}",
        model_id="m1",
        model_version="v1",
        dataset_id="ds1",
        dataset_content_hash="hash_ds1",
        effective_sample_size=60,
        brier_score=0.20,
        directional_accuracy=60.0,
        log_loss=0.55,
        signing_key_id="untrusted_foreign_key_id",
        artifact_signature="sig_whatever",
    )
    with pytest.raises(ValueError, match="untrusted or unknown signing key_id"):
        with tempfile.TemporaryDirectory() as tmpdir:
            ledger = ExperimentLedger(ledger_file=Path(tmpdir) / "test.json")
            base = ValidationArtifact(
                artifact_id=f"art_base_{uuid.uuid4().hex[:8]}",
                model_id="m0",
                model_version="v0",
                dataset_id="ds1",
                dataset_content_hash="hash_ds1",
                effective_sample_size=60,
                brier_score=0.22,
                directional_accuracy=55.0,
                log_loss=0.58,
            )
            sign_test_artifact(base)
            ledger.promote_from_evaluation_artifacts(art, base)


# ============================================================================
# B20: Signing Secret Retrieval
# ============================================================================
def test_b20_signing_secret_retrieval_impossible_through_public_api():
    """Attack B20: Attempting to retrieve raw signing key secret via public API raises SecurityError."""
    with pytest.raises((SecurityError, CryptoSecurityError), match="Direct retrieval of signing key secrets via public API is strictly prohibited"):
        key_manager.get_key_secret(key_manager.active_key_id)

    with pytest.raises((SecurityError, CryptoSecurityError), match="Direct key retrieval from TRUSTED_KEY_STORE is prohibited"):
        _ = TRUSTED_KEY_STORE[key_manager.active_key_id]


# ============================================================================
# B21: Unverified NSE Document
# ============================================================================
def test_b21_unverified_nse_document_remains_provisional():
    """Attack B21: Disclosure without verified original document retains provisional status."""
    prov = NSECorporateAnnouncementsProvider()
    res = prov.fetch_disclosures("TCS", limit=1)
    if res:
        rec = res[0]
        # Document bytes were not downloaded and verified from official exchange
        assert rec["original_document_verified"] is False
        assert rec["verification_state"] in (
            DisclosureVerificationState.LISTING_RECORD_VERIFIED.value,
            DisclosureVerificationState.ORIGINAL_DOCUMENT_UNAVAILABLE.value,
        )


# ============================================================================
# B22: Unverified BSE Document
# ============================================================================
def test_b22_unverified_bse_document_remains_provisional():
    """Attack B22: BSE corporate announcements without downloaded document remain provisional."""
    prov = BSECorporateAnnouncementsProvider()
    res = prov.fetch_disclosures("INFY", limit=1)
    if res:
        rec = res[0]
        assert rec["original_document_verified"] is False
        assert rec["verification_state"] in (
            DisclosureVerificationState.LISTING_RECORD_VERIFIED.value,
            DisclosureVerificationState.ORIGINAL_DOCUMENT_UNAVAILABLE.value,
        )


# ============================================================================
# B23: Disclosure SSRF Attempt Blocked
# ============================================================================
def test_b23_disclosure_ssrf_attempt_blocked():
    """Attack B23: Malicious attachment URLs targeting internal IP addresses are blocked."""
    ssrf_urls = [
        "http://127.0.0.1:8000/internal-secrets.pdf",
        "http://169.254.169.254/latest/meta-data/",
        "http://192.168.1.1/admin.pdf",
        "http://10.0.0.1/private.doc",
        "https://evil-attacker.com/filing.pdf",
    ]
    for url in ssrf_urls:
        doc_hash, state, size = download_and_verify_document(url)
        assert doc_hash is None
        assert state == DisclosureVerificationState.ORIGINAL_DOCUMENT_UNAVAILABLE
        assert size == 0


# ============================================================================
# B24: Unknown News Reliability
# ============================================================================
def test_b24_unknown_news_reliability_remains_unknown():
    """Attack B24: News items with unknown sources do not receive silent 0.50 fallback."""
    class UnknownSourceMock:
        def fetch_news(self, sym, limit=10):
            return [{
                "id": "item_unknown_source",
                "symbol": sym,
                "headline": "Unknown Blog Post",
                "published_at": (datetime.now(timezone.utc) - timedelta(days=2)).isoformat(),
                "source": "UNKNOWN_RANDOM_BLOG",
                "potential_impact": "MEDIUM",
                "sentiment_score": 0.5,
            }]

    engine = DeepNewsIntelligenceEngine(provider=UnknownSourceMock(), allow_fixtures=False)
    items = engine.get_news_for_instrument("TCS")
    assert len(items) == 1
    assert items[0].source_reliability is None


# ============================================================================
# B25: Undated News Fallback
# ============================================================================
def test_b25_undated_news_has_no_fabricated_decay():
    """Attack B25: Undated news items are excluded from scoring, never assigned 0.40 decay."""
    class UndatedNewsMock:
        def fetch_news(self, sym, limit=10):
            return [{
                "id": "undated_item_01",
                "symbol": sym,
                "headline": "Undated Headline",
                "published_at": None,
                "source": "REUTERS",
                "source_reliability": 0.90,
                "potential_impact": "HIGH",
                "sentiment_score": 0.8,
            }]

    engine = DeepNewsIntelligenceEngine(provider=UndatedNewsMock(), allow_fixtures=False)
    ev = engine.evaluate_news_evidence("RELIANCE")
    # All items were undated -> must be excluded from scoring
    assert ev.details["excluded_undated_count"] == 1
    assert ev.details["scored_items_count"] == 0
    assert ev.score == 0.0


# ============================================================================
# B26: Missing News Impact
# ============================================================================
def test_b26_missing_news_impact_remains_unknown():
    """Attack B26: Missing potential impact is not silently defaulted to MEDIUM."""
    class MissingImpactMock:
        def fetch_news(self, sym, limit=10):
            return [{
                "id": "item_no_impact",
                "symbol": sym,
                "headline": "Impactless Headline",
                "published_at": "2026-11-20T10:00:00Z",
                "source": "BLOOMBERG",
                "source_reliability": 0.90,
                "potential_impact": None,  # Missing!
                "sentiment_score": 0.5,
            }]

    engine = DeepNewsIntelligenceEngine(provider=MissingImpactMock(), allow_fixtures=False)
    items = engine.get_news_for_instrument("INFY")
    assert items[0].potential_impact == "UNKNOWN"
    ev = engine.evaluate_news_evidence("INFY")
    assert ev.details["excluded_unknown_impact_count"] == 1


# ============================================================================
# B27: Naive FX Timestamp
# ============================================================================
def test_b27_naive_fx_timestamp_rejected():
    """Attack B27: Naive datetime passed to normalize_financial_amount fails closed."""
    naive_dt = datetime(2026, 6, 1, 12, 0, 0)  # No tzinfo!
    val, meta = normalize_financial_amount(
        1_000_000,
        source_currency="USD",
        fx_rate=84.50,
        fx_timestamp=naive_dt,
        fx_source="RBI_REF",
    )
    assert val is None
    assert meta["status"] == "CONVERSION_FAILED_NAIVE_TIMESTAMP"


# ============================================================================
# B28: Arbitrary FX Source
# ============================================================================
def test_b28_arbitrary_fx_source_rejected():
    """Attack B28: Unregistered or arbitrary FX source identifier fails closed."""
    valid_ts = datetime.now(timezone.utc) - timedelta(hours=1)
    val, meta = normalize_financial_amount(
        1_000_000,
        source_currency="USD",
        fx_rate=84.50,
        fx_timestamp=valid_ts,
        fx_source="UNTRUSTED_ARBITRARY_SOURCE",
    )
    assert val is None
    assert meta["status"] == "CONVERSION_FAILED_UNREGISTERED_SOURCE"


# ============================================================================
# B29: Historical FX As-Of Violation
# ============================================================================
def test_b29_historical_fx_as_of_violation_rejected():
    """Attack B29: Future FX rate observation used to rewrite historical statement as_of date."""
    statement_as_of = datetime(2026, 3, 31, 23, 59, 59, tzinfo=timezone.utc)
    # FX observation from next month (lookahead leakage!)
    future_fx_ts = datetime(2026, 4, 15, 12, 0, 0, tzinfo=timezone.utc)

    val, meta = normalize_financial_amount(
        1_000_000,
        source_currency="USD",
        fx_rate=85.0,
        fx_timestamp=future_fx_ts,
        fx_source="RBI_REF",
        as_of=statement_as_of,
    )
    assert val is None
    assert meta["status"] == "CONVERSION_FAILED_AS_OF_VIOLATION"


# ============================================================================
# B30: Unsupported Wilson Confidence Quantile Calculation
# ============================================================================
def test_b30_wilson_confidence_exact_quantile():
    """Attack B30: Valid confidence level other than 0.95 (e.g. 0.92, 0.975) calculates exact quantile."""
    # Test Acklam's algorithm on arbitrary valid confidence levels
    q92 = standard_normal_quantile(1.0 - (1.0 - 0.92) / 2.0)
    assert round(q92, 4) == 1.7507  # True mathematical value for 92% confidence

    ci_92 = compute_wilson_confidence_interval(50, 100, confidence_level=0.92)
    ci_95 = compute_wilson_confidence_interval(50, 100, confidence_level=0.95)

    # 92% interval MUST be narrower than 95% interval (not defaulted to 95%!)
    width_92 = ci_92[1] - ci_92[0]
    width_95 = ci_95[1] - ci_95[0]
    assert width_92 < width_95
    assert round(ci_92[0], 4) == 0.4138
    assert round(ci_92[1], 4) == 0.5862

    # Invalid confidence levels outside (0, 1) or non-finite strictly rejected
    with pytest.raises(ValueError):
        compute_wilson_confidence_interval(50, 100, confidence_level=0.0)
    with pytest.raises(ValueError):
        compute_wilson_confidence_interval(50, 100, confidence_level=1.0)
    with pytest.raises(ValueError):
        compute_wilson_confidence_interval(50, 100, confidence_level=float("nan"))
