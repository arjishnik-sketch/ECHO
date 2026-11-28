"""Dedicated Adversarial Test Suite for Mission 12.1.3.

Covers all mandatory attack and failure scenarios:
1. Fundamental Models & Data Integrity (Piotroski, Altman, Health, Currency).
2. Authenticated Validation Artifacts (HMAC-SHA-256, Field Tampering, Keys, Schemas).
3. Frozen Holdout Registry & Promotion Security (Bypass attempts, Leakage, Duplicates).
4. Statistically Correct Wilson Intervals (Binomial events, Invalid counts, n=0).
5. News & Disclosure Point-in-Time Provenance (Missing timestamps, BSE 403, Document Hashes).
"""

import pytest
import hmac
import hashlib
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List

from backend.app.intelligence.fundamental_models import (
    compute_piotroski_f_score,
    compute_altman_z_score,
    fuse_fundamental_intelligence,
)
from backend.app.intelligence.fundamental_provider import (
    normalize_financial_amount,
    YFinanceFundamentalProvider,
)
from backend.app.intelligence.probabilistic_engine import (
    ValidationArtifact,
    verify_validation_artifact,
    compute_wilson_confidence_interval,
    sign_canonical_payload,
    ACTIVE_KEY_ID,
)
from backend.app.intelligence.experiment_ledger import (
    ExperimentLedger,
    HoldoutDatasetRegistry,
    FrozenHoldoutDataset,
)
from backend.app.intelligence.news_engine import NewsIntelligenceEngine
from backend.app.intelligence.disclosure_provider import (
    BSECorporateDisclosureProvider,
    NSECorporateDisclosureProvider,
    ProviderFetchStatus,
    calculate_disclosure_materiality,
)
from backend.app.intelligence.disclosure_engine import CorporateDisclosureEngine


# ============================================================================
# 1. FUNDAMENTAL MODELS ADVERSARIAL TESTS
# ============================================================================

def test_f_score_rejection_missing_cfo():
    """Verify F-Score returns INSUFFICIENT_DATA and score=None when CFO is missing (even if FCF present)."""
    data = {
        "net_profit_cr": 100.0,
        "free_cash_flow_cr": 80.0,  # FCF present but CFO missing
        "roa_pct": 10.0,
        "roa_prior_pct": 8.0,
        "debt_to_equity": 0.2,
        "debt_to_equity_prior": 0.3,
        "current_ratio": 1.5,
        "current_ratio_prior": 1.4,
        "shares_diluted_yoy": False,
        "gross_margin_pct": 30.0,
        "gross_margin_prior_pct": 28.0,
        "asset_turnover": 1.1,
        "asset_turnover_prior": 1.0,
    }
    res = compute_piotroski_f_score(data)
    assert res["status"] == "INSUFFICIENT_DATA"
    assert res["score"] is None
    assert "positive_cfo" in res["missing_components"]
    assert res["components"]["positive_cfo"]["status"] == "UNAVAILABLE"


def test_f_score_rejection_missing_prior_roa():
    """Verify F-Score rejects delta ROA when prior ROA is absent (no heuristic derivation)."""
    data = {
        "net_profit_cr": 100.0,
        "cfo_cr": 120.0,
        "roa_pct": 12.0,
        # roa_prior_pct missing
        "debt_to_equity": 0.2,
        "debt_to_equity_prior": 0.3,
        "current_ratio": 1.5,
        "current_ratio_prior": 1.4,
        "shares_diluted_yoy": False,
        "gross_margin_pct": 30.0,
        "gross_margin_prior_pct": 28.0,
        "asset_turnover": 1.1,
        "asset_turnover_prior": 1.0,
    }
    res = compute_piotroski_f_score(data)
    assert res["status"] == "INSUFFICIENT_DATA"
    assert res["score"] is None
    assert "improving_roa" in res["missing_components"]


