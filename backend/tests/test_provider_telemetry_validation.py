"""ECHO Intelligence — Mission 13.2.3 Provider Telemetry & Payload Validation Unit Tests.

Covers:
- Yahoo Finance:
  - Expected instrument identity (including empty/missing/mismatched symbol rejection)
  - Finite positive price validation
  - Explicit source_timestamp inspection without treating retrieval time as source time
  - Absent source timestamp -> freshness UNVERIFIED (not implied fresh)
  - Malformed and future-dated source timestamps rejected
  - Stale source timestamp -> payload VALID, freshness STALE (separated)
  - Telemetry latency covers actual quote retrieval operation, not only health check
- TejHQ:
  - Full row validation, OHLC invariants, non-finite rejection, duplicate/out-of-order rejection
- Twelve Data:
  - Complete OHLCV requires volume (missing/null volume -> INCOMPLETE_MISSING_VOLUME, never VALID)
  - Never converts missing/null volume to 0
  - Rejects malformed, non-finite, negative volume
  - Strict datetime parsing, duplicate and non-monotonic rejection
  - Every record validated (late malformed rows caught)
  - Demo-tier authentication kept separate from data availability
- NSE Bhavcopy:
  - Requires SYMBOL, SERIES, OPEN, HIGH, LOW, CLOSE, TOTTRDQTY, TIMESTAMP
  - Rejects missing/malformed timestamps and mixed session dates
  - Never substitutes missing volume with 0 or missing timestamp with hardcoded date
  - Preserves ZIP CRC check without equating valid ZIP to valid market data
"""

import io
import json
import math
import time
import zipfile
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from backend.app.api.v1.endpoints.market_data import (
    assess_twelve_data_payload,
    assess_yahoo_quote_payload,
    validate_nse_bhavcopy_archive,
    validate_tejhq_payload,
    validate_twelve_data_payload,
    validate_yahoo_quote_payload,
)
from backend.app.main import app
from backend.app.schemas.candle import QuoteData

client = TestClient(app)


# -----------------------------------------------------------------------------
# 1. Yahoo Finance Payload, Provenance & Freshness Tests
# -----------------------------------------------------------------------------
def test_yahoo_quote_validation_valid():
    """Valid quote with positive finite price, matching symbol, and recent source_timestamp passes."""
    now_utc = datetime.now(timezone.utc)
    src_ts = now_utc - timedelta(minutes=15)
    quote = QuoteData(
        symbol="^NSEI",
        exchange_code="NSE",
        price=24150.50,
        change=150.25,
        percent_change=0.62,
        volume=1000000,
        timestamp=src_ts,
        source_timestamp=src_ts,
        receive_timestamp=now_utc,
        data_provider="yfinance",
    )
    is_valid, reason, obs_ts = validate_yahoo_quote_payload(quote, "^NSEI")
    assert is_valid is True
    assert "Valid" in reason
    assert obs_ts == src_ts.isoformat()

    assessment = assess_yahoo_quote_payload(quote, "^NSEI", reference_time=now_utc)
    assert assessment["is_valid"] is True
    assert assessment["payload_validity"] == "VALID"
    assert assessment["freshness_status"] == "FRESH"
    assert assessment["provenance_verified"] is True


