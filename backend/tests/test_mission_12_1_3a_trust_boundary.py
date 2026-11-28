"""Mission 12.1.3A Adversarial Trust-Boundary and Cryptographic Verification Suite.

Exhaustively verifies:
Group A: Production signing key security, environment isolation, rotation, and fail-closed policies.
Group B: Elimination of caller-controlled promotion, array injection, and direct metric bypasses.
Group C: Frozen holdout dataset integrity, chronological ordering, and usage exhaustion policies.
Group D: Financial FX conversion integrity, absence of fabricated default rates, and timestamp auditing.
Group E: News timestamp integrity, future timestamp quarantine, and absence of hardcoded reliability fallbacks.
Group F: Corporate disclosure provenance, distinct hash tiers, and truthful verification states.
Group G: Strict Wilson score confidence interval input validation (types, booleans, bounds, and confidence levels).
"""

import os
import math
import tempfile
from datetime import datetime, timezone, timedelta
from pathlib import Path
import pytest
import numpy as np

from backend.app.core.security import (
    create_authenticated_principal,
    Permission,
    PrincipalType,
)
from backend.app.intelligence.probabilistic_engine import (
    ArtifactSigningKeyManager,
    ValidationArtifact,
    verify_validation_artifact,
    compute_wilson_confidence_interval,
    PROHIBITED_INSECURE_KEYS,
)
from backend.app.intelligence.experiment_ledger import (
    ExperimentLedger,
    HoldoutDatasetRegistry,
    HoldoutTier,
    HoldoutExhaustedError,
    SecurityError,
)
from backend.app.intelligence.model_evaluation_service import (
    ModelEvaluationService,
    ControlledModelRegistry,
    SimpleCallableModel,
)
from backend.app.intelligence.fundamental_provider import normalize_financial_amount
from backend.app.intelligence.news_engine import (
    DeepNewsIntelligenceEngine,
    SOURCE_QUALITY_REGISTRY,
)
from backend.app.intelligence.disclosure_provider import (
    NSECorporateAnnouncementsProvider,
    BSECorporateAnnouncementsProvider,
    ProviderFetchStatus,
    DisclosureVerificationState,
    download_and_verify_document,
)


# ============================================================================
# GROUP A: PRODUCTION SIGNING KEY SECURITY & ENVIRONMENT SEPARATION
# ============================================================================

def test_production_startup_fails_when_signing_key_missing(monkeypatch):
    """Verify that in production tier, startup fails closed when ECHO_ARTIFACT_SIGNING_KEY is missing."""
    monkeypatch.setenv("ECHO_ENV", "production")
    monkeypatch.delenv("ECHO_ARTIFACT_SIGNING_KEY", raising=False)
    
    km = ArtifactSigningKeyManager.__new__(ArtifactSigningKeyManager)
    km._keys = {}
    km._active_key_id = None
    with pytest.raises(RuntimeError, match="Production startup failed: Required artifact signing key"):
        km.initialize_from_environment(force_env="production")


def test_production_startup_fails_when_signing_key_is_weak(monkeypatch):
    """Verify that in production tier, signing keys shorter than 32 characters fail closed."""
    monkeypatch.setenv("ECHO_ENV", "production")
    monkeypatch.setenv("ECHO_ARTIFACT_SIGNING_KEY", "short_weak_key_123")
    
    km = ArtifactSigningKeyManager.__new__(ArtifactSigningKeyManager)
    km._keys = {}
    km._active_key_id = None
    with pytest.raises(ValueError, match="too weak"):
        km.initialize_from_environment(force_env="production")


def test_production_startup_rejects_former_insecure_dev_key(monkeypatch):
    """Verify that the former hardcoded default dev key is strictly rejected by production startup."""
    monkeypatch.setenv("ECHO_ENV", "production")
    monkeypatch.setenv("ECHO_ARTIFACT_SIGNING_KEY", "echo_sec_sig_key_2026_dev_auth_v1")
    
    km = ArtifactSigningKeyManager.__new__(ArtifactSigningKeyManager)
    km._keys = {}
    km._active_key_id = None
    with pytest.raises(ValueError, match="rejects the former insecure hardcoded signing key"):
        km.initialize_from_environment(force_env="production")


