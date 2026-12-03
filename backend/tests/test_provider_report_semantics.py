"""ECHO Intelligence — Mission 13.2.3 Provider Validation Report Semantics & Deterministic Harness Tests.

Verifies without requiring live network access:
- Separation of test_execution_passed, market_data_payload_validated, authentication_successful,
  provider_reachable, freshness_verified, provenance_verified, and blocked_by_upstream_controls
- Expected HTTP 401 error-handling test counts as passing test execution, NOT valid market-data payload
- Data validation percentage NEVER inflated by expected error-handling tests
- Reconciliation invariants:
  - total_tests == passing_tests + failed_tests
  - total_tests == valid_market_data_payloads + invalid_or_incomplete_payloads + expected_error_handling_cases
  - blocked_tests <= failed_tests
- Truthful labels for Finnhub AUTH_REQUIRED and Stooq BLOCKED (ANTI_BOT_GATED)
"""

from datetime import datetime, timezone

from backend.scripts.test_market_data_providers import (
    RESULTS,
    compute_provider_summary,
    generate_provider_report_table,
    record_result,
)


def test_error_handling_does_not_inflate_market_data_validation():
    """Expected HTTP 401 error-handling test passes execution but counts as 0 market-data payloads."""
    RESULTS.clear()
    now_iso = datetime.now(timezone.utc).isoformat()

    # 1. Valid Twelve Data OHLCV market data
    record_result(
        provider="Twelve Data",
        endpoint_category="daily_ohlcv",
        instrument="AAPL",
        transport_type="HTTP",
        transport_reachable=True,
        http_status_applicable=True,
        http_status=200,
        http_status_valid=True,
        content_type_applicable=True,
        content_type="application/json",
        content_type_valid=True,
        schema_valid=True,
        records_valid=True,
        records_count=5,
        ohlc_applicable=True,
        ohlc_valid=True,
        timestamp_applicable=True,
        timestamp_valid=True,
        provenance_valid=True,
        freshness_status="DELAYED",
        authentication_status="DEMO_ONLY",
        latency_ms=100.0,
        response_size_bytes=512,
        retrieval_timestamp_utc=now_iso,
        market_data_timestamp_utc="2024-01-15",
    )

    # 2. Incomplete Twelve Data payload (missing volume) -> must fail market data validation
    record_result(
        provider="Twelve Data",
        endpoint_category="quote",
        instrument="AAPL",
        transport_type="HTTP",
        transport_reachable=True,
        http_status_applicable=True,
        http_status=200,
        http_status_valid=True,
        content_type_applicable=True,
        content_type="application/json",
        content_type_valid=True,
        schema_valid=False,
        records_valid=False,
        records_count=1,
        ohlc_applicable=True,
        ohlc_valid=False,
        timestamp_applicable=True,
        timestamp_valid=True,
        provenance_valid=False,
        freshness_status="DELAYED",
        authentication_status="DEMO_ONLY",
        latency_ms=95.0,
        response_size_bytes=256,
        retrieval_timestamp_utc=now_iso,
        market_data_timestamp_utc="2024-01-15",
        error_message="Incomplete OHLCV: missing volume",
        payload_status="INCOMPLETE_MISSING_VOLUME",
    )

    # 3. Expected HTTP 401 error-handling test
    err_entry = record_result(
        provider="Twelve Data",
        endpoint_category="error_handling",
        instrument="DEMO_RESTRICTED_SYM",
        transport_type="HTTP",
        transport_reachable=True,
        http_status_applicable=True,
        http_status=401,
        http_status_valid=True,
        content_type_applicable=True,
        content_type="application/json",
        content_type_valid=True,
        schema_valid=True,
        records_valid=True,
        records_count=1,
        ohlc_applicable=False,
        ohlc_valid=None,
        timestamp_applicable=False,
        timestamp_valid=None,
        provenance_valid=True,
        freshness_status="NOT_APPLICABLE",
        authentication_status="DEMO_ONLY",
        latency_ms=80.0,
        response_size_bytes=180,
        retrieval_timestamp_utc=now_iso,
        market_data_timestamp_utc=None,
    )

    assert err_entry["test_execution_passed"] is True
    assert err_entry["expected_error_handling_case"] is True
    assert err_entry["market_data_payload_validated"] is False
    assert err_entry["payload_incomplete_or_invalid"] is False
    assert err_entry["authentication_successful"] is False
    assert err_entry["freshness_verified"] is False

    summary = compute_provider_summary(list(RESULTS))
    td = summary["by_provider"]["Twelve Data"]
    assert td["total_tests"] == 3
    assert td["passing_tests"] == 2
    assert td["failed_tests"] == 1
    assert td["valid_market_data_payloads"] == 1
    assert td["invalid_or_incomplete_payloads"] == 1
    assert td["expected_error_handling_cases"] == 1
    # Rate must be 1/2 = 50.0%, NOT 2/3 (never inflated by expected error handling)
    assert td["market_data_validation_rate_pct"] == 50.0
    RESULTS.clear()