def test_yahoo_quote_validation_rejections():
    """Non-finite, negative, boolean, wrong/missing symbol, or None quote rejected."""
    now_utc = datetime.now(timezone.utc)
    assert validate_yahoo_quote_payload(None, "^NSEI")[0] is False

    # Negative price
    q_neg = QuoteData(symbol="^NSEI", exchange_code="NSE", price=-100.0, timestamp=now_utc, source_timestamp=now_utc, data_provider="yfinance")
    assert validate_yahoo_quote_payload(q_neg, "^NSEI")[0] is False

    # Zero price
    q_zero = QuoteData(symbol="^NSEI", exchange_code="NSE", price=0.0, timestamp=now_utc, source_timestamp=now_utc, data_provider="yfinance")
    assert validate_yahoo_quote_payload(q_zero, "^NSEI")[0] is False

    # NaN / Inf price
    q_nan = QuoteData(symbol="^NSEI", exchange_code="NSE", price=float("nan"), timestamp=now_utc, source_timestamp=now_utc, data_provider="yfinance")
    assert validate_yahoo_quote_payload(q_nan, "^NSEI")[0] is False

    q_inf = QuoteData(symbol="^NSEI", exchange_code="NSE", price=float("inf"), timestamp=now_utc, source_timestamp=now_utc, data_provider="yfinance")
    assert validate_yahoo_quote_payload(q_inf, "^NSEI")[0] is False

    # Mismatched symbol
    q_wrong = QuoteData(symbol="RELIANCE.NS", exchange_code="NSE", price=2500.0, timestamp=now_utc, source_timestamp=now_utc, data_provider="yfinance")
    assert validate_yahoo_quote_payload(q_wrong, "^NSEI")[0] is False

    # Empty/missing symbol
    q_empty_sym = SimpleNamespace(symbol="", price=24150.0, source_timestamp=now_utc)
    assert validate_yahoo_quote_payload(q_empty_sym, "^NSEI")[0] is False


def test_yahoo_quote_absent_source_timestamp_marks_freshness_unverified():
    """CRITICAL: Retrieval time must NEVER be treated as source observation time.

    Even when timestamp/receive_timestamp equals now_utc, if source_timestamp is None,
    freshness MUST be UNVERIFIED and observation_timestamp MUST be None.
    """
    now_utc = datetime.now(timezone.utc)
    quote = QuoteData(
        symbol="^NSEI",
        exchange_code="NSE",
        price=24150.50,
        timestamp=now_utc,
        source_timestamp=None,
        receive_timestamp=now_utc,
        data_provider="yfinance",
    )
    # QuoteData validator must preserve source_timestamp=None instead of copying timestamp
    assert quote.source_timestamp is None

    assessment = assess_yahoo_quote_payload(quote, "^NSEI", reference_time=now_utc)
    assert assessment["is_valid"] is True
    assert assessment["payload_validity"] == "VALID"
    assert assessment["freshness_status"] == "UNVERIFIED"
    assert assessment["provenance_verified"] is False
    assert assessment["observation_timestamp"] is None


def test_yahoo_quote_malformed_and_future_timestamps_rejected():
    """Malformed or future-dated source timestamps MUST be rejected."""
    now_utc = datetime.now(timezone.utc)

    # Malformed string timestamp
    q_bad_str = SimpleNamespace(symbol="^NSEI", price=24150.0, source_timestamp="not-a-valid-timestamp")
    res_bad = assess_yahoo_quote_payload(q_bad_str, "^NSEI", reference_time=now_utc)
    assert res_bad["is_valid"] is False
    assert res_bad["payload_validity"] == "INVALID"
    assert res_bad["freshness_status"] == "UNVERIFIED"
    assert "malformed" in res_bad["reason"].lower()

    # Non-datetime / integer timestamp
    q_int = SimpleNamespace(symbol="^NSEI", price=24150.0, source_timestamp=1234567890)
    res_int = assess_yahoo_quote_payload(q_int, "^NSEI", reference_time=now_utc)
    assert res_int["is_valid"] is False
    assert res_int["payload_validity"] == "INVALID"

    # Future-dated timestamp (1 hour in the future)
    q_future = QuoteData(
        symbol="^NSEI",
        exchange_code="NSE",
        price=24150.0,
        timestamp=now_utc + timedelta(hours=1),
        source_timestamp=now_utc + timedelta(hours=1),
        receive_timestamp=now_utc,
        data_provider="yfinance",
    )
    res_future = assess_yahoo_quote_payload(q_future, "^NSEI", reference_time=now_utc)
    assert res_future["is_valid"] is False
    assert res_future["payload_validity"] == "INVALID"
    assert res_future["freshness_status"] == "UNVERIFIED"
    assert "future" in res_future["reason"].lower()