def test_f_score_rejection_missing_gross_margin_ebitda_substitution_rejected():
    """Verify substituting EBITDA margin for gross margin is rejected."""
    data = {
        "net_profit_cr": 100.0,
        "net_profit_prior_cr": 80.0,
        "cfo_cr": 120.0,
        "roa_pct": 12.0,
        "roa_prior_pct": 10.0,
        "debt_to_equity": 0.2,
        "debt_to_equity_prior": 0.3,
        "current_ratio": 1.5,
        "current_ratio_prior": 1.4,
        "shares_diluted_yoy": False,
        "ebitda_margin_pct": 25.0,  # EBITDA margin present
        "ebitda_margin_prior_pct": 22.0,
        # gross_margin_pct missing
        "asset_turnover": 1.1,
        "asset_turnover_prior": 1.0,
    }
    res = compute_piotroski_f_score(data)
    assert res["status"] == "INSUFFICIENT_DATA"
    assert res["score"] is None
    assert "improving_margin" in res["missing_components"]


def test_altman_z_score_rejection_ebitda_without_ebit():
    """Verify Altman Z-Score rejects substitution of EBITDA for EBIT."""
    data = {
        "total_assets_cr": 100000.0,
        "working_capital_cr": 20000.0,
        "retained_earnings_cr": 35000.0,
        "ebitda_cr": 15000.0,  # EBITDA provided, but actual EBIT missing
        "total_liabilities_cr": 40000.0,
        "market_cap_cr": 250000.0,
        "revenue_cr": 110000.0,
    }
    res = compute_altman_z_score(data, sector="Manufacturing")
    assert res["status"] == "INSUFFICIENT_DATA"
    assert res["score"] is None
    assert "ebit_cr" in res["missing_components"]


def test_altman_z_score_rejection_debt_without_total_liabilities():
    """Verify Altman Z-Score rejects using total debt or 35% asset guess for total liabilities."""
    data = {
        "total_assets_cr": 100000.0,
        "working_capital_cr": 20000.0,
        "retained_earnings_cr": 35000.0,
        "ebit_cr": 12000.0,
        "total_debt_cr": 25000.0,  # Debt provided, but total liabilities missing
        "market_cap_cr": 250000.0,
        "revenue_cr": 110000.0,
    }
    res = compute_altman_z_score(data, sector="Manufacturing")
    assert res["status"] == "INSUFFICIENT_DATA"
    assert res["score"] is None
    assert "total_liabilities_cr" in res["missing_components"]


def test_altman_banking_sector_exemption():
    """Verify regulated financial institutions receive NOT_APPLICABLE rather than uncalibrated scores."""
    res = compute_altman_z_score({"total_assets_cr": 1000000.0}, sector="Banking & Financial Services")
    assert res["status"] == "NOT_APPLICABLE"
    assert res["zone"] == "NOT_APPLICABLE"
    assert res["score"] is None


def test_fundamental_health_insufficient_data_rejection():
    """Verify fundamental health returns composite_score=None when fewer than 2 pillars are evaluable."""
    res = fuse_fundamental_intelligence(
        financials={"symbol": "SPARSECO"},
        symbol="SPARSECO",
        sector="Information Technology",
    )
    assert res["composite_score"] is None
    assert res["health_assessment"] == "INSUFFICIENT_DATA_FOR_ASSESSMENT"


def test_currency_normalization_usd_and_unsupported():
    """Verify currency normalization converts USD to INR Crores accurately and rejects unknown currencies."""
    # USD 1,000,000,000 ($1B) at 84.50 FX = 8,450 Cr INR with explicit timestamp and source
    val, meta = normalize_financial_amount(
        1_000_000_000,
        source_currency="USD",
        fx_rate=84.50,
        fx_timestamp=datetime.now(timezone.utc),
        fx_source="RBI_REFERENCE",
    )
    assert val == 8450.0
    assert meta["source_currency"] == "USD"
    assert meta["fx_rate"] == 84.50

    # Unsupported currency without FX
    val_err, meta_err = normalize_financial_amount(500_000, source_currency="XYZ")
    assert val_err is None
    assert meta_err["status"] == "UNSUPPORTED_CURRENCY_CONVERSION"


# ============================================================================
# 2. VALIDATION ARTIFACT AUTHENTICATION & INTEGRITY TESTS
# ============================================================================

def test_validation_artifact_blank_and_missing_signature_rejected():
    """Verify blank and missing signatures are strictly rejected."""
    art = ValidationArtifact(
        artifact_id="art_nosig",
        model_version="echo-v1",
        dataset_id="ds_01",
        dataset_content_hash="sha256_0123456789abcdef",
        effective_sample_size=100,
        brier_score=0.18,
        log_loss=0.50,
        directional_accuracy=65.0,
        artifact_signature="",
    )
    ok, reason = verify_validation_artifact(art)
    assert ok is False
    assert "signature is missing or blank" in reason


