"""ECHO Intelligence — Mission 13.2.1 Multi-Dimensional Market Data Provider Validation Harness.

Executes rigorous empirical validation across:
- Yahoo Finance (Library-level research gateway, NOT HTTP transport)
- TejHQ (EOD Bhavcopy REST API with complete row-level validation)
- Official NSE Archives (Bhavcopy compressed zip with complete row validation)
- Twelve Data (Developer API demo mode with error object validation)
- Finnhub (Authentication barrier test)
- Stooq (Dynamic anti-bot challenge / CSV detection)

Enforces multi-dimensional criteria:
- transport_type: HTTP vs LIBRARY
- transport_reachable: bool
- http_status_applicable & http_status_valid
- content_type_applicable & content_type_valid
- schema_valid & records_valid
- ohlc_applicable & ohlc_valid
- timestamp_applicable & timestamp_valid
- provenance_valid
- freshness_status
- authentication_status
- overall_test_passed
"""

import os
import sys
import json
import time
import math
import zipfile
import io
import csv
import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List, Optional
import urllib.request
import urllib.error
import numpy as np

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(CURRENT_DIR, "..", ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

LOGS_DIR = os.environ.get(
    "ECHO_PROVIDER_LOGS_DIR",
    os.path.join(PROJECT_ROOT, "reports", "missions", "mission_13_2_3", "raw_provider_logs"),
)
os.makedirs(LOGS_DIR, exist_ok=True)

from backend.app.api.v1.endpoints.market_data import (
    _parse_strict_datetime,
    assess_twelve_data_payload,
)

INDIAN_TEST_INSTRUMENTS = [
    ("RELIANCE", "NSE", "RELIANCE.NS"),
    ("TCS", "NSE", "TCS.NS"),
    ("INFY", "NSE", "INFY.NS"),
    ("HDFCBANK", "NSE", "HDFCBANK.NS"),
    ("ICICIBANK", "NSE", "ICICIBANK.NS"),
    ("NIFTY 50", "NSE", "^NSEI"),
    ("SENSEX", "BSE", "^BSESN"),
]

GLOBAL_TEST_INSTRUMENTS = [
    ("AAPL", "NASDAQ", "AAPL"),
    ("MSFT", "NASDAQ", "MSFT"),
    ("NVDA", "NASDAQ", "NVDA"),
    ("SPY", "NYSE", "SPY"),
    ("QQQ", "NASDAQ", "QQQ"),
]

RESULTS: List[Dict[str, Any]] = []


def record_result(
    provider: str,
    endpoint_category: str,
    instrument: str,
    transport_type: str,
    transport_reachable: bool,
    http_status_applicable: bool,
    http_status: Optional[Any],
    http_status_valid: Optional[bool],
    content_type_applicable: bool,
    content_type: Optional[str],
    content_type_valid: Optional[bool],
    schema_valid: bool,
    records_valid: bool,
    records_count: int,
    ohlc_applicable: bool,
    ohlc_valid: Optional[bool],
    timestamp_applicable: bool,
    timestamp_valid: Optional[bool],
    provenance_valid: bool,
    freshness_status: str,
    authentication_status: str,
    latency_ms: float,
    response_size_bytes: Optional[int],
    retrieval_timestamp_utc: str,
    market_data_timestamp_utc: Optional[str] = None,
    error_message: Optional[str] = None,
    notes: str = "",
    payload_status: Optional[str] = None,
) -> Dict[str, Any]:
    """Record multi-dimensional evaluation separating execution pass, payload validation, auth, reachability, freshness, provenance, and blocks."""
    http_ok = (http_status_valid is True) if http_status_applicable else True
    content_ok = (content_type_valid is True) if content_type_applicable else True
    ohlc_ok = (ohlc_valid is True) if ohlc_applicable else True
    timestamp_ok = (timestamp_valid is True) if timestamp_applicable else True

    is_error_handling = endpoint_category == "error_handling"
    blocked_by_upstream_controls = "BLOCKED" in authentication_status or "ANTI_BOT" in authentication_status
    auth_denied = authentication_status in ("AUTH_REQUIRED", "BLOCKED (ANTI_BOT_GATED)")

    if authentication_status.startswith("NOT_APPLICABLE"):
        authentication_successful: Optional[bool] = None
    elif authentication_status in ("DEMO_ONLY", "AUTH_REQUIRED") or blocked_by_upstream_controls:
        authentication_successful = False
    else:
        authentication_successful = True

    freshness_verified = freshness_status not in (
        "UNVERIFIED",
        "UNVERIFIED_DELAY",
        "UNAVAILABLE",
        "NOT_APPLICABLE",
    )
    provenance_verified = bool(provenance_valid)

    # Market-data payload validation applies ONLY to actual market-data test cases, never error-handling tests.
    if is_error_handling:
        market_data_payload_validated = False
        payload_incomplete_or_invalid = False
        test_execution_passed = (
            transport_reachable
            and http_ok
            and content_ok
            and schema_valid
            and error_message is None
        )
    else:
        market_data_payload_validated = bool(
            transport_reachable
            and http_ok
            and content_ok
            and schema_valid
            and records_valid
            and ohlc_ok
            and timestamp_ok
            and error_message is None
            and not auth_denied
        )
        payload_incomplete_or_invalid = not market_data_payload_validated
        test_execution_passed = market_data_payload_validated

    if payload_status is None:
        if is_error_handling:
            payload_status = "EXPECTED_ERROR_HANDLING"
        elif market_data_payload_validated:
            payload_status = "VALID"
        else:
            payload_status = "INVALID_OR_UNAVAILABLE"

    entry = {
        "provider": provider,
        "endpoint_category": endpoint_category,
        "test_case_type": "ERROR_HANDLING" if is_error_handling else "MARKET_DATA",
        "instrument": instrument,
        "transport_type": transport_type,
        "transport_reachable": transport_reachable,
        "provider_reachable": transport_reachable,
        "http_status_applicable": http_status_applicable,
        "http_status": http_status,
        "http_status_valid": http_status_valid,
        "content_type_applicable": content_type_applicable,
        "content_type": content_type,
        "content_type_valid": content_type_valid,
        "schema_valid": schema_valid,
        "records_valid": records_valid,
        "records_count": records_count,
        "ohlc_applicable": ohlc_applicable,
        "ohlc_valid": ohlc_valid,
        "timestamp_applicable": timestamp_applicable,
        "timestamp_valid": timestamp_valid,
        "provenance_valid": provenance_valid,
        "provenance_verified": provenance_verified,
        "freshness_status": freshness_status,
        "freshness_verified": freshness_verified,
        "authentication_status": authentication_status,
        "authentication_successful": authentication_successful,
        "blocked_by_upstream_controls": blocked_by_upstream_controls,
        "expected_error_handling_case": is_error_handling,
        "market_data_payload_validated": market_data_payload_validated,
        "payload_incomplete_or_invalid": payload_incomplete_or_invalid,
        "payload_status": payload_status,
        "test_execution_passed": test_execution_passed,
        "overall_test_passed": test_execution_passed,
        "latency_ms": round(latency_ms, 2),
        "response_size_bytes": response_size_bytes,
        "retrieval_timestamp_utc": retrieval_timestamp_utc,
        "market_data_timestamp_utc": market_data_timestamp_utc,
        "error_message": error_message,
        "notes": notes,
    }
    RESULTS.append(entry)
    return entry


def test_yahoo_finance():
    """Test Yahoo Finance library gateway without fabricating HTTP metadata or timestamps."""
    import yfinance as yf

    log_path = os.path.join(LOGS_DIR, "yahoo_finance_validation.log")
    with open(log_path, "w", encoding="utf-8") as log_f:
        log_f.write(f"=== YAHOO FINANCE VALIDATION RUN {datetime.now(timezone.utc).isoformat()} ===\n")

        all_instruments = INDIAN_TEST_INSTRUMENTS + GLOBAL_TEST_INSTRUMENTS

        for sym, exc, yf_sym in all_instruments:
            # 1. Quote retrieval (Library call)
            t0 = time.time()
            recv_utc = datetime.now(timezone.utc).isoformat()
            try:
                t = yf.Ticker(yf_sym)
                fast = getattr(t, "fast_info", None)
                price = getattr(fast, "last_price", None)
                prev_close = getattr(fast, "previous_close", None)
                elapsed = (time.time() - t0) * 1000

                has_price = price is not None and math.isfinite(price) and price > 0
                has_prev_close = prev_close is None or (math.isfinite(prev_close) and prev_close > 0)
                price_valid = has_price and has_prev_close

                # Fast info does NOT provide full OHLC or explicit quote timestamp
                # We strictly record NOT_APPLICABLE / None for unverified fields
                record_result(
                    provider="Yahoo Finance",
                    endpoint_category="quote",
                    instrument=sym,
                    transport_type="LIBRARY",
                    transport_reachable=True,
                    http_status_applicable=False,
                    http_status="NOT_APPLICABLE (LIBRARY_CALL)",
                    http_status_valid=None,
                    content_type_applicable=False,
                    content_type="NOT_APPLICABLE (LIBRARY_OBJECT)",
                    content_type_valid=None,
                    schema_valid=price_valid,
                    records_valid=price_valid,
                    records_count=1 if price_valid else 0,
                    ohlc_applicable=False,
                    ohlc_valid=None,  # Quote lacks Open/High/Low
                    timestamp_applicable=False,
                    timestamp_valid=None,  # fast_info lacks explicit market timestamp
                    provenance_valid=False,
                    freshness_status="UNVERIFIED",  # fast_info lacks source observation timestamp
                    authentication_status="NOT_APPLICABLE",
                    latency_ms=elapsed,
                    response_size_bytes=None,  # Do not invent byte count for library call
                    retrieval_timestamp_utc=recv_utc,
                    market_data_timestamp_utc=None,
                    notes=f"Price: {price}, PrevClose: {prev_close}. Library-level quote retrieval.",
                )
                log_f.write(f"[QUOTE OK] {sym} ({yf_sym}): price={price} in {elapsed:.1f}ms\n")
            except Exception as e:
                elapsed = (time.time() - t0) * 1000
                record_result(
                    provider="Yahoo Finance",
                    endpoint_category="quote",
                    instrument=sym,
                    transport_type="LIBRARY",
                    transport_reachable=False,
                    http_status_applicable=False,
                    http_status="LIBRARY_EXCEPTION",
                    http_status_valid=None,
                    content_type_applicable=False,
                    content_type="NOT_APPLICABLE",
                    content_type_valid=None,
                    schema_valid=False,
                    records_valid=False,
                    records_count=0,
                    ohlc_applicable=False,
                    ohlc_valid=None,
                    timestamp_applicable=False,
                    timestamp_valid=None,
                    provenance_valid=False,
                    freshness_status="UNAVAILABLE",
                    authentication_status="NOT_APPLICABLE",
                    latency_ms=elapsed,
                    response_size_bytes=None,
                    retrieval_timestamp_utc=recv_utc,
                    market_data_timestamp_utc=None,
                    error_message=str(e),
                )
                log_f.write(f"[QUOTE FAIL] {sym} ({yf_sym}): {e}\n")

            # 2. Daily OHLCV retrieval (Library call with full historical validation)
            t0 = time.time()
            recv_utc = datetime.now(timezone.utc).isoformat()
            try:
                hist = t.history(period="1mo", interval="1d", auto_adjust=False)
                elapsed = (time.time() - t0) * 1000

                if hist is not None and not hist.empty:
                    required_cols = ["Open", "High", "Low", "Close", "Volume"]
                    cols_present = all(c in hist.columns for c in required_cols)

                    # Mathematical OHLC Invariant Verification
                    high_ge_low = bool((hist["High"] >= hist["Low"]).all())
                    high_ge_open = bool((hist["High"] >= hist["Open"]).all())
                    high_ge_close = bool((hist["High"] >= hist["Close"]).all())
                    low_le_open = bool((hist["Low"] <= hist["Open"]).all())
                    low_le_close = bool((hist["Low"] <= hist["Close"]).all())
                    positive_prices = bool(
                        (hist["Close"] > 0).all()
                        and (hist["Open"] > 0).all()
                        and (hist["High"] > 0).all()
                        and (hist["Low"] > 0).all()
                    )
                    finite_prices = bool(
                        np.isfinite(hist["Close"]).all()
                        and np.isfinite(hist["Open"]).all()
                        and np.isfinite(hist["High"]).all()
                        and np.isfinite(hist["Low"]).all()
                    )
                    nonnegative_vol = bool((hist["Volume"] >= 0).all())

                    ohlc_ok = (
                        cols_present
                        and high_ge_low
                        and high_ge_open
                        and high_ge_close
                        and low_le_open
                        and low_le_close
                        and positive_prices
                        and finite_prices
                        and nonnegative_vol
                    )

                    chronological = bool(hist.index.is_monotonic_increasing)
                    no_dup_ts = bool(not hist.index.has_duplicates)
                    ts_ok = chronological and no_dup_ts

                    latest_dt = hist.index[-1]
                    latest_str = latest_dt.strftime("%Y-%m-%d")

                    # Calculate freshness based on actual observation date vs current date
                    now_date = datetime.now(timezone.utc).date()
                    obs_date = latest_dt.date() if hasattr(latest_dt, "date") else latest_dt
                    days_lag = (now_date - obs_date).days
                    if days_lag <= 3:
                        freshness = "PREVIOUS_CLOSE (RECENT)"
                    else:
                        freshness = f"EOD_ARCHIVED ({days_lag}d lag)"

                    record_result(
                        provider="Yahoo Finance",
                        endpoint_category="daily_ohlcv",
                        instrument=sym,
                        transport_type="LIBRARY",
                        transport_reachable=True,
                        http_status_applicable=False,
                        http_status="NOT_APPLICABLE (LIBRARY_CALL)",
                        http_status_valid=None,
                        content_type_applicable=False,
                        content_type="NOT_APPLICABLE (PANDAS_DATAFRAME)",
                        content_type_valid=None,
                        schema_valid=cols_present,
                        records_valid=len(hist) > 0,
                        records_count=len(hist),
                        ohlc_applicable=True,
                        ohlc_valid=ohlc_ok,
                        timestamp_applicable=True,
                        timestamp_valid=ts_ok,
                        provenance_valid=True,
                        freshness_status=freshness,
                        authentication_status="NOT_APPLICABLE",
                        latency_ms=elapsed,
                        response_size_bytes=None,  # Library object, not wire bytes
                        retrieval_timestamp_utc=recv_utc,
                        market_data_timestamp_utc=latest_str,
                        notes=f"Returned {len(hist)} bars. Latest observation: {latest_str}. OHLC={ohlc_ok}, TS={ts_ok}.",
                    )
                    log_f.write(f"[OHLCV OK] {sym} ({yf_sym}): {len(hist)} bars, latest={latest_str}, OHLC={ohlc_ok}, TS={ts_ok} in {elapsed:.1f}ms\n")
                else:
                    raise ValueError(f"Empty OHLCV dataframe for {yf_sym}")
            except Exception as e:
                elapsed = (time.time() - t0) * 1000
                record_result(
                    provider="Yahoo Finance",
                    endpoint_category="daily_ohlcv",
                    instrument=sym,
                    transport_type="LIBRARY",
                    transport_reachable=False,
                    http_status_applicable=False,
                    http_status="LIBRARY_EXCEPTION",
                    http_status_valid=None,
                    content_type_applicable=False,
                    content_type="NOT_APPLICABLE",
                    content_type_valid=None,
                    schema_valid=False,
                    records_valid=False,
                    records_count=0,
                    ohlc_applicable=True,
                    ohlc_valid=False,
                    timestamp_applicable=True,
                    timestamp_valid=False,
                    provenance_valid=False,
                    freshness_status="UNAVAILABLE",
                    authentication_status="NOT_APPLICABLE",
                    latency_ms=elapsed,
                    response_size_bytes=None,
                    retrieval_timestamp_utc=recv_utc,
                    market_data_timestamp_utc=None,
                    error_message=str(e),
                )
                log_f.write(f"[OHLCV FAIL] {sym} ({yf_sym}): {e}\n")


def test_tejhq():
    """Test TejHQ REST API validating every returned row without silent skipping."""
    log_path = os.path.join(LOGS_DIR, "tejhq_validation.log")
    with open(log_path, "w", encoding="utf-8") as log_f:
        log_f.write(f"=== TEJHQ VALIDATION RUN {datetime.now(timezone.utc).isoformat()} ===\n")

        for sym, exc, _ in INDIAN_TEST_INSTRUMENTS[:5]:  # Equities
            url = f"https://api.tejhq.dev/v1/ohlcv/nse/{sym}?from=2024-01-01&to=2024-01-15"
            t0 = time.time()
            recv_utc = datetime.now(timezone.utc).isoformat()
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "ECHO-Intelligence/13.2.1"})
                with urllib.request.urlopen(req, timeout=10) as resp:
                    raw = resp.read()
                    elapsed = (time.time() - t0) * 1000
                    content_type = resp.headers.get("Content-Type", "")
                    data = json.loads(raw.decode("utf-8"))
                    rows = data.get("data", [])

                    required_fields = ["date", "open", "high", "low", "close", "volume"]
                    malformed_rows = []
                    all_ohlc_valid = True
                    all_ts_valid = True
                    latest_date = None
                    seen_dates = set()
                    prev_dt = None

                    if not isinstance(rows, list) or len(rows) == 0:
                        malformed_rows.append("Empty or non-list data returned")
                        all_ohlc_valid = False
                        all_ts_valid = False

                    for idx, r in enumerate(rows):
                        if not isinstance(r, dict):
                            malformed_rows.append(f"Row {idx}: not a dictionary")
                            continue
                        if not all(k in r for k in required_fields):
                            malformed_rows.append(f"Row {idx}: missing required fields")
                            continue

                        try:
                            o, h, l, c = float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"])
                            vol = float(r["volume"])
                        except (ValueError, TypeError) as conv_err:
                            malformed_rows.append(f"Row {idx}: non-numerical OHLCV: {conv_err}")
                            continue

                        if not (math.isfinite(o) and math.isfinite(h) and math.isfinite(l) and math.isfinite(c) and math.isfinite(vol)):
                            malformed_rows.append(f"Row {idx}: non-finite price or volume")
                            all_ohlc_valid = False
                            continue

                        if not (o > 0 and h > 0 and l > 0 and c > 0 and vol >= 0):
                            malformed_rows.append(f"Row {idx}: non-positive price or negative volume")
                            all_ohlc_valid = False
                            continue

                        if not (h >= o and h >= c and l <= o and l <= c and h >= l):
                            malformed_rows.append(f"Row {idx}: violated OHLC relationships (O={o}, H={h}, L={l}, C={c})")
                            all_ohlc_valid = False
                            continue

                        try:
                            d_str = str(r["date"])[:10]
                            curr_dt = datetime.strptime(d_str, "%Y-%m-%d").date()
                        except Exception:
                            malformed_rows.append(f"Row {idx}: unparseable date '{r.get('date')}'")
                            all_ts_valid = False
                            continue

                        # Duplicate timestamp detection
                        if curr_dt in seen_dates:
                            malformed_rows.append(f"Row {idx}: duplicate date '{d_str}'")
                            all_ts_valid = False
                            continue
                        seen_dates.add(curr_dt)

                        # Monotonic timestamp validation
                        if prev_dt is not None and curr_dt <= prev_dt:
                            malformed_rows.append(f"Row {idx}: non-monotonic date order '{d_str}' after '{prev_dt}'")
                            all_ts_valid = False
                            continue
                        prev_dt = curr_dt
                        latest_date = d_str

                    has_malformed = len(malformed_rows) > 0
                    schema_valid = (not has_malformed) and (len(rows) > 0)
                    error_msg = f"{len(malformed_rows)} malformed row(s) found: {malformed_rows[0]}" if has_malformed else None

                    record_result(
                        provider="TejHQ",
                        endpoint_category="daily_ohlcv",
                        instrument=sym,
                        transport_type="HTTP",
                        transport_reachable=(resp.status == 200),
                        http_status_applicable=True,
                        http_status=resp.status,
                        http_status_valid=(resp.status == 200),
                        content_type_applicable=True,
                        content_type=content_type,
                        content_type_valid=("application/json" in content_type),
                        schema_valid=schema_valid,
                        records_valid=(len(rows) > 0 and not has_malformed),
                        records_count=len(rows),
                        ohlc_applicable=True,
                        ohlc_valid=(all_ohlc_valid and not has_malformed),
                        timestamp_applicable=True,
                        timestamp_valid=(all_ts_valid and not has_malformed),
                        provenance_valid=True,
                        freshness_status="END_OF_DAY",
                        authentication_status="NOT_APPLICABLE (PUBLIC_API)",
                        latency_ms=elapsed,
                        response_size_bytes=len(raw),
                        retrieval_timestamp_utc=recv_utc,
                        market_data_timestamp_utc=latest_date,
                        error_message=error_msg,
                        notes=f"EOD Bhavcopy: {len(rows)} rows validated row-by-row. Malformed rows: {len(malformed_rows)}",
                    )
                    log_f.write(f"[TEJHQ OK] {sym}: {len(rows)} rows validated, malformed={len(malformed_rows)} in {elapsed:.1f}ms\n")
            except Exception as e:
                elapsed = (time.time() - t0) * 1000
                record_result(
                    provider="TejHQ",
                    endpoint_category="daily_ohlcv",
                    instrument=sym,
                    transport_type="HTTP",
                    transport_reachable=False,
                    http_status_applicable=True,
                    http_status=getattr(e, "code", 500) if hasattr(e, "code") else 500,
                    http_status_valid=False,
                    content_type_applicable=True,
                    content_type="text/plain",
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
                    authentication_status="NOT_APPLICABLE",
                    latency_ms=elapsed,
                    response_size_bytes=0,
                    retrieval_timestamp_utc=recv_utc,
                    market_data_timestamp_utc=None,
                    error_message=str(e),
                )
                log_f.write(f"[TEJHQ FAIL] {sym}: {e}\n")