def test_yahoo_quote_stale_timestamp_separated_from_payload_validity():
    """Stale quote has VALID payload semantics but freshness_status == STALE."""
    now_utc = datetime.now(timezone.utc)
    stale_ts = now_utc - timedelta(days=10)
    q_stale = QuoteData(
        symbol="^NSEI",
        exchange_code="NSE",
        price=24150.0,
        timestamp=stale_ts,
        source_timestamp=stale_ts,
        receive_timestamp=now_utc,
        data_provider="yfinance",
    )
    res = assess_yahoo_quote_payload(q_stale, "^NSEI", reference_time=now_utc)
    assert res["is_valid"] is True
    assert res["payload_validity"] == "VALID"
    assert res["freshness_status"] == "STALE"
    assert res["provenance_verified"] is True
    assert res["observation_timestamp"] == stale_ts.isoformat()


def test_telemetry_fails_if_health_check_alone_claims_valid():
    """Telemetry MUST NOT equate reachability with validity."""
    mock_prov = MagicMock()
    mock_prov.check_health.return_value = True
    mock_prov.get_latest_quote.side_effect = RuntimeError("Upstream quote failed")

    with patch("backend.app.api.v1.endpoints.market_data.get_data_provider", return_value=mock_prov):
        res = client.get("/api/v1/market-data/providers-telemetry")
        assert res.status_code == 200
        telemetry = res.json()
        yf_item = next((item for item in telemetry if item["id"] == "yahoo_finance"), None)
        assert yf_item is not None
        assert yf_item["reachability_status"] == "REACHABLE"
        assert yf_item["payload_validity"] in ["NOT_CHECKED", "INVALID"]
        assert yf_item["data_availability"] in ["NOT_VERIFIED", "UNAVAILABLE"]
        assert yf_item["freshness_status"] == "UNVERIFIED"


def test_yahoo_telemetry_latency_covers_quote_retrieval_and_separates_freshness():
    """Telemetry latency must cover get_latest_quote() duration, and absent source timestamp marks freshness UNVERIFIED."""
    now_utc = datetime.now(timezone.utc)
    mock_prov = MagicMock()
    mock_prov.check_health.return_value = True

    def slow_quote(symbol, exchange):
        time.sleep(0.035)
        return QuoteData(
            symbol=symbol,
            exchange_code=exchange,
            price=24200.0,
            timestamp=now_utc,
            source_timestamp=None,
            receive_timestamp=now_utc,
            data_provider="yfinance",
        )

    mock_prov.get_latest_quote.side_effect = slow_quote

    with patch("backend.app.api.v1.endpoints.market_data.get_data_provider", return_value=mock_prov), \
         patch("urllib.request.urlopen", side_effect=OSError("Offline mock")):
        res = client.get("/api/v1/market-data/providers-telemetry")
        assert res.status_code == 200
        yf_item = next(item for item in res.json() if item["id"] == "yahoo_finance")
        assert yf_item["reachability_status"] == "REACHABLE"
        assert yf_item["payload_validity"] == "VALID"
        assert yf_item["freshness_status"] == "UNVERIFIED"
        assert yf_item["market_session_date"] is None
        assert yf_item["latency_ms"] >= 30.0


# -----------------------------------------------------------------------------
# 2. TejHQ Payload Validation Tests
# -----------------------------------------------------------------------------
def test_tejhq_validation_valid():
    """TejHQ payload with valid ordered rows passes."""
    payload = {
        "data": [
            {"date": "2024-01-01", "open": 100.0, "high": 105.0, "low": 99.0, "close": 102.0, "volume": 5000},
            {"date": "2024-01-02", "open": 102.0, "high": 108.0, "low": 101.0, "close": 106.0, "volume": 6000},
            {"date": "2024-01-03", "open": 106.0, "high": 107.0, "low": 103.0, "close": 104.0, "volume": 4500},
        ]
    }
    is_valid, malformed_cnt, reason, date_str = validate_tejhq_payload(payload)
    assert is_valid is True
    assert malformed_cnt == 0
    assert date_str == "2024-01-03"