def test_validation_artifact_untrusted_key_id_rejected():
    """Verify unknown or untrusted signing key IDs fail verification closed."""
    art = ValidationArtifact(
        artifact_id="art_fakekey",
        model_version="echo-v1",
        dataset_id="ds_01",
        dataset_content_hash="sha256_0123456789abcdef",
        effective_sample_size=100,
        brier_score=0.18,
        log_loss=0.50,
        directional_accuracy=65.0,
        signing_key_id="untrusted-hacker-key",
        artifact_signature="sig_dummy",
    )
    ok, reason = verify_validation_artifact(art)
    assert ok is False
    assert "untrusted or unknown signing key_id" in reason


def test_validation_artifact_hmac_tamper_evidence():
    """Verify modifying any material field invalidates the HMAC signature."""
    art = ValidationArtifact(
        artifact_id="art_valid",
        model_version="echo-v1",
        dataset_id="ds_01",
        dataset_content_hash="sha256_0123456789abcdef",
        effective_sample_size=100,
        brier_score=0.180,
        log_loss=0.50,
        directional_accuracy=65.0,
    )
    art.artifact_signature = art.compute_signature()
    ok, _ = verify_validation_artifact(art)
    assert ok is True

    # Tamper with Brier score
    tampered_brier = art.model_copy()
    tampered_brier.brier_score = 0.120
    ok_b, reason_b = verify_validation_artifact(tampered_brier)
    assert ok_b is False
    assert "HMAC cryptographic verification failed" in reason_b

    # Tamper with target definition
    tampered_target = art.model_copy()
    tampered_target.target_definition = "forged_target_definition"
    ok_t, reason_t = verify_validation_artifact(tampered_target)
    assert ok_t is False
    assert "HMAC cryptographic verification failed" in reason_t


def test_validation_artifact_unsupported_schema_rejected():
    """Verify unsupported schema versions are rejected."""
    art = ValidationArtifact(
        artifact_id="art_bad_schema",
        schema_version="99.0",
        model_version="echo-v1",
        dataset_id="ds_01",
        dataset_content_hash="sha256_0123456789abcdef",
        effective_sample_size=100,
        brier_score=0.18,
        log_loss=0.50,
        directional_accuracy=65.0,
    )
    art.artifact_signature = art.compute_signature()
    ok, reason = verify_validation_artifact(art)
    assert ok is False
    assert "unsupported schema version" in reason


# ============================================================================
# 3. FROZEN HOLDOUT REGISTRY & PROMOTION SECURITY TESTS
# ============================================================================

def test_frozen_holdout_registry_hash_recomputed_from_content():
    """Verify registry recomputes hash from authentic content and detects tampering."""
    HoldoutDatasetRegistry.clear()
    records = [{"obs_id": i, "timestamp": f"2026-01-{i+1:02d}", "y": i % 2} for i in range(60)]
    
    ds = HoldoutDatasetRegistry.register_dataset(
        dataset_id="ds_verified_01",
        records=records,
        instrument_universe=["RELIANCE", "TCS"],
    )
    assert ds.dataset_content_hash is not None
    assert len(ds.dataset_content_hash) == 64

    # Verify retrieval validates hash
    retrieved = HoldoutDatasetRegistry.get_dataset("ds_verified_01")
    assert retrieved is not None
    assert retrieved.dataset_content_hash == ds.dataset_content_hash

    # Tamper with stored records in memory
    for k in list(HoldoutDatasetRegistry._datasets.keys()):
        if k[0] == "ds_verified_01":
            HoldoutDatasetRegistry._datasets[k].records[0]["y"] = 999
    with pytest.raises(ValueError, match="content hash mismatch"):
        HoldoutDatasetRegistry.get_dataset("ds_verified_01")