def test_nse_official_bhavcopy():
    """Test Official NSE Archives Bhavcopy zip download, zip integrity, and FULL CSV validation."""
    log_path = os.path.join(LOGS_DIR, "nse_official_reports_validation.log")
    with open(log_path, "w", encoding="utf-8") as log_f:
        log_f.write(f"=== NSE OFFICIAL ARCHIVES VALIDATION {datetime.now(timezone.utc).isoformat()} ===\n")

        url = "https://archives.nseindia.com/content/historical/EQUITIES/2024/JAN/cm01JAN2024bhav.csv.zip"
        t0 = time.time()
        recv_utc = datetime.now(timezone.utc).isoformat()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                raw_zip = resp.read()
                elapsed = (time.time() - t0) * 1000
                content_type = resp.headers.get("Content-Type", "")

                # 1. Verify zip magic bytes and archive integrity
                has_zip_magic = raw_zip.startswith(b"PK\x03\x04")
                zf = zipfile.ZipFile(io.BytesIO(raw_zip))
                crc_test = zf.testzip()
                archive_valid = (crc_test is None) and has_zip_magic

                # 2. Expected archive member verification
                members = zf.namelist()
                expected_member = next((m for m in members if m.endswith(".csv")), None)
                if not expected_member:
                    raise ValueError(f"Archive missing expected CSV member. Found: {members}")

                # 3. CSV parsing
                with zf.open(expected_member) as f:
                    reader = csv.DictReader(io.TextIOWrapper(f))
                    rows = list(reader)

                required_headers = ["SYMBOL", "SERIES", "OPEN", "HIGH", "LOW", "CLOSE", "TOTTRDQTY", "TIMESTAMP"]
                fieldnames_clean = {k.strip().upper() for k in (reader.fieldnames or [])}
                schema_valid = len(rows) > 0 and all(h in fieldnames_clean for h in required_headers)

                # 4. Complete row-level numerical validation across all rows in CSV
                invalid_rows = []
                all_ohlc_valid = True
                all_ts_valid = True
                seen_session_dates = set()
                latest_market_ts = None

                for idx, r in enumerate(rows):
                    clean_r = {k.strip().upper(): (v.strip() if v is not None else "") for k, v in r.items() if k}
                    vol_raw = clean_r.get("TOTTRDQTY", "")
                    if not vol_raw:
                        invalid_rows.append(f"Row {idx} ({clean_r.get('SYMBOL')}): missing TOTTRDQTY volume")
                        all_ohlc_valid = False
                        continue
                    try:
                        o, h, l, c = float(clean_r["OPEN"]), float(clean_r["HIGH"]), float(clean_r["LOW"]), float(clean_r["CLOSE"])
                        vol = float(vol_raw)
                        ts_str = clean_r.get("TIMESTAMP", "")

                        if not (math.isfinite(o) and math.isfinite(h) and math.isfinite(l) and math.isfinite(c) and math.isfinite(vol)):
                            invalid_rows.append(f"Row {idx} ({clean_r.get('SYMBOL')}): non-finite OHLCV")
                            all_ohlc_valid = False
                            continue

                        if not (o > 0 and h > 0 and l > 0 and c > 0 and vol >= 0):
                            invalid_rows.append(f"Row {idx} ({clean_r.get('SYMBOL')}): non-positive price or negative volume")
                            all_ohlc_valid = False
                            continue

                        if not (h >= o and h >= c and l <= o and l <= c and h >= l):
                            invalid_rows.append(f"Row {idx} ({clean_r.get('SYMBOL')}): violated OHLC invariants")
                            all_ohlc_valid = False
                            continue

                        if not ts_str:
                            invalid_rows.append(f"Row {idx} ({clean_r.get('SYMBOL')}): missing TIMESTAMP")
                            all_ts_valid = False
                            continue

                        try:
                            parsed_dt = datetime.strptime(ts_str, "%d-%b-%Y")
                            row_date = parsed_dt.strftime("%Y-%m-%d")
                            seen_session_dates.add(row_date)
                        except Exception:
                            invalid_rows.append(f"Row {idx} ({clean_r.get('SYMBOL')}): unparseable date '{ts_str}'")
                            all_ts_valid = False

                    except (ValueError, KeyError) as row_err:
                        invalid_rows.append(f"Row {idx}: parse error: {row_err}")
                        all_ohlc_valid = False

                if len(seen_session_dates) > 1:
                    invalid_rows.append(f"Mixed session dates in archive: {sorted(seen_session_dates)}")
                    all_ts_valid = False
                    latest_market_ts = None
                elif len(seen_session_dates) == 1:
                    latest_market_ts = next(iter(seen_session_dates))
                else:
                    all_ts_valid = False
                    latest_market_ts = None

                has_invalid = len(invalid_rows) > 0
                reliance_row = next((r for r in rows if r.get("SYMBOL") == "RELIANCE" and r.get("SERIES") == "EQ"), None)

                # Verify content type
                is_valid_content_type = has_zip_magic or ("zip" in content_type.lower())

                record_result(
                    provider="NSE Official Archives",
                    endpoint_category="bhavcopy_archive",
                    instrument="ALL_NSE_EQUITIES",
                    transport_type="HTTP",
                    transport_reachable=(resp.status == 200 and archive_valid),
                    http_status_applicable=True,
                    http_status=resp.status,
                    http_status_valid=(resp.status == 200),
                    content_type_applicable=True,
                    content_type=content_type or "application/zip",
                    content_type_valid=is_valid_content_type,
                    schema_valid=schema_valid and (not has_invalid),
                    records_valid=(len(rows) > 1000 and not has_invalid),
                    records_count=len(rows),
                    ohlc_applicable=True,
                    ohlc_valid=(all_ohlc_valid and not has_invalid),
                    timestamp_applicable=True,
                    timestamp_valid=(all_ts_valid and not has_invalid),
                    provenance_valid=True,
                    freshness_status="END_OF_DAY",
                    authentication_status="NOT_APPLICABLE (PUBLIC_ARCHIVE)",
                    latency_ms=elapsed,
                    response_size_bytes=len(raw_zip),
                    retrieval_timestamp_utc=recv_utc,
                    market_data_timestamp_utc=latest_market_ts,
                    error_message=f"{len(invalid_rows)} invalid rows found" if has_invalid else None,
                    notes=f"Validated full archive: {len(rows)} securities row-by-row. Archive member '{expected_member}' CRC OK. Invalid rows: {len(invalid_rows)}. RELIANCE Close: {reliance_row.get('CLOSE') if reliance_row else 'N/A'}",
                )
                log_f.write(f"[NSE ARCHIVES OK] Downloaded {len(raw_zip)} bytes, verified {len(rows)} rows, CRC={archive_valid}, invalid={len(invalid_rows)} in {elapsed:.1f}ms\n")
        except Exception as e:
            elapsed = (time.time() - t0) * 1000
            record_result(
                provider="NSE Official Archives",
                endpoint_category="bhavcopy_archive",
                instrument="ALL_NSE_EQUITIES",
                transport_type="HTTP",
                transport_reachable=False,
                http_status_applicable=True,
                http_status=getattr(e, "code", 500) if hasattr(e, "code") else 500,
                http_status_valid=False,
                content_type_applicable=True,
                content_type="text/plain",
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
                authentication_status="NOT_APPLICABLE",
                latency_ms=elapsed,
                response_size_bytes=0,
                retrieval_timestamp_utc=recv_utc,
                market_data_timestamp_utc=None,
                error_message=str(e),
            )
            log_f.write(f"[NSE ARCHIVES FAIL]: {e}\n")


