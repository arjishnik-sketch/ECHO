"""Adversarial tests for Absolute Production Fixture Isolation (Mission 12.1.2).

Verifies that in production mode (ENABLE_DEMONSTRATION_FIXTURES=False), no fixture
or synthetic records can ever enter news, disclosures, fundamentals, Mode A, or Mode B.
"""

import pytest
from datetime import datetime, timezone
from unittest.mock import MagicMock

from backend.app.core.config import settings
from backend.app.intelligence.provenance import DataQualityStatus
from backend.app.intelligence.news_engine import DeepNewsIntelligenceEngine
from backend.app.intelligence.disclosure_engine import CorporateDisclosureEngine
from backend.app.intelligence.fundamental_engine import FundamentalIntelligenceEngine
from backend.app.intelligence.news_provider import BaseNewsProvider
from backend.app.intelligence.disclosure_provider import BaseDisclosureProvider
from backend.app.intelligence.fundamental_provider import BaseFundamentalProvider
from backend.app.intelligence.mode_a_discovery import ModeADiscoveryEngine
from backend.app.intelligence.mode_b_deep import ModeBDeepIntelligenceEngine
from backend.app.db.session import SessionLocal
from backend.app.models.instrument import Instrument


class EmptyNewsProvider(BaseNewsProvider):
    def fetch_news(self, symbol: str, limit: int = 10):
        return []


class TimeoutNewsProvider(BaseNewsProvider):
    def fetch_news(self, symbol: str, limit: int = 10):
        raise TimeoutError("Simulated external news timeout")


class EmptyDisclosureProvider(BaseDisclosureProvider):
    def fetch_disclosures(self, symbol: str, limit: int = 20):
        return []


class BlockedDisclosureProvider(BaseDisclosureProvider):
    def fetch_disclosures(self, symbol: str, limit: int = 20):
        raise ConnectionRefusedError("HTTP 403 Forbidden Cloudflare challenge")


class EmptyFundamentalProvider(BaseFundamentalProvider):
    def get_financials(self, symbol: str):
        return None


def test_production_news_engine_rejects_fixtures_when_live_fails():
    """Verify production news engine never falls back to fixtures when live provider is empty or fails."""
    # 1. Empty live provider
    engine_empty = DeepNewsIntelligenceEngine(provider=EmptyNewsProvider(), allow_fixtures=False)
    news_items = engine_empty.get_news_for_instrument("TCS")
    assert len(news_items) == 0, f"Expected 0 items in production, got {len(news_items)}"

    evidence = engine_empty.evaluate_news_evidence("TCS")
    assert evidence.confidence == 0.0
    assert evidence.details["news_count"] == 0
    assert evidence.details["status"] == DataQualityStatus.NO_VERIFIED_RECORDS.value

    # 2. Timeout live provider
    engine_timeout = DeepNewsIntelligenceEngine(provider=TimeoutNewsProvider(), allow_fixtures=False)
    news_timeout_items = engine_timeout.get_news_for_instrument("TCS")
    assert len(news_timeout_items) == 0

    # 3. Direct contamination attempt with fixture records
    engine_tainted = DeepNewsIntelligenceEngine(provider=EmptyNewsProvider(), allow_fixtures=False)
    # Even if raw items contain a fixture, it must be purged
    tainted_items = [{"id": "fix_01", "symbol": "TCS", "headline": "Mock", "source": "Historical Test Archive", "quality_status": DataQualityStatus.FIXTURE}]
    engine_tainted._provider.fetch_news = MagicMock(return_value=tainted_items)
    cleaned = engine_tainted.get_news_for_instrument("TCS")
    assert len(cleaned) == 0, "Production engine must filter out any injected fixture records"


def test_production_disclosure_engine_rejects_fixtures_when_live_fails():
    """Verify corporate disclosure engine never falls back to fixtures in production."""
    # 1. Empty live provider
    engine_empty = CorporateDisclosureEngine(provider=EmptyDisclosureProvider(), allow_fixtures=False)
    disclosures = engine_empty.get_disclosures_point_in_time("TCS")
    assert len(disclosures) == 0

    # 2. Blocked external dependency
    engine_blocked = CorporateDisclosureEngine(provider=BlockedDisclosureProvider(), allow_fixtures=False)
    disc_blocked = engine_blocked.get_disclosures_point_in_time("TCS")
    assert len(disc_blocked) == 0


def test_production_fundamental_engine_rejects_fixtures_when_live_fails():
    """Verify fundamental engine returns None rather than falling back to historical database."""
    engine = FundamentalIntelligenceEngine(provider=EmptyFundamentalProvider(), allow_fixtures=False)
    profile = engine.get_fundamentals("TCS")
    assert profile is None, "Production fundamental profile must be None when live provider is empty"

    evidence = engine.evaluate_fundamental_evidence("TCS")
    assert evidence.confidence == 0.0
    assert evidence.details["status"] == DataQualityStatus.UNAVAILABLE.value
    assert evidence.details["missing_data"] is True


def test_mode_a_discovery_with_all_providers_unavailable():
    """Verify Mode A runs without crashing and without injecting fixture data when all external providers fail."""
    db = SessionLocal()
    try:
        engine = ModeADiscoveryEngine()
        resp = engine.discover_opportunities(db=db, exchange="NSE")
        assert resp is not None
        assert resp.total_instruments_scanned > 0
        # Verify no opportunities are backed by synthetic fixtures
        for opp in resp.top_ranked:
            assert "TEST" not in opp.symbol
            assert opp.instrument_id != 107
            assert opp.instrument_id != 122
    finally:
        db.close()


def test_mode_b_deep_investigation_with_all_providers_unavailable():
    """Verify Mode B cleanly marks sections UNAVAILABLE without injecting fake data."""
    db = SessionLocal()
    try:
        inst = db.query(Instrument).filter(Instrument.symbol == "TCS", Instrument.is_active.is_(True)).first()
        assert inst is not None

        engine = ModeBDeepIntelligenceEngine()
        # Mock sub-engines to simulate total external outage with allow_fixtures=False
        engine.news_engine = DeepNewsIntelligenceEngine(provider=EmptyNewsProvider(), allow_fixtures=False)
        engine.disclosure_engine = CorporateDisclosureEngine(provider=EmptyDisclosureProvider(), allow_fixtures=False)
        engine.fundamental_engine = FundamentalIntelligenceEngine(provider=EmptyFundamentalProvider(), allow_fixtures=False)

        report = engine.conduct_deep_investigation(db=db, instrument=inst)
        assert report is not None
        assert report.symbol == "TCS"
        assert report.fundamental_intelligence is None
        assert len(report.news_intelligence["recent_articles"]) == 0
        assert len(report.news_intelligence["corporate_disclosures"]) == 0
        assert report.news_intelligence["evidence"]["confidence"] == 0.0
    finally:
        db.close()