def test_tejhq_validation_empty_or_schema_invalid():
    """Empty payload or missing required keys rejected."""
    assert validate_tejhq_payload({})[0] is False
    assert validate_tejhq_payload({"data": []})[0] is False
    bad_keys = {"data": [{"date": "2024-01-01", "open": 100.0, "close": 102.0}]}
    is_valid, malformed_cnt, _, _ = validate_tejhq_payload(bad_keys)
    assert is_valid is False
    assert malformed_cnt > 0


def test_tejhq_validation_ohlc_invariants_and_nonfinite():
    """Invalid OHLC (high < low) or non-finite values rejected."""
    p_high_low = {"data": [{"date": "2024-01-01", "open": 100.0, "high": 90.0, "low": 95.0, "close": 92.0, "volume": 1000}]}
    assert validate_tejhq_payload(p_high_low)[0] is False

    p_neg = {"data": [{"date": "2024-01-01", "open": -10.0, "high": 100.0, "low": 90.0, "close": 95.0, "volume": 1000}]}
    assert validate_tejhq_payload(p_neg)[0] is False

    p_nan = {"data": [{"date": "2024-01-01", "open": float("nan"), "high": 100.0, "low": 90.0, "close": 95.0, "volume": 1000}]}
    assert validate_tejhq_payload(p_nan)[0] is False

    p_inf = {"data": [{"date": "2024-01-01", "open": 100.0, "high": float("inf"), "low": 90.0, "close": 95.0, "volume": 1000}]}
    assert validate_tejhq_payload(p_inf)[0] is False


def test_tejhq_validation_duplicate_and_out_of_order_dates():
    """Duplicate dates or non-chronological dates rejected."""
    p_dup = {
        "data": [
            {"date": "2024-01-01", "open": 100.0, "high": 105.0, "low": 99.0, "close": 102.0, "volume": 5000},
            {"date": "2024-01-01", "open": 102.0, "high": 106.0, "low": 101.0, "close": 105.0, "volume": 6000},
        ]
    }
    is_valid, malformed_cnt, reason, _ = validate_tejhq_payload(p_dup)
    assert is_valid is False
    assert "duplicate" in reason.lower()

    p_order = {
        "data": [
            {"date": "2024-01-05", "open": 100.0, "high": 105.0, "low": 99.0, "close": 102.0, "volume": 5000},
            {"date": "2024-01-02", "open": 102.0, "high": 106.0, "low": 101.0, "close": 105.0, "volume": 6000},
        ]
    }
    is_valid, malformed_cnt, reason, _ = validate_tejhq_payload(p_order)
    assert is_valid is False
    assert "out-of-order" in reason.lower()


# -----------------------------------------------------------------------------
# 3. Twelve Data Strict OHLCV Completeness Tests
# -----------------------------------------------------------------------------
def test_twelve_data_validation_valid():
    """Valid Twelve Data payload with complete OHLCV including volume passes."""
    payload = {
        "values": [
            {"datetime": "2024-01-03", "open": "180.0", "high": "185.0", "low": "179.0", "close": "182.0", "volume": "500000"},
            {"datetime": "2024-01-02", "open": "178.0", "high": "181.0", "low": "177.0", "close": "180.0", "volume": "400000"},
            {"datetime": "2024-01-01", "open": "175.0", "high": "179.0", "low": "174.0", "close": "178.0", "volume": "350000"},
        ]
    }
    is_valid, malformed_cnt, reason, session_date = validate_twelve_data_payload(payload)
    assert is_valid is True
    assert malformed_cnt == 0
    assert session_date == "2024-01-03"
    res = assess_twelve_data_payload(payload)
    assert res["status_label"] == "VALID"