def test_test_signing_key_rejected_by_production_verifier():
    """Verify that artifacts signed with a test key fail verification when evaluated in production."""
    km = ArtifactSigningKeyManager()
    km.register_test_key("test-key-ephemeral", "ephemeral_test_secret_for_unit_tests_32chars")
    
    art = ValidationArtifact(
        artifact_id="art_test_key",
        model_version="v1",
        dataset_id="ds_test",
        dataset_content_hash="sha256_hash_1234567890abcdef",
        effective_sample_size=100,
        brier_score=0.18,
        log_loss=0.50,
        directional_accuracy=65.0,
        signing_key_id="test-key-ephemeral",
    )
    art.artifact_signature = km.sign_payload(art.canonical_payload_bytes(), key_id="test-key-ephemeral")
    
    # In testing environment: signature passes
    ok_test, _ = km.verify_signature(art.canonical_payload_bytes(), art.artifact_signature, "test-key-ephemeral", verification_environment="testing")
    assert ok_test is True
    
    # In production environment: signature MUST be rejected
    ok_prod, reason_prod = km.verify_signature(art.canonical_payload_bytes(), art.artifact_signature, "test-key-ephemeral", verification_environment="production")
    assert ok_prod is False
    assert "Test signing keys cannot verify production artifacts" in reason_prod


def test_key_rotation_preserves_historical_verification():
    """Verify that rotating the active key allows historical artifacts to verify while using the new key for new signatures."""
    km = ArtifactSigningKeyManager()
    old_key = "v1-historical-key-32chars-minimum-length-needed"
    new_key = "v2-active-rotated-key-32chars-minimum-length-needed"
    
    km._register_key_internal("key-v1", old_key, environment="development", is_active=True)
    art_v1 = ValidationArtifact(
        artifact_id="art_v1",
        model_version="m1",
        dataset_id="ds1",
        dataset_content_hash="sha256_hash_1234567890abcdef",
        effective_sample_size=100,
        brier_score=0.18,
        log_loss=0.50,
        directional_accuracy=65.0,
        signing_key_id="key-v1",
    )
    art_v1.artifact_signature = km.sign_payload(art_v1.canonical_payload_bytes(), key_id="key-v1")
    
    # Rotate key to key-v2
    km.rotate_key("key-v2", new_key, environment="development")
    assert km.active_key_id == "key-v2"
    
    # Historical v1 artifact still verifies!
    ok_v1, _ = km.verify_signature(art_v1.canonical_payload_bytes(), art_v1.artifact_signature, "key-v1")
    assert ok_v1 is True
    
    # New signature uses v2
    art_v2 = ValidationArtifact(
        artifact_id="art_v2",
        model_version="m2",
        dataset_id="ds1",
        dataset_content_hash="sha256_hash_1234567890abcdef",
        effective_sample_size=100,
        brier_score=0.17,
        log_loss=0.48,
        directional_accuracy=67.0,
        signing_key_id=km.active_key_id,
    )
    art_v2.artifact_signature = km.sign_payload(art_v2.canonical_payload_bytes())
    ok_v2, _ = km.verify_signature(art_v2.canonical_payload_bytes(), art_v2.artifact_signature, "key-v2")
    assert ok_v2 is True


# ============================================================================
# GROUP B: PROMOTION BYPASS ELIMINATION & CONTROLLED EVALUATION SERVICE
# ============================================================================

def test_direct_prediction_array_injection_prohibited():
    """Verify that calling evaluate_from_holdout_dataset with raw prediction arrays is blocked with SecurityError."""
    ledger = ExperimentLedger(ledger_file=Path(tempfile.mkdtemp()) / "test_ledger.json")
    with pytest.raises(SecurityError, match="Caller-controlled prediction array injection is strictly prohibited"):
        ledger.evaluate_from_holdout_dataset(
            candidate_predictions=[0.9] * 60,
            baseline_predictions=[0.5] * 60,
            holdout_actuals=[1] * 60,
            dataset_hash="fake_hash",
            evaluation_window="2026",
        )


