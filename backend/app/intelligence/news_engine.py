"""Deep News Intelligence Subsystem for ECHO Intelligence.

Retrieves, classifies, and scores company disclosures, quarterly filings, regulatory
actions, and macroeconomic catalysts under strict point-in-time constraints,
integrating live news adapters and isolated historical test fixtures.
"""

import logging
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Dict, Any

from backend.app.core.config import settings
from backend.app.intelligence.provenance import (
    ProvenanceRecord,
    DataQualityStatus,
    VerificationStatus,
    sha256_canonical_json,
)
from backend.app.intelligence.schemas import (
    NewsIntelligenceItem,
    IntelligenceEvidence,
    AnalyticalLayer,
    DirectionalStance,
)
from backend.app.intelligence.news_provider import (
    BaseNewsProvider,
    GoogleNewsRSSProvider,
    FixtureNewsProvider,
)
from backend.app.intelligence.fixtures.news_fixtures import FIXTURE_HISTORICAL_NEWS

logger = logging.getLogger(__name__)

_HISTORICAL_NEWS_ARCHIVE = FIXTURE_HISTORICAL_NEWS


SOURCE_QUALITY_REGISTRY: Dict[str, float] = {
    # Official Exchange & Regulatory Disclosures
    "BSE_FILINGS": 0.95,
    "BSE_CORPORATE_FILINGS": 0.95,
    "BSE_CORPORATE_ANNOUNCEMENT": 0.95,
    "BSE_CORPORATE_ANNOUNCEMENTS": 0.95,
    "BSE": 0.95,
    "NSE_FILINGS": 0.95,
    "NSE_CORPORATE_FILINGS": 0.95,
    "NSE_CORPORATE_ANNOUNCEMENT": 0.95,
    "NSE_CORPORATE_ANNOUNCEMENTS": 0.95,
    "NSE": 0.95,
    "MINISTRY_OF_PETROLEUM_&_NATURAL_GAS": 0.95,
    "MINISTRY_OF_PETROLEUM": 0.95,
    "PRESS_INFORMATION_BUREAU": 0.95,
    "PRESS_INFORMATION_BUREAU_(PIB)": 0.95,
    "PIB": 0.95,
    "SEBI": 0.95,
    "RBI": 0.95,
    # Institutional & Tier-1 Financial Media
    "REUTERS": 0.90,
    "REUTERS_INDIA": 0.90,
    "BLOOMBERG": 0.90,
    "BLOOMBERG_INDIA": 0.90,
    "PRESS_TRUST_OF_INDIA": 0.85,
    "PTI": 0.85,
    "MINT": 0.85,
    "LIVE_MINT": 0.85,
    "LIVEMINT": 0.85,
    "ECONOMIC_TIMES": 0.85,
    "THE_ECONOMIC_TIMES": 0.85,
    "BUSINESS_STANDARD": 0.85,
    "FINANCIAL_EXPRESS": 0.80,
    "CNBC_TV18": 0.80,
    "CNBC": 0.80,
    "MONEYCONTROL": 0.80,
    "BUSINESSLINE": 0.80,
    "THE_HINDU_BUSINESS_LINE": 0.80,
    "NDTV_PROFIT": 0.80,
}


def resolve_source_reliability(source: Optional[str]) -> Optional[float]:
    """Resolve source reliability strictly against authorized registry.
    
    Returns authoritative reliability float if recognized, None otherwise.
    Caller-injected reliability scores must be completely ignored.
    """
    if not source or not str(source).strip():
        return None
    raw = str(source).strip()
    norm = raw.upper().replace(" ", "_").replace("-", "_")
    
    # 1. Direct registry lookup
    if norm in SOURCE_QUALITY_REGISTRY:
        return SOURCE_QUALITY_REGISTRY[norm]
        
    # 2. Canonical publisher alias matching
    if norm.startswith("NSE_") or norm.startswith("NSE ") or norm == "NSE":
        return 0.95
    if norm.startswith("BSE_") or norm.startswith("BSE ") or norm == "BSE":
        return 0.95
    if "REUTERS" in norm:
        return 0.90
    if "BLOOMBERG" in norm:
        return 0.90
    if "PIB" in norm or "PRESS_INFORMATION_BUREAU" in norm or "MINISTRY" in norm:
        return 0.95
    if "ECONOMIC_TIMES" in norm or norm.startswith("ET_"):
        return 0.85
    if "MINT" in norm:
        return 0.85
    if "BUSINESS_STANDARD" in norm:
        return 0.85
    if "FINANCIAL_EXPRESS" in norm:
        return 0.80
    if "CNBC" in norm:
        return 0.80
    if "MONEYCONTROL" in norm:
        return 0.80
    if "BUSINESSLINE" in norm or "BUSINESS_LINE" in norm:
        return 0.80
    if "NDTV_PROFIT" in norm:
        return 0.80
        
    return None