def test_twelve_data_missing_or_null_volume_rejected_and_distinct():
    """Missing or null volume MUST NOT convert to 0 and MUST NOT return VALID."""
    # Missing volume key
    missing_vol = {
        "values": [
            {"datetime": "2024-01-02", "open": "180.0", "high": "185.0", "low": "179.0", "close": "182.0"},
            {"datetime": "2024-01-01", "open": "178.0", "high": "181.0", "low": "177.0", "close": "180.0"},
        ]
    }
    is_valid, malformed_cnt, reason, session_date = validate_twelve_data_payload(missing_vol)
    assert is_valid is False
    assert malformed_cnt == 2
    assert "volume" in reason.lower()
    res = assess_twelve_data_payload(missing_vol)
    assert res["status_label"] == "INCOMPLETE_MISSING_VOLUME"
    assert res["missing_volume_count"] == 2
    assert session_date == "2024-01-02"

    # Null volume
    null_vol = {
        "values": [
            {"datetime": "2024-01-01", "open": "180.0", "high": "185.0", "low": "179.0", "close": "182.0", "volume": None}
        ]
    }
    res_null = assess_twelve_data_payload(null_vol)
    assert res_null["is_valid"] is False
    assert res_null["status_label"] == "INCOMPLETE_MISSING_VOLUME"


def test_twelve_data_invalid_volume_rejections():
    """Malformed, non-finite, empty, or negative volume rejected as INVALID."""
    for bad_vol in ["abc", "", "NaN", "inf", "-inf", "-10", -5, True]:
        payload = {
            "values": [
                {"datetime": "2024-01-01", "open": "180.0", "high": "185.0", "low": "179.0", "close": "182.0", "volume": bad_vol}
            ]
        }
        res = assess_twelve_data_payload(payload)
        assert res["is_valid"] is False
        assert res["status_label"] == "INVALID"


def test_twelve_data_invalid_timestamps_duplicates_and_non_monotonic():
    """Invalid datetime strings, duplicates, non-monotonic order, and late corrupt rows rejected."""
    # Unparseable timestamps (including prefix-with-trailing-garbage)
    for bad_dt in ["not-a-date", "2024-01-01garbage", "2024-13-45", None, 20240101]:
        p_bad_ts = {
            "values": [
                {"datetime": bad_dt, "open": "180.0", "high": "185.0", "low": "179.0", "close": "182.0", "volume": "1000"}
            ]
        }
        assert validate_twelve_data_payload(p_bad_ts)[0] is False

    # Duplicate timestamps
    dup_payload = {
        "values": [
            {"datetime": "2024-01-01", "open": "180.0", "high": "185.0", "low": "179.0", "close": "182.0", "volume": "1000"},
            {"datetime": "2024-01-01", "open": "181.0", "high": "186.0", "low": "180.0", "close": "183.0", "volume": "1100"},
        ]
    }
    assert validate_twelve_data_payload(dup_payload)[0] is False

    # Non-monotonic timestamps (Jan 01 -> Jan 03 -> Jan 02)
    non_mono_payload = {
        "values": [
            {"datetime": "2024-01-01", "open": "175.0", "high": "179.0", "low": "174.0", "close": "178.0", "volume": "1000"},
            {"datetime": "2024-01-03", "open": "180.0", "high": "185.0", "low": "179.0", "close": "182.0", "volume": "1000"},
            {"datetime": "2024-01-02", "open": "178.0", "high": "181.0", "low": "177.0", "close": "180.0", "volume": "1000"},
        ]
    }
    is_valid, malformed_cnt, reason, _ = validate_twelve_data_payload(non_mono_payload)
    assert is_valid is False
    assert "non-monotonic" in reason.lower()

    # Corrupt final row proves every record is validated
    late_corrupt = {
        "values": [
            {"datetime": "2024-01-03", "open": "180.0", "high": "185.0", "low": "179.0", "close": "182.0", "volume": "1000"},
            {"datetime": "2024-01-02", "open": "178.0", "high": "181.0", "low": "177.0", "close": "180.0", "volume": "1000"},
            {"datetime": "2024-01-01", "open": "175.0", "high": "170.0", "low": "174.0", "close": "178.0", "volume": "1000"},
        ]
    }
    assert validate_twelve_data_payload(late_corrupt)[0] is False