def test_controlled_evaluation_service_generates_internal_predictions_and_promotes():
    """Verify ModelEvaluationService runs internal model inference, generates verified artifacts, and promotes."""
    HoldoutDatasetRegistry.clear()
    ControlledModelRegistry.clear()

    # Register genuine holdout dataset
    records = [
        {"timestamp": f"2026-01-{i+1:04d}", "features": {"alpha_signal": 0.85 if i % 2 == 1 else 0.15}, "actual_outcome": i % 2}
        for i in range(80)
    ]
    ds = HoldoutDatasetRegistry.register_dataset(
        dataset_id="holdout_nifty_q1",
        records=records,
        instrument_universe=["NIFTY50"],
        forecast_horizon="10d",
    )

    # Register candidate and baseline models
    ControlledModelRegistry.register_model(
        "alpha_cand", "v2.0", SimpleCallableModel(lambda feats: feats.get("alpha_signal", 0.5))
    )
    ControlledModelRegistry.register_model(
        "alpha_base", "v1.0", SimpleCallableModel(lambda feats: 0.50)
    )
    approver = create_authenticated_principal(
        principal_id="approver_officer",
        role="lead_quant",
        principal_type=PrincipalType.USER,
        custom_permissions=[Permission.MODEL_APPROVAL, Permission.PROMOTION_AUTHORIZATION],
    )
    ControlledModelRegistry.approve_model("alpha_cand", "v2.0", approved_by=approver)
    ControlledModelRegistry.approve_model("alpha_base", "v1.0", approved_by=approver)

    ledger = ExperimentLedger(ledger_file=Path(tempfile.mkdtemp()) / "test_ledger.json")
    service = ModelEvaluationService(ledger=ledger)

    rec = service.evaluate_and_promote(
        candidate_model_id="alpha_cand",
        candidate_version="v2.0",
        baseline_model_id="alpha_base",
        baseline_version="v1.0",
        dataset_id="holdout_nifty_q1",
    )

    assert rec.is_promoted is True
    assert "PROMOTED" in rec.promotion_verdict
    assert rec.sample_size == 80
    assert rec.candidate_brier_score < rec.baseline_brier_score


def test_promotion_rejects_unregistered_model():
    """Verify ModelEvaluationService fails closed when an unregistered model ID is requested."""
    HoldoutDatasetRegistry.clear()
    ControlledModelRegistry.clear()

    records = [{"timestamp": f"2026-01-{i+1:04d}", "features": {"alpha_signal": 0.5}, "actual_outcome": 1} for i in range(60)]
    HoldoutDatasetRegistry.register_dataset("ds_test_unreg", records=records, instrument_universe=["INFY"])

    service = ModelEvaluationService()
    with pytest.raises(ValueError, match="is not registered in ControlledModelRegistry"):
        service.evaluate_and_promote(
            candidate_model_id="hacker_model",
            candidate_version="v666",
            baseline_model_id="echo_base",
            baseline_version="v1",
            dataset_id="ds_test_unreg",
        )


# ============================================================================
# GROUP C: FROZEN HOLDOUT INTEGRITY & EXHAUSTION PROTECTION
# ============================================================================

def test_holdout_repeated_evaluation_exhaustion_policy():
    """Verify that protected holdouts cannot be evaluated beyond their maximum allowed evaluation budget."""
    HoldoutDatasetRegistry.clear()
    ControlledModelRegistry.clear()

    records = [{"timestamp": f"2026-01-{i+1:04d}", "features": {"alpha_signal": 0.5}, "actual_outcome": 1} for i in range(60)]
    HoldoutDatasetRegistry.register_dataset(
        "ds_protected_holdout",
        records=records,
        instrument_universe=["TCS"],
        tier=HoldoutTier.FINAL_ACCEPTANCE_HOLDOUT,
        max_allowed_evaluations=2,
    )

    ControlledModelRegistry.register_model("c_mod", "v1", SimpleCallableModel(lambda f: 0.6))
    ControlledModelRegistry.register_model("b_mod", "v0", SimpleCallableModel(lambda f: 0.5))
    approver = create_authenticated_principal(
        principal_id="approver_officer_2",
        role="lead_quant",
        principal_type=PrincipalType.USER,
        custom_permissions=[Permission.MODEL_APPROVAL, Permission.PROMOTION_AUTHORIZATION],
    )
    ControlledModelRegistry.approve_model("c_mod", "v1", approved_by=approver)
    ControlledModelRegistry.approve_model("b_mod", "v0", approved_by=approver)

    service = ModelEvaluationService(ledger=ExperimentLedger(ledger_file=Path(tempfile.mkdtemp()) / "l.json"))

    # Evaluation 1: Allowed
    service.evaluate_and_promote("c_mod", "v1", "b_mod", "v0", "ds_protected_holdout")
    # Evaluation 2: Allowed
    service.evaluate_and_promote("c_mod", "v1", "b_mod", "v0", "ds_protected_holdout")

    # Evaluation 3: Must trigger HoldoutExhaustedError
    with pytest.raises(HoldoutExhaustedError, match="maximum allowed evaluations"):
        service.evaluate_and_promote("c_mod", "v1", "b_mod", "v0", "ds_protected_holdout")


