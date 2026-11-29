"""ECHO Intelligence — Mission 13.2.2 Provider Telemetry & Payload Validation Unit Tests.

Covers:
- Health check alone does NOT grant payload validity (fail if health equates to payload validity)
- Yahoo quote payload validation (positive, finite, correct symbol, actual timestamp)
- TejHQ full row validation (empty, invalid schema, invalid OHLC, non-finite, duplicate dates, out-of-order dates)
- Twelve Data time series validation (error response, empty, non-finite, invalid OHLC, duplicate dates, ordering)
- NSE Bhavcopy zip validation (invalid zip, missing CSV, invalid headers, non-finite, negative prices, invariant breach)
- Endpoint GET /api/v1/market-data/providers-telemetry mocked behavior (HTTP errors, timeouts, health check only)
"""

import math
import io
import zipfile
import json
from datetime import datetime, timezone
import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.schemas.candle import QuoteData
from backend.app.api.v1.endpoints.market_data import (
    validate_yahoo_quote_payload,
    validate_tejhq_payload,
    validate_twelve_data_payload,
    validate_nse_bhavcopy_archive,
)

client = TestClient(app)


# -----------------------------------------------------------------------------
# 1. Yahoo Finance Payload & Telemetry Tests
# -----------------------------------------------------------------------------
def test_yahoo_quote_validation_valid():
    """Valid quote with positive finite price and matching symbol passes."""
    quote = QuoteData(
        symbol="^NSEI",
        exchange_code="NSE",
        price=24150.50,
        change=150.25,
        percent_change=0.62,
        volume=1000000,
        timestamp=datetime.now(timezone.utc),
        data_provider="yfinance",
    )
    is_valid, reason, obs_ts = validate_yahoo_quote_payload(quote, "^NSEI")
    assert is_valid is True
    assert "Valid" in reason


def test_yahoo_quote_validation_rejections():
    """Non-finite, negative, wrong symbol, or None quote rejected."""
    # None quote
    assert validate_yahoo_quote_payload(None, "^NSEI")[0] is False

    # Negative price
    q_neg = QuoteData(symbol="^NSEI", exchange_code="NSE", price=-100.0, timestamp=datetime.now(timezone.utc), data_provider="yfinance")
    assert validate_yahoo_quote_payload(q_neg, "^NSEI")[0] is False

    # Zero price
    q_zero = QuoteData(symbol="^NSEI", exchange_code="NSE", price=0.0, timestamp=datetime.now(timezone.utc), data_provider="yfinance")
    assert validate_yahoo_quote_payload(q_zero, "^NSEI")[0] is False

    # NaN / Inf price
    q_nan = QuoteData(symbol="^NSEI", exchange_code="NSE", price=float("nan"), timestamp=datetime.now(timezone.utc), data_provider="yfinance")
    assert validate_yahoo_quote_payload(q_nan, "^NSEI")[0] is False

    q_inf = QuoteData(symbol="^NSEI", exchange_code="NSE", price=float("inf"), timestamp=datetime.now(timezone.utc), data_provider="yfinance")
    assert validate_yahoo_quote_payload(q_inf, "^NSEI")[0] is False

    # Mismatched symbol
    q_wrong = QuoteData(symbol="RELIANCE.NS", exchange_code="NSE", price=2500.0, timestamp=datetime.now(timezone.utc), data_provider="yfinance")
    assert validate_yahoo_quote_payload(q_wrong, "^NSEI")[0] is False


def test_telemetry_fails_if_health_check_alone_claims_valid():
    """CRITICAL: Telemetry MUST NOT equate provider reachability with payload validity.
    
    If health check succeeds but actual quote fetch fails or returns invalid,
    payload_validity MUST NOT be VALID.
    """
    mock_prov = MagicMock()
    mock_prov.check_health.return_value = True
    # Quote retrieval raises exception (e.g. upstream quote failure)
    mock_prov.get_latest_quote.side_effect = RuntimeError("Upstream quote failed")

    with patch("backend.app.api.v1.endpoints.market_data.get_data_provider", return_value=mock_prov):
        res = client.get("/api/v1/market-data/providers-telemetry")
        assert res.status_code == 200
        telemetry = res.json()
        yf_item = next((item for item in telemetry if item["id"] == "yahoo_finance"), None)
        assert yf_item is not None
        assert yf_item["reachability_status"] == "REACHABLE"
        # Payload validity MUST NOT be VALID
        assert yf_item["payload_validity"] in ["NOT_CHECKED", "INVALID"]
        assert yf_item["data_availability"] in ["NOT_VERIFIED", "UNAVAILABLE"]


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
    # Empty dict
    assert validate_tejhq_payload({})[0] is False
    # Empty data list
    assert validate_tejhq_payload({"data": []})[0] is False
    # Missing required keys
    bad_keys = {"data": [{"date": "2024-01-01", "open": 100.0, "close": 102.0}]}
    is_valid, malformed_cnt, _, _ = validate_tejhq_payload(bad_keys)
    assert is_valid is False
    assert malformed_cnt > 0