def test_twelve_data_validation_rejections():
    """Error status, empty values, and non-finite OHLC values rejected."""
    err_payload = {"status": "error", "code": 401, "message": "API key limit exceeded"}
    assert validate_twelve_data_payload(err_payload)[0] is False
    assert validate_twelve_data_payload({"values": []})[0] is False

    nan_payload = {
        "values": [
            {"datetime": "2024-01-01", "open": "NaN", "high": "185.0", "low": "179.0", "close": "182.0", "volume": "1000"}
        ]
    }
    assert validate_twelve_data_payload(nan_payload)[0] is False


def test_twelve_data_telemetry_incomplete_volume_keeps_auth_separate():
    """Telemetry must mark missing-volume Twelve Data payload INCOMPLETE_MISSING_VOLUME and keep DEMO_ONLY auth separate."""
    mock_td = json.dumps({
        "values": [
            {"datetime": "2024-01-02", "open": "180.0", "high": "185.0", "low": "179.0", "close": "182.0"},
            {"datetime": "2024-01-01", "open": "178.0", "high": "181.0", "low": "177.0", "close": "180.0"},
        ]
    }).encode("utf-8")

    def fake_urlopen(req, timeout=5):
        url = req.full_url if hasattr(req, "full_url") else str(req)
        if "twelvedata.com" in url:
            resp = MagicMock()
            resp.status = 200
            resp.read.return_value = mock_td
            cm = MagicMock()
            cm.__enter__.return_value = resp
            return cm
        raise OSError("Mock offline for other providers")

    mock_prov = MagicMock()
    mock_prov.check_health.return_value = False

    with patch("backend.app.api.v1.endpoints.market_data.get_data_provider", return_value=mock_prov), \
         patch("urllib.request.urlopen", side_effect=fake_urlopen):
        res = client.get("/api/v1/market-data/providers-telemetry")
        assert res.status_code == 200
        td_item = next(item for item in res.json() if item["id"] == "twelve_data")
        assert td_item["authentication_status"] == "DEMO_ONLY"
        assert td_item["reachability_status"] == "REACHABLE"
        assert td_item["payload_validity"] == "INCOMPLETE_MISSING_VOLUME"
        assert td_item["payload_validity"] != "VALID"
        assert td_item["data_availability"] == "PARTIAL_NO_VOLUME"


# -----------------------------------------------------------------------------
# 4. NSE Bhavcopy Complete Record Validation Tests
# -----------------------------------------------------------------------------
def _create_mock_zip(csv_content: str, filename: str = "cm01JAN2024bhav.csv") -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(filename, csv_content)
    return buf.getvalue()


def test_nse_bhavcopy_validation_valid():
    """Valid multi-row ZIP with all required headers, volume, and consistent timestamps passes."""
    csv_text = (
        "SYMBOL,SERIES,OPEN,HIGH,LOW,CLOSE,LAST,PREVCLOSE,TOTTRDQTY,TOTTRDVAL,TIMESTAMP,TOTALTRADES,ISIN\n"
        "RELIANCE,EQ,2500.0,2550.0,2490.0,2520.0,2522.0,2480.0,1500000,3780000000,01-JAN-2024,85000,INE002A01018\n"
        "TCS,EQ,3800.0,3850.0,3790.0,3820.0,3825.0,3775.0,800000,3056000000,01-JAN-2024,45000,INE467B01029\n"
        "INFY,EQ,1500.0,1530.0,1495.0,1525.0,1524.0,1498.0,1200000,1830000000,01-JAN-2024,62000,INE009A01021\n"
    )
    zip_bytes = _create_mock_zip(csv_text)
    is_valid, rec_cnt, malformed_cnt, reason, session_date = validate_nse_bhavcopy_archive(zip_bytes)
    assert is_valid is True
    assert rec_cnt == 3
    assert malformed_cnt == 0
    assert session_date == "2024-01-01"