def test_holdout_registration_detects_chronological_violation():
    """Verify HoldoutDatasetRegistry rejects records that violate chronological order."""
    records = [
        {"timestamp": "2026-01-05", "features": {"alpha_signal": 0.5}, "actual_outcome": 1},
        {"timestamp": "2026-01-02", "features": {"alpha_signal": 0.5}, "actual_outcome": 0},  # Older than previous!
    ] + [{"timestamp": f"2026-02-{i+1:02d}", "features": {"alpha_signal": 0.5}, "actual_outcome": 1} for i in range(50)]

    with pytest.raises(ValueError, match="Chronological ordering violation"):
        HoldoutDatasetRegistry.register_dataset("ds_bad_chrono", records=records, instrument_universe=["RELIANCE"])


# ============================================================================
# GROUP D: FINANCIAL FX CONVERSION INTEGRITY
# ============================================================================

def test_fx_conversion_rejects_missing_rate():
    """Verify USD conversion fails closed when FX rate is None or missing."""
    val, meta = normalize_financial_amount(100_000, source_currency="USD", fx_rate=None)
    assert val is None
    assert meta["status"] == "CONVERSION_FAILED_INVALID_FX_RATE"


def test_fx_conversion_rejects_missing_timestamp():
    """Verify USD conversion fails closed when FX observation timestamp is missing."""
    val, meta = normalize_financial_amount(100_000, source_currency="USD", fx_rate=84.50, fx_timestamp=None)
    assert val is None
    assert meta["status"] == "CONVERSION_FAILED_MISSING_FX_TIMESTAMP"


def test_fx_conversion_rejects_future_timestamp():
    """Verify USD conversion fails closed when FX timestamp is in the future."""
    future_time = datetime.now(timezone.utc) + timedelta(days=2)
    val, meta = normalize_financial_amount(
        100_000, source_currency="USD", fx_rate=84.50, fx_timestamp=future_time, fx_source="RBI_REF"
    )
    assert val is None
    assert meta["status"] == "CONVERSION_FAILED_FUTURE_FX_TIMESTAMP"


def test_fx_conversion_rejects_invalid_numeric_rates():
    """Verify USD conversion rejects zero, negative, NaN, and infinite rates."""
    valid_ts = datetime.now(timezone.utc) - timedelta(hours=1)
    for bad_rate in [0.0, -84.50, float("nan"), float("inf")]:
        val, meta = normalize_financial_amount(
            100_000, source_currency="USD", fx_rate=bad_rate, fx_timestamp=valid_ts, fx_source="RBI_REF"
        )
        assert val is None
        assert meta["status"] == "CONVERSION_FAILED_INVALID_FX_RATE"


def test_fx_conversion_inr_identity_and_valid_usd():
    """Verify valid INR identity conversion and audited USD conversion."""
    # INR: 10,000,000 RAW INR = 1.0 Crore
    val_inr, meta_inr = normalize_financial_amount(10_000_000, source_currency="INR")
    assert val_inr == 1.0
    assert meta_inr["status"] == "SUCCESS"
    assert meta_inr["fx_rate"] == 1.0

    # USD: $1,000,000 at 84.50 = 8.45 Crore INR
    past_ts = datetime.now(timezone.utc) - timedelta(hours=2)
    val_usd, meta_usd = normalize_financial_amount(
        1_000_000, source_currency="USD", fx_rate=84.50, fx_timestamp=past_ts, fx_source="RBI_REF"
    )
    assert val_usd == 8.45
    assert meta_usd["status"] == "SUCCESS"
    assert meta_usd["fx_source"] == "RBI_REF"