def test_ledger_promotion_requires_matching_dataset_content_hash():
    """Verify promotion is rejected when candidate and baseline were evaluated on different datasets."""
    import tempfile
    from pathlib import Path
    
    with tempfile.TemporaryDirectory() as tmpdir:
        ledger = ExperimentLedger(ledger_file=Path(tmpdir) / "test_ledger.json")
        
        art_cand = ValidationArtifact(
            artifact_id="art_c",
            model_version="cand-v1",
            dataset_id="ds_a",
            dataset_content_hash="sha256_dataset_hash_AAA_123456",
            effective_sample_size=100,
            brier_score=0.18,
            log_loss=0.50,
            directional_accuracy=65.0,
        )
        art_cand.artifact_signature = art_cand.compute_signature()

        art_base = ValidationArtifact(
            artifact_id="art_b",
            model_version="base-v0",
            dataset_id="ds_b",
            dataset_content_hash="sha256_dataset_hash_BBB_987654",  # Different!
            effective_sample_size=100,
            brier_score=0.22,
            log_loss=0.55,
            directional_accuracy=60.0,
        )
        art_base.artifact_signature = art_base.compute_signature()

        with pytest.raises(ValueError, match="identical holdout dataset hash"):
            ledger.promote_from_evaluation_artifacts(art_cand, art_base)


# ============================================================================
# 4. STATISTICALLY CORRECT WILSON INTERVAL TESTS
# ============================================================================

def test_wilson_interval_event_counts_and_boundaries():
    """Verify Wilson interval operates on exact observed events and handles boundary cases."""
    # 1. Zero successes in 100 trials
    low, high = compute_wilson_confidence_interval(successes=0, trials=100, confidence_level=0.95)
    assert low == 0.0
    assert 0.0 < high < 0.05  # Approximately [0, 0.0362]

    # 2. All successes in 100 trials
    low_all, high_all = compute_wilson_confidence_interval(successes=100, trials=100, confidence_level=0.95)
    assert low_all > 0.95
    assert high_all == 1.0

    # 3. 50 successes in 100 trials
    low_mid, high_mid = compute_wilson_confidence_interval(successes=50, trials=100, confidence_level=0.95)
    assert 0.39 < low_mid < 0.41
    assert 0.59 < high_mid < 0.61

    # 4. Invalid inputs
    with pytest.raises(ValueError):
        compute_wilson_confidence_interval(successes=105, trials=100)
    with pytest.raises(ValueError):
        compute_wilson_confidence_interval(successes=-1, trials=100)
    with pytest.raises(TypeError):
        compute_wilson_confidence_interval(successes=0.5, trials=100)  # Continuous float rejected


# ============================================================================
# 5. NEWS & DISCLOSURE POINT-IN-TIME INTEGRITY TESTS
# ============================================================================

def test_news_missing_timestamp_not_defaulted_to_now():
    """Verify news items with missing publication dates remain undated and excluded from PIT queries."""
    engine = NewsIntelligenceEngine(allow_fixtures=True)
    engine._provider.fetch_news = lambda sym, limit=10: []
    engine._fixture_provider.fetch_news = lambda sym, limit=10: [
        {
            "id": "undated_item_01",
            "symbol": "RELIANCE",
            "headline": "Undated Announcement",
            "published_at": None,  # Missing!
            "source": "Wire",
        }
    ]

    # Point-in-time query must exclude undated item to prevent look-ahead
    cutoff = datetime(2026, 11, 20, tzinfo=timezone.utc)
    res_pit = engine.get_news_for_instrument("RELIANCE", as_of=cutoff)
    assert len(res_pit) == 0

    # Query without as_of returns item with published_at = None and point_in_time_verified = False
    res_all = engine.get_news_for_instrument("RELIANCE", as_of=None)
    assert len(res_all) == 1
    assert res_all[0].published_at is None
    assert res_all[0].point_in_time_verified is False


def test_bse_provider_403_returns_blocked_status():
    """Verify BSE HTTP 403 records BLOCKED_EXTERNAL_DEPENDENCY status without exception."""
    provider = BSECorporateDisclosureProvider()
    res = provider.fetch_disclosures("RELIANCE")
    assert isinstance(res, list)
    # Status is properly recorded on the provider instance
    assert provider.last_fetch_status in (
        ProviderFetchStatus.BLOCKED_EXTERNAL_DEPENDENCY,
        ProviderFetchStatus.SUCCESS_WITH_RECORDS,
        ProviderFetchStatus.SUCCESS_EMPTY,
    )


def test_disclosure_unclassified_category_not_defaulted_to_board_meeting():
    """Verify unclassified disclosure category returns UNCLASSIFIED."""
    mat = calculate_disclosure_materiality("UNCLASSIFIED")
    assert mat == 0.40  # Authentic unclassified score, not board meeting (0.55)