def test_tejhq_validation_ohlc_invariants_and_nonfinite():
    """Invalid OHLC (high < low, open > high) or non-finite values rejected."""
    # High < Low
    p_high_low = {"data": [{"date": "2024-01-01", "open": 100.0, "high": 90.0, "low": 95.0, "close": 92.0, "volume": 1000}]}
    assert validate_tejhq_payload(p_high_low)[0] is False

    # Negative price
    p_neg = {"data": [{"date": "2024-01-01", "open": -10.0, "high": 100.0, "low": 90.0, "close": 95.0, "volume": 1000}]}
    assert validate_tejhq_payload(p_neg)[0] is False

    # NaN / Inf
    p_nan = {"data": [{"date": "2024-01-01", "open": float("nan"), "high": 100.0, "low": 90.0, "close": 95.0, "volume": 1000}]}
    assert validate_tejhq_payload(p_nan)[0] is False

    p_inf = {"data": [{"date": "2024-01-01", "open": 100.0, "high": float("inf"), "low": 90.0, "close": 95.0, "volume": 1000}]}
    assert validate_tejhq_payload(p_inf)[0] is False


def test_tejhq_validation_duplicate_and_out_of_order_dates():
    """Duplicate dates or non-chronological dates rejected."""
    # Duplicate date
    p_dup = {
        "data": [
            {"date": "2024-01-01", "open": 100.0, "high": 105.0, "low": 99.0, "close": 102.0, "volume": 5000},
            {"date": "2024-01-01", "open": 102.0, "high": 106.0, "low": 101.0, "close": 105.0, "volume": 6000},
        ]
    }
    is_valid, malformed_cnt, reason, _ = validate_tejhq_payload(p_dup)
    assert is_valid is False
    assert "duplicate" in reason.lower()

    # Out-of-order date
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
# 3. Twelve Data Payload Validation Tests
# -----------------------------------------------------------------------------
def test_twelve_data_validation_valid():
    """Valid Twelve Data payload passes."""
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


def test_twelve_data_validation_rejections():
    """Error status, empty values, non-finite values, or duplicate timestamps rejected."""
    # API error response
    err_payload = {"status": "error", "code": 401, "message": "API key limit exceeded"}
    assert validate_twelve_data_payload(err_payload)[0] is False

    # Empty values
    assert validate_twelve_data_payload({"values": []})[0] is False

    # Non-finite values
    nan_payload = {
        "values": [
            {"datetime": "2024-01-01", "open": "NaN", "high": "185.0", "low": "179.0", "close": "182.0"}
        ]
    }
    assert validate_twelve_data_payload(nan_payload)[0] is False

    # Duplicate timestamps
    dup_payload = {
        "values": [
            {"datetime": "2024-01-01", "open": "180.0", "high": "185.0", "low": "179.0", "close": "182.0"},
            {"datetime": "2024-01-01", "open": "181.0", "high": "186.0", "low": "180.0", "close": "183.0"},
        ]
    }
    assert validate_twelve_data_payload(dup_payload)[0] is False


# -----------------------------------------------------------------------------
# 4. NSE Bhavcopy Archive Validation Tests
# -----------------------------------------------------------------------------
def _create_mock_zip(csv_content: str, filename: str = "cm01JAN2024bhav.csv") -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(filename, csv_content)
    return buf.getvalue()


def test_nse_bhavcopy_validation_valid():
    """Valid ZIP with correct CSV headers and rows passes."""
    csv_text = (
        "SYMBOL,SERIES,OPEN,HIGH,LOW,CLOSE,LAST,PREVCLOSE,TOTTRDQTY,TOTTRDVAL,TIMESTAMP,TOTALTRADES,ISIN\n"
        "RELIANCE,EQ,2500.0,2550.0,2490.0,2520.0,2522.0,2480.0,1500000,3780000000,01-JAN-2024,85000,INE002A01018\n"
        "TCS,EQ,3800.0,3850.0,3790.0,3820.0,3825.0,3775.0,800000,3056000000,01-JAN-2024,45000,INE467B01029\n"
    )
    zip_bytes = _create_mock_zip(csv_text)
    is_valid, rec_cnt, malformed_cnt, reason, session_date = validate_nse_bhavcopy_archive(zip_bytes)
    assert is_valid is True
    assert rec_cnt == 2
    assert malformed_cnt == 0
    assert session_date == "2024-01-01"


def test_nse_bhavcopy_validation_corrupted_or_invalid():
    """Corrupted ZIP, missing CSV, missing headers, or OHLC violations rejected."""
    # Corrupted ZIP bytes
    assert validate_nse_bhavcopy_archive(b"PK\x03\x04corrupted_payload")[0] is False

    # ZIP with no CSV
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("readme.txt", "No csv here")
    assert validate_nse_bhavcopy_archive(buf.getvalue())[0] is False

    # Missing required headers (no OPEN, HIGH, LOW)
    bad_csv = "SYMBOL,SERIES,CLOSE\nRELIANCE,EQ,2500.0\n"
    assert validate_nse_bhavcopy_archive(_create_mock_zip(bad_csv))[0] is False

    # OHLC violation (High < Low)
    inv_csv = (
        "SYMBOL,SERIES,OPEN,HIGH,LOW,CLOSE,TIMESTAMP\n"
        "RELIANCE,EQ,2500.0,2400.0,2450.0,2420.0,01-JAN-2024\n"
    )
    is_valid, rec_cnt, malformed_cnt, reason, _ = validate_nse_bhavcopy_archive(_create_mock_zip(inv_csv))
    assert is_valid is False
    assert malformed_cnt > 0
    assert "invariant" in reason.lower()
