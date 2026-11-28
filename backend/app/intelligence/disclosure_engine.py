"""Corporate Disclosure Intelligence Pipeline for Indian Equities.

Captures official NSE/BSE corporate announcements, financial filings, promoter pledging,
insider trades (SEBI PIT), and board resolutions under strict point-in-time constraints.
Integrates live NSE/BSE provider adapters and isolated historical test fixtures.
"""

import hashlib
import logging
from datetime import datetime, timezone
from enum import Enum
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, ConfigDict, Field

from backend.app.core.config import settings
from backend.app.intelligence.provenance import (
    ProvenanceRecord,
    DataQualityStatus,
    VerificationStatus,
    sha256_canonical_json,
    sha256_bytes,
)
from backend.app.intelligence.disclosure_provider import (
    BaseDisclosureProvider,
    NSECorporateAnnouncementsProvider,
    BSECorporateAnnouncementsProvider,
    FixtureDisclosureProvider,
)
from backend.app.intelligence.fixtures.disclosure_fixtures import FIXTURE_DISCLOSURES

logger = logging.getLogger(__name__)

# Expose for backward-compatibility in test suites
_RAW_DISCLOSURES = FIXTURE_DISCLOSURES


class DisclosureCategory(str, Enum):
    BOARD_MEETING = "BOARD_MEETING"
    FINANCIAL_RESULTS = "FINANCIAL_RESULTS"
    DIVIDEND = "DIVIDEND"
    SPLIT_BONUS = "SPLIT_BONUS"
    MERGERS_ACQUISITIONS = "MERGERS_ACQUISITIONS"
    PROMOTER_PLEDGE = "PROMOTER_PLEDGE"
    INSIDER_TRANSACTION = "INSIDER_TRANSACTION"
    BULK_BLOCK_DEAL = "BULK_BLOCK_DEAL"
    LITIGATION_REGULATORY = "LITIGATION_REGULATORY"
    MANAGEMENT_GUIDANCE = "MANAGEMENT_GUIDANCE"


class DisclosureClassification(str, Enum):
    POSITIVE = "POSITIVE"
    NEGATIVE = "NEGATIVE"
    NEUTRAL = "NEUTRAL"
    AMBIGUOUS = "AMBIGUOUS"
    MATERIAL_RISK = "MATERIAL_RISK"


class CorporateDisclosureItem(BaseModel):
    """Normalized point-in-time corporate disclosure."""
    id: str
    symbol: str
    category: DisclosureCategory
    source: str
    headline: str
    details: str
    published_at: datetime
    event_timestamp: Optional[datetime] = None
    retrieval_timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    document_url: str
    content_hash: str
    original_payload_hash: Optional[str] = None
    normalized_content_hash: Optional[str] = None
    classification: DisclosureClassification
    stated_facts: List[str] = Field(default_factory=list)
    ai_interpretation: str
    materiality_score: float = Field(..., ge=0.0, le=1.0)
    extraction_confidence: float = Field(..., ge=0.0, le=1.0)
    quality_status: DataQualityStatus = Field(default=DataQualityStatus.VERIFIED)
    provenance: Optional[Dict[str, Any]] = None

    model_config = ConfigDict(extra="ignore")


