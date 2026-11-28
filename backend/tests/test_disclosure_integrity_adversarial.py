"""Adversarial tests for Disclosure Source Integrity, Byte Hashing & Timezones (Mission 12.1.2).

Verifies that individual disclosure payloads have individual hashes (never batch hash),
timestamps are parsed using Asia/Kolkata timezone and converted to UTC, materiality and
confidence are computed dynamically, and BSE produces parsed disclosures or safe blocked status.
"""

import pytest
import json
import hashlib
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from unittest.mock import MagicMock, patch

from backend.app.intelligence.disclosure_provider import (
    NSECorporateAnnouncementsProvider,
    BSECorporateAnnouncementsProvider,
    calculate_disclosure_materiality,
    calculate_extraction_confidence,
)
from backend.app.intelligence.provenance import sha256_bytes, sha256_canonical_json


def test_individual_announcement_payload_hashing():
    """Verify each announcement gets its own individual payload hash, distinct from batch response hash."""
    provider = NSECorporateAnnouncementsProvider()

    # Mock NSE response with 2 distinct announcements
    item_1 = {
        "symbol": "TCS",
        "desc": "Outcome of Board Meeting for Dividend",
        "sm_name": "TCS",
        "an_dt": "28-Nov-2026 11:30:00",
        "attFilePath": "https://nsearchives.nseindia.com/corporate/tcs_div.pdf",
    }
    item_2 = {
        "symbol": "TCS",
        "desc": "Financial Results for Q2 FY27",
        "sm_name": "TCS",
        "an_dt": "28-Nov-2026 12:45:00",
        "attFilePath": "https://nsearchives.nseindia.com/corporate/tcs_res.pdf",
    }
    mock_batch = [item_1, item_2]
    mock_bytes = json.dumps(mock_batch).encode("utf-8")
    batch_hash = sha256_bytes(mock_bytes)

    mock_resp = MagicMock()
    mock_resp.read.return_value = mock_bytes
    mock_resp.status = 200
    mock_resp.__enter__.return_value = mock_resp

    with patch("urllib.request.urlopen", return_value=mock_resp):
        disclosures = provider.fetch_disclosures("TCS")
        assert len(disclosures) == 2

        # Hashes of item 1 and item 2 must be different from each other AND different from batch_hash
        hash_1 = disclosures[0]["original_payload_hash"]
        hash_2 = disclosures[1]["original_payload_hash"]

        assert hash_1 != hash_2, "Individual announcement hashes must not be identical"
        assert hash_1 != batch_hash, "Individual announcement hash must not be the batch response hash"
        assert hash_2 != batch_hash, "Individual announcement hash must not be the batch response hash"

        # Verify hash matches canonical JSON of that specific item
        expected_hash_1 = sha256_canonical_json(item_1)
        assert hash_1 == expected_hash_1, "Payload hash must match sha256_canonical_json of the announcement"


def test_nse_timestamp_timezone_conversion():
    """Verify naive NSE announcement timestamps are interpreted as Asia/Kolkata and converted to UTC."""
    provider = NSECorporateAnnouncementsProvider()

    # Broadcast at 14:30:00 IST on 2026-11-28
    # 14:30 IST = 09:00 UTC (IST is UTC+5:30)
    item = {
        "symbol": "INFY",
        "desc": "Board Meeting intimation",
        "an_dt": "28-Nov-2026 14:30:00",
    }
    mock_bytes = json.dumps([item]).encode("utf-8")
    mock_resp = MagicMock()
    mock_resp.read.return_value = mock_bytes
    mock_resp.status = 200
    mock_resp.__enter__.return_value = mock_resp

    with patch("urllib.request.urlopen", return_value=mock_resp):
        disclosures = provider.fetch_disclosures("INFY")
        assert len(disclosures) == 1
        disc = disclosures[0]

        pub_utc = datetime.fromisoformat(disc["published_at"])
        assert pub_utc.tzinfo is not None
        # Must be 09:00 UTC
        assert pub_utc.hour == 9
        assert pub_utc.minute == 0
        assert disc["provenance"]["provider_response_metadata"]["source_timezone"] == "Asia/Kolkata"


def test_dynamic_disclosure_materiality_and_confidence():
    """Verify materiality and confidence vary dynamically by category and document presence."""
    assert calculate_disclosure_materiality("FINANCIAL_RESULTS") == 0.90
    assert calculate_disclosure_materiality("BOARD_MEETING") == 0.55
    assert calculate_disclosure_materiality("DIVIDEND") == 0.70

    # With attachment URL and long details -> higher confidence
    rich_item = {"attFilePath": "https://nse.com/doc.pdf", "desc": "Detailed press release regarding global expansion and earnings release"}
    conf_rich = calculate_extraction_confidence(rich_item)

    # Without attachment URL and short details -> lower confidence
    sparse_item = {"desc": "Short note"}
    conf_sparse = calculate_extraction_confidence(sparse_item)

    assert conf_rich > conf_sparse, f"Rich announcement confidence ({conf_rich}) must exceed sparse ({conf_sparse})"


def test_bse_provider_parsing_and_blocked_dependency():
    """Verify BSE provider parses real JSON on HTTP 200 and safely handles HTTP 403."""
    provider = BSECorporateAnnouncementsProvider()

    # 1. Successful HTTP 200 response with BSE payload structure
    bse_item = {
        "SCRIP_CD": "500325",
        "SLONGNAME": "RELIANCE INDUSTRIES LTD.",
        "NEWSSUB": "Board Meeting for Unaudited Financial Results",
        "HEADLINE": "Reliance Industries Announcements",
        "NEWS_DT": "2026-11-28T15:00:00",
        "ATTACHMENTNAME": "https://www.bseindia.com/doc.pdf",
    }
    mock_bytes = json.dumps([bse_item]).encode("utf-8")
    mock_resp = MagicMock()
    mock_resp.read.return_value = mock_bytes
    mock_resp.__enter__.return_value = mock_resp

    with patch("urllib.request.urlopen", return_value=mock_resp):
        results = provider.fetch_disclosures("RELIANCE")
        assert len(results) == 1
        assert results[0]["symbol"] == "RELIANCE"
        assert "Board Meeting" in results[0]["details"]

    # 2. Blocked HTTP 403 response
    import urllib.error
    http_err = urllib.error.HTTPError(url="https://api.bseindia.com", code=403, msg="Forbidden", hdrs={}, fp=None)
    with patch("urllib.request.urlopen", side_effect=http_err):
        blocked_results = provider.fetch_disclosures("RELIANCE")
        assert blocked_results == [], "Must return empty list on blocked HTTP 403 without throwing unhandled exception"