def test_nse_bhavcopy_validation_missing_volume_or_timestamp_rejected():
    """Missing TOTTRDQTY or TIMESTAMP headers/values MUST be rejected (never defaulted to 0 or hardcoded date)."""
    # Missing TOTTRDQTY header
    no_vol_col = (
        "SYMBOL,SERIES,OPEN,HIGH,LOW,CLOSE,TIMESTAMP\n"
        "RELIANCE,EQ,2500.0,2550.0,2490.0,2520.0,01-JAN-2024\n"
    )
    assert validate_nse_bhavcopy_archive(_create_mock_zip(no_vol_col))[0] is False

    # Missing TIMESTAMP header
    no_ts_col = (
        "SYMBOL,SERIES,OPEN,HIGH,LOW,CLOSE,TOTTRDQTY\n"
        "RELIANCE,EQ,2500.0,2550.0,2490.0,2520.0,1500000\n"
    )
    assert validate_nse_bhavcopy_archive(_create_mock_zip(no_ts_col))[0] is False

    # Empty TOTTRDQTY value on a row
    empty_vol = (
        "SYMBOL,SERIES,OPEN,HIGH,LOW,CLOSE,TOTTRDQTY,TIMESTAMP\n"
        "RELIANCE,EQ,2500.0,2550.0,2490.0,2520.0,,01-JAN-2024\n"
    )
    is_valid, _, malformed_cnt, reason, _ = validate_nse_bhavcopy_archive(_create_mock_zip(empty_vol))
    assert is_valid is False
    assert malformed_cnt > 0
    assert "tottrdqty" in reason.lower()

    # Empty TIMESTAMP value on a row
    empty_ts = (
        "SYMBOL,SERIES,OPEN,HIGH,LOW,CLOSE,TOTTRDQTY,TIMESTAMP\n"
        "RELIANCE,EQ,2500.0,2550.0,2490.0,2520.0,1500000,\n"
    )
    is_valid, _, malformed_cnt, reason, session_date = validate_nse_bhavcopy_archive(_create_mock_zip(empty_ts))
    assert is_valid is False
    assert malformed_cnt > 0
    assert session_date is None


def test_nse_bhavcopy_validation_malformed_timestamp_and_mixed_dates():
    """Malformed timestamps, mixed session dates, and malformed late rows MUST be rejected."""
    # Malformed timestamp
    bad_ts = (
        "SYMBOL,SERIES,OPEN,HIGH,LOW,CLOSE,TOTTRDQTY,TIMESTAMP\n"
        "RELIANCE,EQ,2500.0,2550.0,2490.0,2520.0,1500000,NOT-A-DATE\n"
    )
    is_valid, _, malformed_cnt, reason, session_date = validate_nse_bhavcopy_archive(_create_mock_zip(bad_ts))
    assert is_valid is False
    assert "timestamp" in reason.lower()
    assert session_date is None

    # Trailing garbage on timestamp
    trailing_ts = (
        "SYMBOL,SERIES,OPEN,HIGH,LOW,CLOSE,TOTTRDQTY,TIMESTAMP\n"
        "RELIANCE,EQ,2500.0,2550.0,2490.0,2520.0,1500000,01-JAN-2024GARBAGE\n"
    )
    assert validate_nse_bhavcopy_archive(_create_mock_zip(trailing_ts))[0] is False

    # Mixed session dates in a single-session archive
    mixed_dates = (
        "SYMBOL,SERIES,OPEN,HIGH,LOW,CLOSE,TOTTRDQTY,TIMESTAMP\n"
        "RELIANCE,EQ,2500.0,2550.0,2490.0,2520.0,1500000,01-JAN-2024\n"
        "TCS,EQ,3800.0,3850.0,3790.0,3820.0,800000,02-JAN-2024\n"
    )
    is_valid, rec_cnt, malformed_cnt, reason, session_date = validate_nse_bhavcopy_archive(_create_mock_zip(mixed_dates))
    assert is_valid is False
    assert rec_cnt == 2
    assert malformed_cnt >= 1
    assert "inconsistent" in reason.lower() or "mixed" in reason.lower()
    assert session_date is None

    # Malformed second row after valid first row
    bad_second = (
        "SYMBOL,SERIES,OPEN,HIGH,LOW,CLOSE,TOTTRDQTY,TIMESTAMP\n"
        "RELIANCE,EQ,2500.0,2550.0,2490.0,2520.0,1500000,01-JAN-2024\n"
        "TCS,EQ,3800.0,3850.0,3790.0,3820.0,-10,01-JAN-2024\n"
    )
    is_valid, rec_cnt, malformed_cnt, _, _ = validate_nse_bhavcopy_archive(_create_mock_zip(bad_second))
    assert is_valid is False
    assert rec_cnt == 1
    assert malformed_cnt == 1


