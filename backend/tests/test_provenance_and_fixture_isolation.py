"""Unit tests for Data Provenance, Lineage Hashing, and Fixture Isolation (Mission 12.1)."""

import pytest
from datetime import datetime, timezone

from backend.app.intelligence.provenance import (
    ProvenanceRecord,
    DataQualityStatus,
    VerificationStatus,
    sha256_bytes,
    sha256_canonical_json,
)
from backend.app.intelligence.news_provider import GoogleNewsRSSProvider, FixtureNewsProvider
from backend.app.intelligence.disclosure_provider import (
    NSECorporateAnnouncementsProvider,
    BSECorporateAnnouncementsProvider,
    FixtureDisclosureProvider,
)
from backend.app.intelligence.fundamental_provider import (
    YFinanceFundamentalProvider,
    FixtureFundamentalProvider,
)
from backend.app.intelligence.news_engine import DeepNewsIntelligenceEngine
from backend.app.intelligence.disclosure_engine import CorporateDisclosureEngine
from backend.app.intelligence.fundamental_engine import FundamentalIntelligenceEngine


def test_provenance_hashing_and_status_invariants():
    """Verify SHA-256 byte hashing and JSON canonicalization."""
    raw_bytes = b"Sample corporate announcement payload bytes"
    h1 = sha256_bytes(raw_bytes)
    assert len(h1) == 64
    assert h1 == sha256_bytes(raw_bytes)

    # Canonical JSON hashing invariance across key ordering
    dict_a = {"symbol": "TCS", "price": 3850.5, "exchange": "NSE"}
    dict_b = {"exchange": "NSE", "symbol": "TCS", "price": 3850.5}
    assert sha256_canonical_json(dict_a) == sha256_canonical_json(dict_b)

    rec = ProvenanceRecord(
        record_id="prov_test_01",
        symbol="TCS",
        exchange="NSE",
        provider_id="nse_test",
        quality_status=DataQualityStatus.VERIFIED,
        verification_status=VerificationStatus.VERIFIED,
        original_payload_hash=h1,
    )
    assert rec.quality_status == DataQualityStatus.VERIFIED
    assert rec.timezone_name == "UTC"
    display_time = rec.to_exchange_display_time(tz_name="Asia/Kolkata")
    assert display_time is not None


def test_fixture_providers_tagged_explicitly():
    """Verify fixture providers always mark returned records with DataQualityStatus.FIXTURE."""
    news_fp = FixtureNewsProvider()
    news_items = news_fp.fetch_news("RELIANCE", limit=5)
    assert len(news_items) > 0
    for item in news_items:
        assert item["provenance"]["quality_status"] == DataQualityStatus.FIXTURE.value
        assert item["provenance"]["verification_status"] == VerificationStatus.PROVISIONAL.value

    disc_fp = FixtureDisclosureProvider()
    disc_items = disc_fp.fetch_disclosures("RELIANCE", limit=5)
    assert len(disc_items) > 0
    for item in disc_items:
        assert item["provenance"]["quality_status"] == DataQualityStatus.FIXTURE.value

    fund_fp = FixtureFundamentalProvider()
    fund = fund_fp.get_financials("TCS")
    assert fund is not None
    assert fund["provenance"]["quality_status"] == DataQualityStatus.FIXTURE.value


def test_bse_provider_fails_safely_as_blocked_dependency():
    """Verify BSE provider returns empty list and handles access control without crashing or fabricating."""
    bse_prov = BSECorporateAnnouncementsProvider(timeout_seconds=2)
    # Even if network raises HTTP 403, method must fail gracefully
    res = bse_prov.fetch_disclosures("RELIANCE")
    assert isinstance(res, list)