def test_twelve_data():
    """Test Twelve Data REST API segregating demo mode and testing actual distinct documented cases."""
    log_path = os.path.join(LOGS_DIR, "twelve_data_validation.log")
    with open(log_path, "w", encoding="utf-8") as log_f:
        log_f.write(f"=== TWELVE DATA VALIDATION {datetime.now(timezone.utc).isoformat()} ===\n")

        # Test Case 1: AAPL Daily Historical Time Series (Demo Endpoint)
        t0 = time.time()
        recv_utc = datetime.now(timezone.utc).isoformat()
        url_ts = "https://api.twelvedata.com/time_series?symbol=AAPL&interval=1day&outputsize=5&apikey=demo"
        try:
            req = urllib.request.Request(url_ts, headers={"User-Agent": "ECHO-Intelligence/13.2.3"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw = resp.read()
                elapsed = (time.time() - t0) * 1000
                content_type = resp.headers.get("Content-Type", "")
                data = json.loads(raw.decode("utf-8"))

                td_res = assess_twelve_data_payload(data)
                values = data.get("values", [])
                rec_cnt = len(values) if isinstance(values, list) else 0
                is_valid = bool(td_res["is_valid"])
                ts_valid = td_res["status_label"] in ("VALID", "INCOMPLETE_MISSING_VOLUME")

                record_result(
                    provider="Twelve Data",
                    endpoint_category="daily_ohlcv",
                    instrument="AAPL",
                    transport_type="HTTP",
                    transport_reachable=(resp.status == 200),
                    http_status_applicable=True,
                    http_status=resp.status,
                    http_status_valid=(resp.status == 200),
                    content_type_applicable=True,
                    content_type=content_type,
                    content_type_valid=("application/json" in content_type),
                    schema_valid=is_valid,
                    records_valid=is_valid,
                    records_count=rec_cnt,
                    ohlc_applicable=True,
                    ohlc_valid=is_valid,
                    timestamp_applicable=True,
                    timestamp_valid=ts_valid,
                    provenance_valid=is_valid,
                    freshness_status="DELAYED" if td_res["latest_date"] else "UNVERIFIED",
                    authentication_status="DEMO_ONLY",
                    latency_ms=elapsed,
                    response_size_bytes=len(raw),
                    retrieval_timestamp_utc=recv_utc,
                    market_data_timestamp_utc=td_res["latest_date"],
                    error_message=None if is_valid else td_res["reason"],
                    payload_status=td_res["status_label"],
                    notes=f"Test Case 1: AAPL 1-day time series. Status={td_res['status_label']}, Reason={td_res['reason']}",
                )
                log_f.write(f"[TWELVE DATA DEMO TS] AAPL: {rec_cnt} bars, status={td_res['status_label']} in {elapsed:.1f}ms\n")
        except Exception as e:
            elapsed = (time.time() - t0) * 1000
            record_result(
                provider="Twelve Data",
                endpoint_category="daily_ohlcv",
                instrument="AAPL",
                transport_type="HTTP",
                transport_reachable=False,
                http_status_applicable=True,
                http_status=getattr(e, "code", 500) if hasattr(e, "code") else 500,
                http_status_valid=False,
                content_type_applicable=True,
                content_type="text/plain",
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
                authentication_status="DEMO_ONLY",
                latency_ms=elapsed,
                response_size_bytes=0,
                retrieval_timestamp_utc=recv_utc,
                market_data_timestamp_utc=None,
                error_message=str(e),
            )
            log_f.write(f"[TWELVE DATA DEMO TS FAIL]: {e}\n")

        # Test Case 2: AAPL Real-Time Quote (Demo Endpoint - Strict Complete OHLCV & Parsed Timestamp)
        t0 = time.time()
        recv_utc = datetime.now(timezone.utc).isoformat()
        url_quote = "https://api.twelvedata.com/quote?symbol=AAPL&apikey=demo"
        try:
            req = urllib.request.Request(url_quote, headers={"User-Agent": "ECHO-Intelligence/13.2.3"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw = resp.read()
                elapsed = (time.time() - t0) * 1000
                content_type = resp.headers.get("Content-Type", "")
                data = json.loads(raw.decode("utf-8"))

                is_error = data.get("status") == "error" or "code" in data
                single_as_series = {
                    "status": data.get("status"),
                    "values": [] if is_error else [
                        {
                            "datetime": data.get("datetime"),
                            "open": data.get("open"),
                            "high": data.get("high"),
                            "low": data.get("low"),
                            "close": data.get("close"),
                            "volume": data.get("volume"),
                        }
                    ],
                }
                if is_error:
                    single_as_series["code"] = data.get("code")
                    single_as_series["message"] = data.get("message")

                q_res = assess_twelve_data_payload(single_as_series)
                is_valid = bool(q_res["is_valid"])
                ts_valid = q_res["status_label"] in ("VALID", "INCOMPLETE_MISSING_VOLUME")

                record_result(
                    provider="Twelve Data",
                    endpoint_category="quote",
                    instrument="AAPL",
                    transport_type="HTTP",
                    transport_reachable=(resp.status == 200),
                    http_status_applicable=True,
                    http_status=resp.status,
                    http_status_valid=(resp.status == 200),
                    content_type_applicable=True,
                    content_type=content_type,
                    content_type_valid=("application/json" in content_type),
                    schema_valid=is_valid,
                    records_valid=is_valid,
                    records_count=1 if not is_error else 0,
                    ohlc_applicable=True,
                    ohlc_valid=is_valid,
                    timestamp_applicable=True,
                    timestamp_valid=ts_valid,
                    provenance_valid=is_valid,
                    freshness_status="DELAYED" if q_res["latest_date"] else "UNVERIFIED",
                    authentication_status="DEMO_ONLY",
                    latency_ms=elapsed,
                    response_size_bytes=len(raw),
                    retrieval_timestamp_utc=recv_utc,
                    market_data_timestamp_utc=q_res["latest_date"],
                    error_message=None if is_valid else q_res["reason"],
                    payload_status=q_res["status_label"],
                    notes=f"Test Case 2: AAPL quote object. Status={q_res['status_label']}, Reason={q_res['reason']}",
                )
                log_f.write(f"[TWELVE DATA DEMO QUOTE] AAPL: Close={data.get('close')}, status={q_res['status_label']} in {elapsed:.1f}ms\n")
        except Exception as e:
            elapsed = (time.time() - t0) * 1000
            record_result(
                provider="Twelve Data",
                endpoint_category="quote",
                instrument="AAPL",
                transport_type="HTTP",
                transport_reachable=False,
                http_status_applicable=True,
                http_status=getattr(e, "code", 500) if hasattr(e, "code") else 500,
                http_status_valid=False,
                content_type_applicable=True,
                content_type="text/plain",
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
                authentication_status="DEMO_ONLY",
                latency_ms=elapsed,
                response_size_bytes=0,
                retrieval_timestamp_utc=recv_utc,
                market_data_timestamp_utc=None,
                error_message=str(e),
            )
            log_f.write(f"[TWELVE DATA DEMO QUOTE FAIL]: {e}\n")

        # Test Case 3: API Error Object Validation (Demo Tier Limitation Handling)
        t0 = time.time()
        recv_utc = datetime.now(timezone.utc).isoformat()
        url_err = "https://api.twelvedata.com/quote?symbol=NONEXISTENT_ECHO_SYM&apikey=demo"
        try:
            req = urllib.request.Request(url_err, headers={"User-Agent": "ECHO-Intelligence/13.2.1"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw = resp.read()
                elapsed = (time.time() - t0) * 1000
                content_type = resp.headers.get("Content-Type", "")
                data = json.loads(raw.decode("utf-8"))

                is_error_obj = data.get("status") == "error" or "code" in data
                record_result(
                    provider="Twelve Data",
                    endpoint_category="error_handling",
                    instrument="DEMO_RESTRICTED_SYM",
                    transport_type="HTTP",
                    transport_reachable=(resp.status == 200),
                    http_status_applicable=True,
                    http_status=resp.status,
                    http_status_valid=(resp.status == 200),
                    content_type_applicable=True,
                    content_type=content_type,
                    content_type_valid=("application/json" in content_type),
                    schema_valid=is_error_obj,
                    records_valid=True,
                    records_count=1,
                    ohlc_applicable=False,
                    ohlc_valid=None,
                    timestamp_applicable=False,
                    timestamp_valid=None,
                    provenance_valid=True,
                    freshness_status="NOT_APPLICABLE",
                    authentication_status="DEMO_ONLY",
                    latency_ms=elapsed,
                    response_size_bytes=len(raw),
                    retrieval_timestamp_utc=recv_utc,
                    market_data_timestamp_utc=None,
                    notes=f"Test Case 3: Error handling test. Verified API error schema: '{data.get('message')}'.",
                )
                log_f.write(f"[TWELVE DATA ERROR PARSING OK] Caught error: {data.get('message')} in {elapsed:.1f}ms\n")
        except urllib.error.HTTPError as e:
            elapsed = (time.time() - t0) * 1000
            raw = e.read()
            content_type = e.headers.get("Content-Type", "application/json")
            try:
                data = json.loads(raw.decode("utf-8"))
            except Exception:
                data = {}
            is_error_obj = data.get("code") == 401 or "demo" in str(data.get("message", "")).lower()

            record_result(
                provider="Twelve Data",
                endpoint_category="error_handling",
                instrument="DEMO_RESTRICTED_SYM",
                transport_type="HTTP",
                transport_reachable=True,
                http_status_applicable=True,
                http_status=e.code,
                http_status_valid=True,  # Expected error response properly caught
                content_type_applicable=True,
                content_type=content_type,
                content_type_valid=("application/json" in content_type),
                schema_valid=is_error_obj,
                records_valid=True,
                records_count=1,
                ohlc_applicable=False,
                ohlc_valid=None,
                timestamp_applicable=False,
                timestamp_valid=None,
                provenance_valid=True,
                freshness_status="NOT_APPLICABLE",
                authentication_status="DEMO_ONLY",
                latency_ms=elapsed,
                response_size_bytes=len(raw),
                retrieval_timestamp_utc=recv_utc,
                market_data_timestamp_utc=None,
                notes=f"Test Case 3: Error handling test. Verified demo limitation response (HTTP {e.code}): '{data.get('message')}'.",
            )
            log_f.write(f"[TWELVE DATA ERROR TEST OK] HTTP {e.code}: {data.get('message')} in {elapsed:.1f}ms\n")
        except Exception as e:
            elapsed = (time.time() - t0) * 1000
            record_result(
                provider="Twelve Data",
                endpoint_category="error_handling",
                instrument="DEMO_RESTRICTED_SYM",
                transport_type="HTTP",
                transport_reachable=False,
                http_status_applicable=True,
                http_status=getattr(e, "code", 500) if hasattr(e, "code") else 500,
                http_status_valid=False,
                content_type_applicable=True,
                content_type="text/plain",
                content_type_valid=False,
                schema_valid=False,
                records_valid=False,
                records_count=0,
                ohlc_applicable=False,
                ohlc_valid=None,
                timestamp_applicable=False,
                timestamp_valid=None,
                provenance_valid=False,
                freshness_status="NOT_APPLICABLE",
                authentication_status="DEMO_ONLY",
                latency_ms=elapsed,
                response_size_bytes=0,
                retrieval_timestamp_utc=recv_utc,
                market_data_timestamp_utc=None,
                error_message=str(e),
            )
            log_f.write(f"[TWELVE DATA ERROR TEST EXCEPTION]: {e}\n")


def test_finnhub():
    """Test Finnhub endpoint without user key (verifying honest HTTP 401 classification)."""
    log_path = os.path.join(LOGS_DIR, "finnhub_validation.log")
    with open(log_path, "w", encoding="utf-8") as log_f:
        log_f.write(f"=== FINNHUB VALIDATION {datetime.now(timezone.utc).isoformat()} ===\n")

        url = "https://finnhub.io/api/v1/quote?symbol=AAPL"
        t0 = time.time()
        recv_utc = datetime.now(timezone.utc).isoformat()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "ECHO-Intelligence/13.2.1"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                elapsed = (time.time() - t0) * 1000
                log_f.write(f"[FINNHUB UNEXPECTED] HTTP {resp.status}\n")
        except urllib.error.HTTPError as e:
            elapsed = (time.time() - t0) * 1000
            # HTTP 401 is an authentication failure; test_passed MUST be False
            record_result(
                provider="Finnhub",
                endpoint_category="quote",
                instrument="AAPL",
                transport_type="HTTP",
                transport_reachable=True,
                http_status_applicable=True,
                http_status=e.code,
                http_status_valid=False,  # 401 is not a valid 200 data status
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
                latency_ms=elapsed,
                response_size_bytes=0,
                retrieval_timestamp_utc=recv_utc,
                market_data_timestamp_utc=None,
                error_message="HTTP 401 Unauthorized: Dedicated FINNHUB_API_KEY required. Classified as AUTH_REQUIRED (FAILED).",
                notes="Accurately classified as FAILED (AUTH_REQUIRED). Never falsely counted as passed data test.",
            )
            log_f.write(f"[FINNHUB AUTH REQUIRED] Correctly returned HTTP {e.code} in {elapsed:.1f}ms\n")
        except Exception as e:
            elapsed = (time.time() - t0) * 1000
            record_result(
                provider="Finnhub",
                endpoint_category="quote",
                instrument="AAPL",
                transport_type="HTTP",
                transport_reachable=False,
                http_status_applicable=True,
                http_status=getattr(e, "code", 500) if hasattr(e, "code") else 500,
                http_status_valid=False,
                content_type_applicable=True,
                content_type="text/plain",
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
                authentication_status="AUTH_REQUIRED",
                latency_ms=elapsed,
                response_size_bytes=0,
                retrieval_timestamp_utc=recv_utc,
                market_data_timestamp_utc=None,
                error_message=str(e),
            )
            log_f.write(f"[FINNHUB ERROR]: {e}\n")


def test_stooq():
    """Test Stooq unauthenticated endpoint with dynamic anti-bot challenge vs CSV detection."""
    log_path = os.path.join(LOGS_DIR, "stooq_validation.log")
    with open(log_path, "w", encoding="utf-8") as log_f:
        log_f.write(f"=== STOOQ VALIDATION {datetime.now(timezone.utc).isoformat()} ===\n")

        url = "https://stooq.com/q/d/l/?s=aapl.us&i=d"
        t0 = time.time()
        recv_utc = datetime.now(timezone.utc).isoformat()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw = resp.read().decode("utf-8", errors="ignore")
                elapsed = (time.time() - t0) * 1000
                content_type = resp.headers.get("Content-Type", "")

                is_html = "<html" in raw.lower() or "<!doctype html" in raw.lower()
                is_antibot = "javascript to verify" in raw.lower() or "challenge" in raw.lower() or "captcha" in raw.lower()

                if is_html or is_antibot:
                    # Dynamically detected anti-bot challenge
                    record_result(
                        provider="Stooq",
                        endpoint_category="daily_csv",
                        instrument="AAPL",
                        transport_type="HTTP",
                        transport_reachable=True,
                        http_status_applicable=True,
                        http_status=resp.status,
                        http_status_valid=False,  # Challenge response is not a valid data response
                        content_type_applicable=True,
                        content_type=content_type,
                        content_type_valid=False,  # text/html instead of text/csv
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
                        latency_ms=elapsed,
                        response_size_bytes=len(raw),
                        retrieval_timestamp_utc=recv_utc,
                        market_data_timestamp_utc=None,
                        error_message="Anti-bot challenge HTML returned instead of financial CSV data. Rejected for production.",
                        notes="Classified as FAILED (ANTI_BOT_BLOCKED).",
                    )
                    log_f.write(f"[STOOQ ANTI-BOT BLOCKED] Returned HTML challenge ({len(raw)} bytes) in {elapsed:.1f}ms\n")
                else:
                    # Genuine CSV returned: parse and validate completely
                    reader = csv.DictReader(io.StringIO(raw))
                    fieldnames = [f.strip() for f in (reader.fieldnames or [])]
                    required_headers = ["Date", "Open", "High", "Low", "Close", "Volume"]
                    header_ok = all(h in fieldnames for h in required_headers)
                    rows = list(reader)

                    ohlc_ok = True
                    ts_ok = True
                    schema_ok = header_ok and len(rows) > 0
                    seen_dates = set()
                    prev_date = None
                    malformed_rows = []
                    ordering_direction = None

                    if not schema_ok:
                        malformed_rows.append(f"Invalid CSV headers or empty rows: found {fieldnames}")

                    for idx, r in enumerate(rows):
                        # Strict timestamp parsing
                        d_str = r.get("Date", "").strip()
                        try:
                            curr_dt = datetime.strptime(d_str, "%Y-%m-%d").date()
                        except Exception:
                            malformed_rows.append(f"Row {idx}: invalid date format '{d_str}'")
                            ts_ok = False
                            continue

                        # Duplicate-date rejection
                        if curr_dt in seen_dates:
                            malformed_rows.append(f"Row {idx}: duplicate date '{d_str}'")
                            ts_ok = False
                            continue
                        seen_dates.add(curr_dt)

                        # Chronological-order validation (monotonic increasing or decreasing)
                        if prev_date is not None:
                            diff = (curr_dt - prev_date).days
                            curr_dir = 1 if diff > 0 else -1
                            if ordering_direction is None:
                                ordering_direction = curr_dir
                            elif curr_dir != ordering_direction:
                                malformed_rows.append(f"Row {idx}: non-monotonic date ordering")
                                ts_ok = False
                                continue
                        prev_date = curr_dt

                        # Numeric & non-finite value rejection, Volume validation
                        try:
                            o = float(r["Open"])
                            h = float(r["High"])
                            l = float(r["Low"])
                            c = float(r["Close"])
                            vol_raw = r.get("Volume")
                            if vol_raw is None or str(vol_raw).strip() == "":
                                raise ValueError("Missing Volume")
                            vol = float(vol_raw)
                        except (ValueError, TypeError, KeyError) as e:
                            malformed_rows.append(f"Row {idx}: non-numeric OHLCV: {e}")
                            ohlc_ok = False
                            continue

                        if not (math.isfinite(o) and math.isfinite(h) and math.isfinite(l) and math.isfinite(c) and math.isfinite(vol)):
                            malformed_rows.append(f"Row {idx}: non-finite price or volume")
                            ohlc_ok = False
                            continue

                        if o <= 0 or h <= 0 or l <= 0 or c <= 0 or vol < 0:
                            malformed_rows.append(f"Row {idx}: non-positive price or negative volume")
                            ohlc_ok = False
                            continue

                        if not (l <= o <= h and l <= c <= h and h >= l):
                            malformed_rows.append(f"Row {idx}: violated OHLC relationships (O={o}, H={h}, L={l}, C={c})")
                            ohlc_ok = False
                            continue

                    has_malformed = len(malformed_rows) > 0
                    all_ohlc_valid = ohlc_ok and not has_malformed
                    all_ts_valid = ts_ok and not has_malformed

                    record_result(
                        provider="Stooq",
                        endpoint_category="daily_csv",
                        instrument="AAPL",
                        transport_type="HTTP",
                        transport_reachable=(resp.status == 200),
                        http_status_applicable=True,
                        http_status=resp.status,
                        http_status_valid=(resp.status == 200),
                        content_type_applicable=True,
                        content_type=content_type,
                        content_type_valid=("text/csv" in content_type or "plain" in content_type),
                        schema_valid=bool(schema_ok and not has_malformed),
                        records_valid=(len(rows) > 0 and not has_malformed),
                        records_count=len(rows),
                        ohlc_applicable=True,
                        ohlc_valid=all_ohlc_valid,
                        timestamp_applicable=True,
                        timestamp_valid=all_ts_valid,
                        provenance_valid=True,
                        freshness_status="END_OF_DAY",
                        authentication_status="NOT_APPLICABLE (PUBLIC)",
                        latency_ms=elapsed,
                        response_size_bytes=len(raw),
                        retrieval_timestamp_utc=recv_utc,
                        market_data_timestamp_utc=rows[-1].get("Date") if rows else None,
                        notes=f"Parsed genuine Stooq CSV: {len(rows)} daily bars. OHLC={all_ohlc_valid}, TS={all_ts_valid}",
                    )
                    log_f.write(f"[STOOQ CSV OK] Parsed {len(rows)} bars in {elapsed:.1f}ms\n")
        except Exception as e:
            elapsed = (time.time() - t0) * 1000
            record_result(
                provider="Stooq",
                endpoint_category="daily_csv",
                instrument="AAPL",
                transport_type="HTTP",
                transport_reachable=False,
                http_status_applicable=True,
                http_status=getattr(e, "code", 500) if hasattr(e, "code") else 500,
                http_status_valid=False,
                content_type_applicable=True,
                content_type="text/plain",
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
                authentication_status="NOT_APPLICABLE (PUBLIC)",
                latency_ms=elapsed,
                response_size_bytes=0,
                retrieval_timestamp_utc=recv_utc,
                market_data_timestamp_utc=None,
                error_message=str(e),
            )
            log_f.write(f"[STOOQ ERROR]: {e}\n")


def compute_provider_summary(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute strictly reconciled counts separating execution passes, payload validations, blocks, and expected error handling."""
    from collections import defaultdict

    by_provider = {}
    stats = defaultdict(lambda: {
        "total_tests": 0,
        "passing_tests": 0,
        "failed_tests": 0,
        "blocked_tests": 0,
        "valid_market_data_payloads": 0,
        "invalid_or_incomplete_payloads": 0,
        "expected_error_handling_cases": 0,
        "reachable_count": 0,
        "freshness_verified_count": 0,
        "provenance_verified_count": 0,
        "auth_states": set(),
    })

    for r in results:
        prov = r["provider"]
        s = stats[prov]
        s["total_tests"] += 1
        if r.get("test_execution_passed", r.get("overall_test_passed")):
            s["passing_tests"] += 1
        else:
            s["failed_tests"] += 1
        if r.get("blocked_by_upstream_controls") or "BLOCKED" in r.get("authentication_status", ""):
            s["blocked_tests"] += 1
        if r.get("expected_error_handling_case") or r.get("endpoint_category") == "error_handling":
            s["expected_error_handling_cases"] += 1
        elif r.get("market_data_payload_validated"):
            s["valid_market_data_payloads"] += 1
        else:
            s["invalid_or_incomplete_payloads"] += 1

        if r.get("provider_reachable", r.get("transport_reachable")):
            s["reachable_count"] += 1
        if r.get("freshness_verified"):
            s["freshness_verified_count"] += 1
        if r.get("provenance_verified", r.get("provenance_valid")):
            s["provenance_verified_count"] += 1
        s["auth_states"].add(r["authentication_status"])

    totals = {
        "total_tests": 0,
        "passing_tests": 0,
        "failed_tests": 0,
        "blocked_tests": 0,
        "valid_market_data_payloads": 0,
        "invalid_or_incomplete_payloads": 0,
        "expected_error_handling_cases": 0,
        "reachable_count": 0,
        "freshness_verified_count": 0,
        "provenance_verified_count": 0,
    }

    for prov, s in stats.items():
        md_attempts = s["valid_market_data_payloads"] + s["invalid_or_incomplete_payloads"]
        md_rate_pct = round((s["valid_market_data_payloads"] / md_attempts) * 100.0, 1) if md_attempts > 0 else None
        by_provider[prov] = {
            "total_tests": s["total_tests"],
            "passing_tests": s["passing_tests"],
            "failed_tests": s["failed_tests"],
            "blocked_tests": s["blocked_tests"],
            "valid_market_data_payloads": s["valid_market_data_payloads"],
            "invalid_or_incomplete_payloads": s["invalid_or_incomplete_payloads"],
            "expected_error_handling_cases": s["expected_error_handling_cases"],
            "market_data_validation_rate_pct": md_rate_pct,
            "reachable_count": s["reachable_count"],
            "freshness_verified_count": s["freshness_verified_count"],
            "provenance_verified_count": s["provenance_verified_count"],
            "auth_states": sorted(s["auth_states"]),
        }
        for k in totals:
            totals[k] += s[k]

    total_md_attempts = totals["valid_market_data_payloads"] + totals["invalid_or_incomplete_payloads"]
    totals["market_data_validation_rate_pct"] = (
        round((totals["valid_market_data_payloads"] / total_md_attempts) * 100.0, 1)
        if total_md_attempts > 0
        else None
    )

    assert totals["total_tests"] == totals["passing_tests"] + totals["failed_tests"]
    assert totals["total_tests"] == (
        totals["valid_market_data_payloads"]
        + totals["invalid_or_incomplete_payloads"]
        + totals["expected_error_handling_cases"]
    )
    assert totals["blocked_tests"] <= totals["failed_tests"]

    return {"by_provider": by_provider, "totals": totals}


def generate_provider_report_table(results: List[Dict[str, Any]]) -> str:
    """Generate reconciled Markdown table separating test passes from market-data payload validations."""
    summary = compute_provider_summary(results)
    by_provider = summary["by_provider"]
    totals = summary["totals"]

    lines = [
        "| Provider | Total Tests | Passed | Failed | Blocked (Subset of Failed) | Valid Market-Data Payloads | Invalid/Incomplete Payloads | Expected Auth/Error Cases | Primary Auth State | Data Validation Rate (Market-Data Only) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- | :---: |",
    ]

    for prov, s in by_provider.items():
        auth_desc = ", ".join(s["auth_states"])
        md_total = s["valid_market_data_payloads"] + s["invalid_or_incomplete_payloads"]
        rate_str = (
            f"{s['valid_market_data_payloads']}/{md_total} ({s['market_data_validation_rate_pct']}%)"
            if md_total > 0
            else "N/A (0 market-data tests)"
        )
        lines.append(
            f"| **{prov}** | {s['total_tests']} | {s['passing_tests']} | {s['failed_tests']} | {s['blocked_tests']} "
            f"| {s['valid_market_data_payloads']} | {s['invalid_or_incomplete_payloads']} | {s['expected_error_handling_cases']} "
            f"| `{auth_desc}` | {rate_str} |"
        )

    tot_md = totals["valid_market_data_payloads"] + totals["invalid_or_incomplete_payloads"]
    tot_rate = f"{totals['valid_market_data_payloads']}/{tot_md} ({totals['market_data_validation_rate_pct']}%)" if tot_md > 0 else "N/A"
    lines.append(
        f"| **RECONCILED TOTAL** | **{totals['total_tests']}** | **{totals['passing_tests']}** | **{totals['failed_tests']}** | **{totals['blocked_tests']}** "
        f"| **{totals['valid_market_data_payloads']}** | **{totals['invalid_or_incomplete_payloads']}** | **{totals['expected_error_handling_cases']}** "
        f"| **Separated Dimensions** | **{tot_rate}** |"
    )
    return "\n".join(lines)


def main():
    print("Executing Mission 13.2.3 Multi-Dimensional Provider Validation Harness...")
    RESULTS.clear()
    test_yahoo_finance()
    test_tejhq()
    test_nse_official_bhavcopy()
    test_twelve_data()
    test_finnhub()
    test_stooq()

    summary_file = os.path.join(LOGS_DIR, "PROVIDER_TEST_SUMMARY.json")
    summary_stats = compute_provider_summary(RESULTS)
    totals = summary_stats["totals"]

    summary_data = {
        "mission": "13.2.3",
        "run_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "total_tests": totals["total_tests"],
        "passed_tests": totals["passing_tests"],
        "failed_tests": totals["failed_tests"],
        "blocked_tests": totals["blocked_tests"],
        "valid_market_data_payloads": totals["valid_market_data_payloads"],
        "invalid_or_incomplete_payloads": totals["invalid_or_incomplete_payloads"],
        "expected_error_handling_cases": totals["expected_error_handling_cases"],
        "market_data_validation_rate_pct": totals["market_data_validation_rate_pct"],
        "by_provider": summary_stats["by_provider"],
        "results": RESULTS,
    }

    with open(summary_file, "w", encoding="utf-8") as f:
        json.dump(summary_data, f, indent=2)

    table_md = generate_provider_report_table(RESULTS)
    table_file = os.path.join(LOGS_DIR, "PROVIDER_REPORT_TABLE.md")
    with open(table_file, "w", encoding="utf-8") as f:
        f.write(table_md)

    print(
        f"\nValidation complete! Total: {totals['total_tests']}, Passed: {totals['passing_tests']}, "
        f"Failed: {totals['failed_tests']}, Blocked: {totals['blocked_tests']}, "
        f"Valid Market Payloads: {totals['valid_market_data_payloads']}, "
        f"Invalid/Incomplete: {totals['invalid_or_incomplete_payloads']}, "
        f"Expected Error Handling: {totals['expected_error_handling_cases']}"
    )
    print(f"Summary JSON: {summary_file}")
    print(f"Report Table:\n\n{table_md}\n")


if __name__ == "__main__":
    main()