def test_nse_bhavcopy_validation_corrupted_or_invalid():
    """Corrupted ZIP, missing CSV, missing headers, or OHLC violations rejected."""
    assert validate_nse_bhavcopy_archive(b"PK\x03\x04corrupted_payload")[0] is False

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("readme.txt", "No csv here")
    assert validate_nse_bhavcopy_archive(buf.getvalue())[0] is False

    bad_csv = "SYMBOL,SERIES,CLOSE\nRELIANCE,EQ,2500.0\n"
    assert validate_nse_bhavcopy_archive(_create_mock_zip(bad_csv))[0] is False

    inv_csv = (
        "SYMBOL,SERIES,OPEN,HIGH,LOW,CLOSE,TOTTRDQTY,TIMESTAMP\n"
        "RELIANCE,EQ,2500.0,2400.0,2450.0,2420.0,1500000,01-JAN-2024\n"
    )
    is_valid, rec_cnt, malformed_cnt, reason, _ = validate_nse_bhavcopy_archive(_create_mock_zip(inv_csv))
    assert is_valid is False
    assert malformed_cnt > 0
    assert "invariant" in reason.lower()


def test_nse_telemetry_does_not_hardcode_session_date_when_invalid():
    """NSE telemetry must NOT fall back to hardcoded 2024-01-01 if CSV lacks valid session date."""
    bad_csv = (
        "SYMBOL,SERIES,OPEN,HIGH,LOW,CLOSE,TOTTRDQTY,TIMESTAMP\n"
        "RELIANCE,EQ,2500.0,2550.0,2490.0,2520.0,1500000,\n"
    )
    bad_zip = _create_mock_zip(bad_csv)

    def fake_urlopen(req, timeout=5):
        url = req.full_url if hasattr(req, "full_url") else str(req)
        if "nseindia.com" in url:
            resp = MagicMock()
            resp.status = 200
            resp.read.return_value = bad_zip
            cm = MagicMock()
            cm.__enter__.return_value = resp
            return cm
        raise OSError("Mock offline")

    mock_prov = MagicMock()
    mock_prov.check_health.return_value = False

    with patch("backend.app.api.v1.endpoints.market_data.get_data_provider", return_value=mock_prov), \
         patch("urllib.request.urlopen", side_effect=fake_urlopen):
        res = client.get("/api/v1/market-data/providers-telemetry")
        assert res.status_code == 200
        nse_item = next(item for item in res.json() if item["id"] == "nse_bhavcopy")
        assert nse_item["reachability_status"] == "REACHABLE"
        assert nse_item["payload_validity"] == "INVALID"
        assert nse_item["data_availability"] == "UNAVAILABLE"
        assert nse_item["market_session_date"] is None