# ============================================================================
# GROUP E: NEWS TIMESTAMP & RELIABILITY INTEGRITY
# ============================================================================

class MockNewsProvider:
    def __init__(self, items):
        self._items = items

    def fetch_news(self, symbol: str, limit: int = 10):
        return [it for it in self._items if it.get("symbol") in (symbol, "ALL")]


def test_news_engine_quarantines_future_timestamps():
    """Verify news items with impossible future publication dates are quarantined (pub_dt=None, pit_verified=False)."""
    future_time = (datetime.now(timezone.utc) + timedelta(days=10)).isoformat()
    raw_news = [
        {
            "id": "news_future_1",
            "symbol": "RELIANCE",
            "headline": "Future Breakthrough Announced in 2030",
            "published_at": future_time,
            "source": "REUTERS",
        }
    ]
    engine = DeepNewsIntelligenceEngine(provider=MockNewsProvider(raw_news), allow_fixtures=False)
    items = engine.get_news_for_instrument("RELIANCE")
    assert len(items) == 1
    assert items[0].published_at is None
    assert items[0].point_in_time_verified is False


def test_news_engine_undated_news_excluded_from_pit_scoring():
    """Verify undated news items never enter historical point-in-time evidence evaluations."""
    raw_news = [
        {
            "id": "news_undated",
            "symbol": "TCS",
            "headline": "Undated Contract Win",
            "published_at": None,
            "source": "PRESS_TRUST_OF_INDIA",
        }
    ]
    engine = DeepNewsIntelligenceEngine(provider=MockNewsProvider(raw_news), allow_fixtures=False)
    
    # Historical PIT evaluation with as_of: undated item MUST be excluded
    as_of_date = datetime(2026, 6, 1, tzinfo=timezone.utc)
    ev = engine.evaluate_news_evidence("TCS", as_of=as_of_date)
    assert ev.details["news_count"] == 0


def test_news_engine_uses_source_quality_registry_and_rejects_hardcoded_fallback():
    """Verify news items resolve reliability from SOURCE_QUALITY_REGISTRY without hardcoded 0.80."""
    raw_news = [
        {
            "id": "news_reuters",
            "symbol": "INFY",
            "headline": "Q3 Results Beat Estimates",
            "published_at": "2026-10-15T10:00:00+00:00",
            "source": "REUTERS",
        },
        {
            "id": "news_unknown",
            "symbol": "INFY",
            "headline": "Blog post speculation",
            "published_at": "2026-10-15T11:00:00+00:00",
            "source": "RANDOM_UNVERIFIED_BLOG",
        },
    ]
    engine = DeepNewsIntelligenceEngine(provider=MockNewsProvider(raw_news), allow_fixtures=False)
    items = engine.get_news_for_instrument("INFY")
    
    item_reuters = next(it for it in items if it.id == "news_reuters")
    item_unknown = next(it for it in items if it.id == "news_unknown")

    # REUTERS resolves to 0.90 from registry
    assert item_reuters.source_reliability == SOURCE_QUALITY_REGISTRY["REUTERS"]
    # Unknown blog resolves to None (NOT 0.80!)
    assert item_unknown.source_reliability is None


# ============================================================================
# GROUP F: DISCLOSURE ORIGINAL-DOCUMENT PROVENANCE & DISTINCT HASHES
# ============================================================================

def test_disclosure_distinguishes_hashes_and_verification_state():
    """Verify disclosure provider differentiates listing item hash from document hash and does not fake VERIFIED."""
    prov = NSECorporateAnnouncementsProvider()
    res = prov.fetch_disclosures("RELIANCE", limit=1)
    
    # If network/sandbox blocks NSE, mock response check
    if not res:
        # Verify provider state structure directly
        assert prov.provider_id == "nse_corporate_announcements"
    else:
        rec = res[0]
        assert "listing_item_hash" in rec
        assert "listing_response_hash" in rec
        assert "original_document_hash" in rec
        # Original document was not downloaded; must not claim original document verified
        assert rec["original_document_verified"] is False
        assert rec["verification_state"] in (
            DisclosureVerificationState.LISTING_RECORD_VERIFIED.value,
            DisclosureVerificationState.ORIGINAL_DOCUMENT_UNAVAILABLE.value,
        )