def _compute_content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class CorporateDisclosureEngine:
    """Ingests, parses, and provides point-in-time verified corporate disclosures."""

    def __init__(
        self,
        provider: Optional[BaseDisclosureProvider] = None,
        allow_fixtures: Optional[bool] = None,
    ):
        self._provider = provider or NSECorporateAnnouncementsProvider()
        self._fixture_provider = FixtureDisclosureProvider()
        self.allow_fixtures = (
            allow_fixtures
            if allow_fixtures is not None
            else getattr(settings, "ENABLE_DEMONSTRATION_FIXTURES", False)
        )
        self._cached_disclosures: List[CorporateDisclosureItem] = []
        if self.allow_fixtures:
            self._load_fixtures()

    def _load_fixtures(self):
        for raw in FIXTURE_DISCLOSURES:
            pub_ts = datetime.fromisoformat(raw["published_at"])
            if pub_ts.tzinfo is None:
                pub_ts = pub_ts.replace(tzinfo=timezone.utc)
            evt_ts = datetime.fromisoformat(raw["event_timestamp"]) if raw.get("event_timestamp") else None
            if evt_ts and evt_ts.tzinfo is None:
                evt_ts = evt_ts.replace(tzinfo=timezone.utc)

            c_hash = _compute_content_hash(raw["headline"] + raw["details"])

            item = CorporateDisclosureItem(
                id=raw["id"],
                symbol=raw["symbol"],
                category=DisclosureCategory(raw["category"]),
                source=raw["source"],
                headline=raw["headline"],
                details=raw["details"],
                published_at=pub_ts,
                event_timestamp=evt_ts,
                document_url=raw["document_url"],
                content_hash=c_hash,
                original_payload_hash=sha256_canonical_json(raw),
                normalized_content_hash=c_hash,
                classification=DisclosureClassification(raw["classification"]),
                stated_facts=raw["stated_facts"],
                ai_interpretation=raw["ai_interpretation"],
                materiality_score=raw["materiality_score"],
                extraction_confidence=raw["extraction_confidence"],
                quality_status=DataQualityStatus.FIXTURE,
            )
            self._cached_disclosures.append(item)

    def get_disclosures_point_in_time(
        self,
        symbol: str,
        as_of: Optional[datetime] = None,
        category: Optional[DisclosureCategory] = None,
    ) -> List[CorporateDisclosureItem]:
        """Retrieve disclosures strictly published on or prior to the specified point-in-time."""
        sym_clean = symbol.upper().replace(".NS", "").replace(".BO", "")
        as_of_utc = as_of if as_of else datetime.now(timezone.utc)
        if as_of_utc.tzinfo is None:
            as_of_utc = as_of_utc.replace(tzinfo=timezone.utc)

        candidates: List[CorporateDisclosureItem] = []

        # 1. Fetch live authentic announcements from NSE
        try:
            live_items = self._provider.fetch_disclosures(sym_clean, limit=15)
            for raw in live_items:
                pub_str = raw.get("published_at")
                pub_dt = datetime.fromisoformat(pub_str) if isinstance(pub_str, str) else datetime.now(timezone.utc)
                if pub_dt.tzinfo is None:
                    pub_dt = pub_dt.replace(tzinfo=timezone.utc)

                c_hash = raw.get("normalized_hash") or _compute_content_hash(raw["headline"] + raw["details"])
                cat_val = raw.get("category", "BOARD_MEETING")
                try:
                    cat_enum = DisclosureCategory(cat_val)
                except Exception:
                    cat_enum = DisclosureCategory.BOARD_MEETING

                class_val = raw.get("classification", "NEUTRAL")
                try:
                    class_enum = DisclosureClassification(class_val)
                except Exception:
                    class_enum = DisclosureClassification.NEUTRAL

                candidates.append(
                    CorporateDisclosureItem(
                        id=raw["id"],
                        symbol=sym_clean,
                        category=cat_enum,
                        source=raw["source"],
                        headline=raw["headline"],
                        details=raw["details"],
                        published_at=pub_dt,
                        event_timestamp=pub_dt,
                        document_url=raw["document_url"],
                        content_hash=c_hash,
                        original_payload_hash=raw.get("original_payload_hash"),
                        normalized_content_hash=c_hash,
                        classification=class_enum,
                        stated_facts=raw.get("stated_facts", [raw["details"][:100]]),
                        ai_interpretation=raw.get("ai_interpretation", "Live corporate announcement"),
                        materiality_score=float(raw.get("materiality_score", 0.85)),
                        extraction_confidence=float(raw.get("extraction_confidence", 0.95)),
                        quality_status=DataQualityStatus.VERIFIED,
                        provenance=raw.get("provenance"),
                    )
                )
        except Exception as exc:
            logger.warning(f"Live disclosure fetch failed for {sym_clean}: {exc}")

        # 2. Add fixtures ONLY if explicitly authorized (e.g. testing)
        if self.allow_fixtures:
            for fixture_item in self._cached_disclosures:
                if fixture_item.symbol == sym_clean:
                    candidates.append(fixture_item)
        else:
            # Absolute production fixture isolation: reject any fixture records
            candidates = [
                d for d in candidates
                if d.quality_status not in (DataQualityStatus.FIXTURE, DataQualityStatus.SYNTHETIC)
            ]

        results = []
        seen_ids = set()

        for d in candidates:
            if d.id in seen_ids:
                continue
            seen_ids.add(d.id)

            if d.symbol != sym_clean:
                continue
            if category and d.category != category:
                continue

            # Point-in-time constraint: never include disclosures published in the future relative to as_of
            d_pub_utc = d.published_at if d.published_at.tzinfo else d.published_at.replace(tzinfo=timezone.utc)
            if d_pub_utc <= as_of_utc:
                results.append(d)

        # Sort newest to oldest
        results.sort(key=lambda x: x.published_at, reverse=True)
        return results