class DeepNewsIntelligenceEngine:
    """Dedicated news and announcement research subsystem with point-in-time enforcement."""

    def __init__(
        self,
        provider: Optional[BaseNewsProvider] = None,
        allow_fixtures: Optional[bool] = None,
    ):
        self._provider = provider or GoogleNewsRSSProvider()
        self._fixture_provider = FixtureNewsProvider()
        self.allow_fixtures = (
            allow_fixtures
            if allow_fixtures is not None
            else getattr(settings, "ENABLE_DEMONSTRATION_FIXTURES", False)
        )

    def _score_headline_sentiment(self, text: str) -> tuple[str, float]:
        """Rule-based financial sentiment scoring for Indian equity headlines."""
        t_lower = text.lower()
        bull_words = ["surges", "jumps", "rises", "growth", "profit", "beats", "wins", "expansion", "upgrades", "dividend", "gains", "record", "strong", "rebound"]
        bear_words = ["plunges", "slumps", "falls", "loss", "declines", "penalty", "fraud", "resignation", "inquiry", "investigation", "slashes", "debt", "drop", "probe", "downgrade"]

        bull_count = sum(1 for w in bull_words if w in t_lower)
        bear_count = sum(1 for w in bear_words if w in t_lower)

        if bull_count > bear_count:
            score = min(0.85, 0.35 + (bull_count * 0.15))
            return ("POSITIVE", score)
        elif bear_count > bull_count:
            score = max(-0.85, -0.35 - (bear_count * 0.15))
            return ("NEGATIVE", score)
        else:
            return ("NEUTRAL", 0.0)

    def get_news_for_instrument(
        self,
        symbol: str,
        as_of: Optional[datetime] = None,
        lookback_days: int = 180,
    ) -> List[NewsIntelligenceItem]:
        """Retrieve news items strictly available on or prior to as_of timestamp.
        
        Mandatory temporal integrity rule: Future news is NEVER exposed to historical runs.
        """
        sym = symbol.strip().upper()
        if sym.endswith(".NS") or sym.endswith(".BO"):
            sym = sym.split(".")[0]

        now_utc = datetime.now(timezone.utc)
        cutoff_utc = as_of if as_of else now_utc
        if cutoff_utc.tzinfo is None:
            cutoff_utc = cutoff_utc.replace(tzinfo=timezone.utc)

        earliest_utc = cutoff_utc - timedelta(days=lookback_days)
        raw_items: List[Dict[str, Any]] = []

        # 1. Fetch live authentic news from provider
        try:
            live_items = self._provider.fetch_news(sym, limit=10)
            raw_items.extend(live_items)
        except Exception as exc:
            logger.warning(f"Could not fetch live news for {sym}: {exc}")

        # 2. Only include fixtures if explicitly authorized (e.g. opt-in demonstration/testing)
        if self.allow_fixtures:
            fixture_items = self._fixture_provider.fetch_news(sym, limit=10)
            raw_items.extend(fixture_items)
        else:
            # Absolute production fixture isolation: reject any fixture records
            raw_items = [
                it for it in raw_items
                if it.get("source") != "Historical Test Archive"
                and it.get("quality_status") not in (DataQualityStatus.FIXTURE, DataQualityStatus.SYNTHETIC)
            ]

        matched: List[NewsIntelligenceItem] = []
        seen_ids = set()

        for item in raw_items:
            item_sym = item.get("symbol", "").upper()
            if item_sym != sym and item_sym != "ALL":
                continue

            pub_val = item.get("published_at")
            pub_dt = None
            if isinstance(pub_val, str) and pub_val.strip():
                try:
                    clean_pub_val = pub_val.strip().replace("Z", "+00:00")
                    pub_dt = datetime.fromisoformat(clean_pub_val)
                except Exception:
                    pub_dt = None
            elif isinstance(pub_val, datetime):
                pub_dt = pub_val

            if pub_dt is not None and pub_dt.tzinfo is None:
                pub_dt = pub_dt.replace(tzinfo=timezone.utc)

            # Strict point-in-time and future timestamp quarantine:
            # 1. Never fabricate missing timestamps as now_utc or evaluation cutoff.
            # 2. Reject impossible future timestamps (never clamp to now).
            now_utc = datetime.now(timezone.utc)
            if pub_dt is not None and pub_dt > (now_utc + timedelta(minutes=5)):
                pub_dt = None
                is_pit_verified = False
                if as_of is not None:
                    continue

            if pub_dt is None:
                is_pit_verified = False
                # If point-in-time filter as_of is specified, undated items cannot enter PIT evaluation
                if as_of is not None:
                    continue
            else:
                is_pit_verified = True
                if pub_dt > cutoff_utc or pub_dt < earliest_utc:
                    continue

            item_id = str(item.get("id"))
            if item_id in seen_ids:
                continue
            seen_ids.add(item_id)

            sentiment = item.get("sentiment")
            sentiment_score = item.get("sentiment_score")
            if sentiment is None or sentiment_score is None:
                sentiment, sentiment_score = self._score_headline_sentiment(item.get("headline", ""))

            event_dt = pub_dt
            if item.get("event_timestamp"):
                try:
                    ev_val = item["event_timestamp"]
                    event_dt = datetime.fromisoformat(ev_val) if isinstance(ev_val, str) else ev_val
                    if event_dt.tzinfo is None:
                        event_dt = event_dt.replace(tzinfo=timezone.utc)
                except Exception:
                    event_dt = pub_dt

            # Strict news source authority: caller-injected "source_reliability" is completely ignored.
            # Reliability is resolved exclusively from the immutable SOURCE_QUALITY_REGISTRY.
            # Unrecognized sources receive None (no fabricated default reliability).
            source_rel = resolve_source_reliability(item.get("source", ""))

            matched.append(
                NewsIntelligenceItem(
                    id=item_id,
                    source=item.get("source", "Financial News"),
                    original_url=item.get("original_url"),
                    headline=item.get("headline", "News Announcement"),
                    summary=item.get("summary", item.get("headline", "")),
                    published_at=pub_dt,
                    event_timestamp=event_dt,
                    sentiment=sentiment,
                    sentiment_score=float(sentiment_score),
                    event_classification=item.get("event_classification", "GENERAL"),
                    potential_impact=item.get("potential_impact") or "UNKNOWN",
                    expected_impact_horizon=item.get("expected_impact_horizon", "SWING"),
                    source_reliability=source_rel,
                    corroborating_sources=item.get("corroborating_sources", []),
                    contradictory_reporting=item.get("contradictory_reporting"),
                    point_in_time_verified=is_pit_verified,
                )
            )

        # Sort newest first (undated items placed at end)
        matched.sort(key=lambda x: x.published_at or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
        return matched

    get_news_for_symbol = get_news_for_instrument

    def evaluate_news_evidence(
        self,
        symbol: str,
        as_of: Optional[datetime] = None,
        lookback_days: int = 90,
    ) -> IntelligenceEvidence:
        """Synthesize news intelligence into a standardized atomic evidence unit without fabricated defaults."""
        items = self.get_news_for_instrument(symbol, as_of=as_of, lookback_days=lookback_days)
        if not items:
            return IntelligenceEvidence(
                layer=AnalyticalLayer.NEWS,
                direction=DirectionalStance.NEUTRAL,
                score=0.0,
                confidence=0.0,
                weight=1.0,
                summary="No material company disclosures or regulatory filings found in lookback window.",
                details={
                    "news_count": 0,
                    "scored_items_count": 0,
                    "status": DataQualityStatus.NO_VERIFIED_RECORDS.value,
                    "sentiment_distribution": {"POSITIVE": 0, "NEGATIVE": 0, "NEUTRAL": 0},
                },
            )

        cutoff_utc = as_of if as_of else datetime.now(timezone.utc)
        if cutoff_utc.tzinfo is None:
            cutoff_utc = cutoff_utc.replace(tzinfo=timezone.utc)

        total_weight = 0.0
        weighted_score_sum = 0.0
        sentiment_counts = {"POSITIVE": 0, "NEGATIVE": 0, "NEUTRAL": 0}
        scored_rels: List[float] = []
        excluded_undated = 0
        excluded_unknown_source = 0
        excluded_unknown_impact = 0

        for item in items:
            # 1. Undated items are excluded from scoring (never assign arbitrary 0.40 time decay)
            if item.published_at is None:
                excluded_undated += 1
                continue

            # 2. Unknown source reliability items are excluded (never default to 0.50)
            if item.source_reliability is None:
                excluded_unknown_source += 1
                continue

            # 3. Missing/unknown impact items are excluded from directional weighting
            if not item.potential_impact or item.potential_impact == "UNKNOWN":
                excluded_unknown_impact += 1
                continue

            age_days = max(0.1, (cutoff_utc - item.published_at).total_seconds() / 86400.0)
            time_decay = 0.5 ** (age_days / 20.0)

            impact_multiplier = 1.5 if item.potential_impact == "HIGH" else (1.0 if item.potential_impact == "MEDIUM" else 0.6)
            source_rel = float(item.source_reliability)
            effective_weight = source_rel * time_decay * impact_multiplier

            weighted_score_sum += item.sentiment_score * effective_weight
            total_weight += effective_weight
            scored_rels.append(source_rel)
            sentiment_counts[item.sentiment] = sentiment_counts.get(item.sentiment, 0) + 1

        scored_count = len(scored_rels)
        fused_score = (weighted_score_sum / total_weight) if total_weight > 0 else 0.0
        fused_score = max(-1.0, min(1.0, fused_score))

        if fused_score > 0.15:
            stance = DirectionalStance.BULLISH
            summary = f"Positive news catalysts: {items[0].headline} ({sentiment_counts.get('POSITIVE', 0)} positive events)."
        elif fused_score < -0.15:
            stance = DirectionalStance.BEARISH
            summary = f"Negative disclosure pressure: {items[0].headline} ({sentiment_counts.get('NEGATIVE', 0)} adverse events)."
        else:
            stance = DirectionalStance.NEUTRAL
            summary = "Balanced / neutral news backdrop across recent corporate filings."

        # Mathematically grounded confidence based on verified source reliability and coverage ratio
        if scored_count > 0 and len(items) > 0:
            avg_rel = sum(scored_rels) / scored_count
            coverage_ratio = scored_count / len(items)
            calibrated_confidence = round(avg_rel * coverage_ratio, 3)
        else:
            calibrated_confidence = 0.0

        return IntelligenceEvidence(
            layer=AnalyticalLayer.NEWS,
            direction=stance,
            score=round(fused_score, 4),
            confidence=calibrated_confidence,
            weight=1.2,
            summary=summary,
            details={
                "news_count": len(items),
                "scored_items_count": scored_count,
                "excluded_undated_count": excluded_undated,
                "excluded_unknown_source_count": excluded_unknown_source,
                "excluded_unknown_impact_count": excluded_unknown_impact,
                "confidence_methodology": "EVIDENCE_PROVENANCE_AND_SOURCE_CREDIBILITY",
                "sentiment_distribution": sentiment_counts,
                "latest_headline": items[0].headline if items else None,
                "latest_published_at": items[0].published_at.isoformat() if (items and items[0].published_at) else None,
                "fused_sentiment_score": round(fused_score, 4),
            },
        )


# Backward-compatible alias
NewsIntelligenceEngine = DeepNewsIntelligenceEngine