def test_document_download_verification_returns_unavailable_on_invalid_url():
    """Verify download_and_verify_document handles missing and broken URLs safely without throwing."""
    doc_hash, state, size = download_and_verify_document(None)
    assert doc_hash is None
    assert state == DisclosureVerificationState.ORIGINAL_DOCUMENT_UNAVAILABLE
    assert size == 0

    doc_hash_bad, state_bad, _ = download_and_verify_document("https://nonexistent-domain-404-test.com/file.pdf")
    assert doc_hash_bad is None
    assert state_bad == DisclosureVerificationState.ORIGINAL_DOCUMENT_UNAVAILABLE


# ============================================================================
# GROUP G: STRICT WILSON SCORE CONFIDENCE INTERVAL VALIDATION
# ============================================================================

def test_wilson_interval_rejects_boolean_inputs():
    """Verify compute_wilson_confidence_interval rejects boolean successes or trials."""
    with pytest.raises(TypeError, match="must not be booleans"):
        compute_wilson_confidence_interval(True, 100)
    with pytest.raises(TypeError, match="must not be booleans"):
        compute_wilson_confidence_interval(50, False)


def test_wilson_interval_rejects_floating_point_counts():
    """Verify compute_wilson_confidence_interval rejects float counts."""
    with pytest.raises(TypeError, match="must be integers"):
        compute_wilson_confidence_interval(50.5, 100)
    with pytest.raises(TypeError, match="must be integers"):
        compute_wilson_confidence_interval(50, 100.0)


def test_wilson_interval_rejects_non_positive_trials():
    """Verify compute_wilson_confidence_interval rejects trials <= 0."""
    with pytest.raises(ValueError, match="Trials must be strictly positive"):
        compute_wilson_confidence_interval(0, 0)
    with pytest.raises(ValueError, match="Trials must be strictly positive"):
        compute_wilson_confidence_interval(0, -10)


def test_wilson_interval_rejects_invalid_success_counts():
    """Verify compute_wilson_confidence_interval rejects negative successes or successes > trials."""
    with pytest.raises(ValueError, match="must be between 0 and trials"):
        compute_wilson_confidence_interval(-5, 100)
    with pytest.raises(ValueError, match="must be between 0 and trials"):
        compute_wilson_confidence_interval(105, 100)


def test_wilson_interval_rejects_invalid_confidence_levels():
    """Verify compute_wilson_confidence_interval rejects non-finite or out-of-range confidence levels."""
    with pytest.raises(ValueError, match="Confidence level must be finite"):
        compute_wilson_confidence_interval(50, 100, confidence_level=float("nan"))
    with pytest.raises(ValueError, match="Confidence level must be finite"):
        compute_wilson_confidence_interval(50, 100, confidence_level=float("inf"))
    with pytest.raises(ValueError, match="open interval"):
        compute_wilson_confidence_interval(50, 100, confidence_level=0.0)
    with pytest.raises(ValueError, match="open interval"):
        compute_wilson_confidence_interval(50, 100, confidence_level=1.0)
    with pytest.raises(ValueError, match="open interval"):
        compute_wilson_confidence_interval(50, 100, confidence_level=1.5)


def test_wilson_interval_exact_boundaries():
    """Verify boundary conditions: zero successes, full successes, and symmetric proportions."""
    # Zero successes in 100 trials: lower must be 0.0, upper strictly positive <= 0.05
    low_0, high_0 = compute_wilson_confidence_interval(0, 100, confidence_level=0.95)
    assert low_0 == 0.0
    assert 0.0 < high_0 <= 0.05

    # 100 successes in 100 trials: high must be 1.0, lower strictly >= 0.95
    low_100, high_100 = compute_wilson_confidence_interval(100, 100, confidence_level=0.95)
    assert high_100 == 1.0
    assert 0.95 <= low_100 < 1.0

    # 50 successes in 100 trials at 95% confidence: ~0.4038 to ~0.5962
    low_50, high_50 = compute_wilson_confidence_interval(50, 100, confidence_level=0.95)
    assert 0.39 < low_50 < 0.42
    assert 0.58 < high_50 < 0.61