def test_reconciliation_across_yahoo_finnhub_stooq_and_error_handling():
    """Verify full concept separation across Yahoo unverified quote, Finnhub 401, Stooq block, and error handling."""
    RESULTS.clear()
    now_iso = datetime.now(timezone.utc).isoformat()

    # Yahoo fast_info quote: payload price valid, freshness UNVERIFIED, provenance UNVERIFIED
    yf_q = record_result(
        provider="Yahoo Finance",
        endpoint_category="quote",
        instrument="^NSEI",
        transport_type="LIBRARY",
        transport_reachable=True,
        http_status_applicable=False,
        http_status="NOT_APPLICABLE",
        http_status_valid=None,
        content_type_applicable=False,
        content_type="NOT_APPLICABLE",
        content_type_valid=None,
        schema_valid=True,
        records_valid=True,
        records_count=1,
        ohlc_applicable=False,
        ohlc_valid=None,
        timestamp_applicable=False,
        timestamp_valid=None,
        provenance_valid=False,
        freshness_status="UNVERIFIED",
        authentication_status="NOT_APPLICABLE",
        latency_ms=42.0,
        response_size_bytes=None,
        retrieval_timestamp_utc=now_iso,
        market_data_timestamp_utc=None,
    )
    assert yf_q["provider_reachable"] is True
    assert yf_q["market_data_payload_validated"] is True
    assert yf_q["freshness_verified"] is False
    assert yf_q["provenance_verified"] is False
    assert yf_q["authentication_successful"] is None

    # Finnhub HTTP 401 AUTH_REQUIRED
    fh = record_result(
        provider="Finnhub",
        endpoint_category="quote",
        instrument="AAPL",
        transport_type="HTTP",
        transport_reachable=True,
        http_status_applicable=True,
        http_status=401,
        http_status_valid=False,
        content_type_applicable=True,
        content_type="application/json",
        content_type_valid=True,
        schema_valid=False,
        records_valid=False,
        records_count=0,
        ohlc_applicable=True,
        ohlc_valid=False,
        timestamp_applicable=True,
        timestamp_valid=False,
        provenance_valid=False,
        freshness_status="UNAVAILABLE",
        authentication_status="AUTH_REQUIRED",
        latency_ms=120.0,
        response_size_bytes=0,
        retrieval_timestamp_utc=now_iso,
        error_message="HTTP 401 Unauthorized",
    )
    assert fh["test_execution_passed"] is False
    assert fh["market_data_payload_validated"] is False
    assert fh["payload_incomplete_or_invalid"] is True
    assert fh["authentication_successful"] is False
    assert fh["blocked_by_upstream_controls"] is False

    # Stooq anti-bot HTML block
    st = record_result(
        provider="Stooq",
        endpoint_category="daily_csv",
        instrument="AAPL",
        transport_type="HTTP",
        transport_reachable=True,
        http_status_applicable=True,
        http_status=200,
        http_status_valid=False,
        content_type_applicable=True,
        content_type="text/html",
        content_type_valid=False,
        schema_valid=False,
        records_valid=False,
        records_count=0,
        ohlc_applicable=True,
        ohlc_valid=False,
        timestamp_applicable=True,
        timestamp_valid=False,
        provenance_valid=False,
        freshness_status="UNAVAILABLE",
        authentication_status="BLOCKED (ANTI_BOT_GATED)",
        latency_ms=150.0,
        response_size_bytes=2048,
        retrieval_timestamp_utc=now_iso,
        error_message="Anti-bot HTML challenge",
    )
    assert st["test_execution_passed"] is False
    assert st["blocked_by_upstream_controls"] is True
    assert st["market_data_payload_validated"] is False
    assert st["payload_incomplete_or_invalid"] is True

    # Expected 401 error-handling test
    record_result(
        provider="Twelve Data",
        endpoint_category="error_handling",
        instrument="DEMO_RESTRICTED_SYM",
        transport_type="HTTP",
        transport_reachable=True,
        http_status_applicable=True,
        http_status=401,
        http_status_valid=True,
        content_type_applicable=True,
        content_type="application/json",
        content_type_valid=True,
        schema_valid=True,
        records_valid=True,
        records_count=1,
        ohlc_applicable=False,
        ohlc_valid=None,
        timestamp_applicable=False,
        timestamp_valid=None,
        provenance_valid=True,
        freshness_status="NOT_APPLICABLE",
        authentication_status="DEMO_ONLY",
        latency_ms=60.0,
        response_size_bytes=120,
        retrieval_timestamp_utc=now_iso,
    )

    summary = compute_provider_summary(list(RESULTS))
    tot = summary["totals"]
    assert tot["total_tests"] == 4
    assert tot["passing_tests"] == 2
    assert tot["failed_tests"] == 2
    assert tot["blocked_tests"] == 1
    assert tot["valid_market_data_payloads"] == 1
    assert tot["invalid_or_incomplete_payloads"] == 2
    assert tot["expected_error_handling_cases"] == 1

    table = generate_provider_report_table(list(RESULTS))
    assert "Valid Market-Data Payloads" in table
    assert "Expected Auth/Error Cases" in table
    assert "AUTH_REQUIRED" in table
    assert "BLOCKED (ANTI_BOT_GATED)" in table
    RESULTS.clear()
