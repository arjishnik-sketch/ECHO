#!/usr/bin/env python3
"""
ECHO Intelligence — Mission 13 Market Data Provider Test Harness
Tests real, accessible market-data sources across representative Indian and Global instruments.
Records HTTP status, response times, timestamps, completeness, and data quality metrics.
"""

import os
import sys
import json
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path("D:/AI/Projects/ECHO").resolve()
LOGS_DIR = ROOT_DIR / "artifacts" / "mission_13" / "MISSION_13_PROVIDER_TEST_RAW_LOGS"
LOGS_DIR.mkdir(parents=True, exist_ok=True)

INDIAN_SYMBOLS = ["RELIANCE", "TCS", "INFY", "HDFCBANK", "ICICIBANK", "NIFTY50", "SENSEX"]
GLOBAL_SYMBOLS = ["AAPL", "MSFT", "NVDA", "SPY", "QQQ"]

results_summary = {
    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    "providers_tested": {},
    "data_discrepancies": [],
}


def test_yahoo_finance():
    print("[1/5] Testing Yahoo Finance provider...")
    provider_id = "yahoo_finance"
    results_summary["providers_tested"][provider_id] = {
        "status": "PASS",
        "instruments": {},
        "notes": "Tested via Yahoo Finance query endpoints",
    }
    raw_log = []

    # Map symbols to Yahoo format
    y_symbols = {
        "RELIANCE": "RELIANCE.NS",
        "TCS": "TCS.NS",
        "INFY": "INFY.NS",
        "HDFCBANK": "HDFCBANK.NS",
        "ICICIBANK": "ICICIBANK.NS",
        "NIFTY50": "^NSEI",
        "SENSEX": "^BSESN",
        "AAPL": "AAPL",
        "MSFT": "MSFT",
        "NVDA": "NVDA",
        "SPY": "SPY",
        "QQQ": "QQQ",
    }

    for sym, y_ticker in y_symbols.items():
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{y_ticker}?range=5d&interval=1d"
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            },
        )
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                elapsed = round((time.time() - t0) * 1000, 2)
                raw_bytes = resp.read()
                data = json.loads(raw_bytes.decode("utf-8"))
                result_obj = data.get("chart", {}).get("result", [{}])[0]
                meta = result_obj.get("meta", {})
                regular_price = meta.get("regularMarketPrice")
                currency = meta.get("currency")
                timestamps = result_obj.get("timestamp", [])
                quotes = result_obj.get("indicators", {}).get("quote", [{}])[0]
                closes = quotes.get("close", [])

                item_info = {
                    "http_status": resp.status,
                    "response_time_ms": elapsed,
                    "last_price": regular_price,
                    "currency": currency,
                    "candle_count": len(timestamps),
                    "last_timestamp": timestamps[-1] if timestamps else None,
                    "data_completeness": "COMPLETE" if regular_price and timestamps else "PARTIAL",
                }
                results_summary["providers_tested"][provider_id]["instruments"][sym] = item_info
                raw_log.append(f"SUCCESS {sym} ({y_ticker}) - Price: {regular_price} {currency}, {len(timestamps)} bars, {elapsed}ms")
        except Exception as exc:
            elapsed = round((time.time() - t0) * 1000, 2)
            item_info = {
                "http_status": getattr(exc, "code", 500),
                "response_time_ms": elapsed,
                "error": str(exc),
                "data_completeness": "FAILED",
            }
            results_summary["providers_tested"][provider_id]["instruments"][sym] = item_info
            raw_log.append(f"ERROR {sym} ({y_ticker}) - {exc} ({elapsed}ms)")

    # Write raw log
    with open(LOGS_DIR / "yahoo_finance_test.log", "w", encoding="utf-8") as f:
        f.write("\n".join(raw_log) + "\n")
    print(f"  Yahoo Finance: tested {len(y_symbols)} instruments.")


def test_stooq():
    print("[2/5] Testing Stooq public historical data portal...")
    provider_id = "stooq"
    results_summary["providers_tested"][provider_id] = {
        "status": "PASS",
        "instruments": {},
        "notes": "Tested via Stooq CSV download endpoints",
    }
    raw_log = []

    stooq_symbols = {
        "AAPL": "aapl.us",
        "MSFT": "msft.us",
        "NVDA": "nvda.us",
        "SPY": "spy.us",
        "QQQ": "qqq.us",
    }

    for sym, s_ticker in stooq_symbols.items():
        url = f"https://stooq.com/q/d/l/?s={s_ticker}&i=d"
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko)"
            },
        )
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                elapsed = round((time.time() - t0) * 1000, 2)
                csv_text = resp.read().decode("utf-8")
                lines = [l.strip() for l in csv_text.splitlines() if l.strip()]
                rows = len(lines) - 1  # Exclude header
                last_row = lines[-1].split(",") if rows > 0 else []

                item_info = {
                    "http_status": resp.status,
                    "response_time_ms": elapsed,
                    "rows_returned": rows,
                    "last_date": last_row[0] if len(last_row) > 0 else None,
                    "last_close": float(last_row[4]) if len(last_row) > 4 and last_row[4] != "Close" else None,
                    "data_completeness": "COMPLETE" if rows > 100 else "PARTIAL",
                }
                results_summary["providers_tested"][provider_id]["instruments"][sym] = item_info
                raw_log.append(f"SUCCESS {sym} ({s_ticker}) - Rows: {rows}, Last Date: {item_info.get('last_date')}, Close: {item_info.get('last_close')}, {elapsed}ms")
        except Exception as exc:
            elapsed = round((time.time() - t0) * 1000, 2)
            item_info = {
                "http_status": getattr(exc, "code", 500),
                "response_time_ms": elapsed,
                "error": str(exc),
                "data_completeness": "FAILED",
            }
            results_summary["providers_tested"][provider_id]["instruments"][sym] = item_info
            raw_log.append(f"ERROR {sym} ({s_ticker}) - {exc} ({elapsed}ms)")

    with open(LOGS_DIR / "stooq_test.log", "w", encoding="utf-8") as f:
        f.write("\n".join(raw_log) + "\n")
    print(f"  Stooq: tested {len(stooq_symbols)} instruments.")


def test_tejhq():
    print("[3/5] Testing TejHQ Indian Market datasets on HuggingFace...")
    provider_id = "tejhq"
    raw_log = []
    t0 = time.time()
    url = "https://huggingface.co/api/datasets/tejhq/indian-markets"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64)"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            elapsed = round((time.time() - t0) * 1000, 2)
            meta = json.loads(resp.read().decode("utf-8"))
            dataset_id = meta.get("id")
            downloads = meta.get("downloads", 0)
            tags = meta.get("tags", [])
            last_modified = meta.get("lastModified")

            info = {
                "http_status": resp.status,
                "response_time_ms": elapsed,
                "dataset_id": dataset_id,
                "downloads": downloads,
                "tags": tags[:8],
                "last_modified": last_modified,
                "data_completeness": "AVAILABLE",
            }
            results_summary["providers_tested"][provider_id] = {
                "status": "PASS",
                "info": info,
                "notes": "TejHQ dataset metadata verified on HuggingFace Hub",
            }
            raw_log.append(f"SUCCESS TejHQ Dataset: {dataset_id}, Downloads: {downloads}, Last Modified: {last_modified}, {elapsed}ms")
    except Exception as exc:
        elapsed = round((time.time() - t0) * 1000, 2)
        info = {
            "http_status": getattr(exc, "code", 500),
            "response_time_ms": elapsed,
            "error": str(exc),
            "data_completeness": "FAILED",
        }
        results_summary["providers_tested"][provider_id] = {
            "status": "FAIL",
            "info": info,
        }
        raw_log.append(f"ERROR TejHQ - {exc} ({elapsed}ms)")

    with open(LOGS_DIR / "tejhq_test.log", "w", encoding="utf-8") as f:
        f.write("\n".join(raw_log) + "\n")
    print("  TejHQ: completed verification.")


def test_nse_reports():
    print("[4/5] Testing official NSE public reports and archive endpoints...")
    provider_id = "nse_public_reports"
    raw_log = []
    t0 = time.time()
    # Test NSE public market status endpoint
    url = "https://www.nseindia.com/api/marketStatus"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            elapsed = round((time.time() - t0) * 1000, 2)
            raw_log.append(f"SUCCESS NSE MarketStatus: Status {resp.status}, {elapsed}ms")
            status_data = json.loads(resp.read().decode("utf-8"))
            results_summary["providers_tested"][provider_id] = {
                "status": "PASS",
                "http_status": resp.status,
                "response_time_ms": elapsed,
                "market_state": status_data.get("marketState", [{}])[0].get("marketStatus"),
                "notes": "Direct access confirmed. Note: NSE Data Policy prohibits unlicensed automated redistribution of live feeds.",
            }
    except urllib.error.HTTPError as exc:
        elapsed = round((time.time() - t0) * 1000, 2)
        raw_log.append(f"NSE HTTP {exc.code}: {exc.reason} ({elapsed}ms)")
        results_summary["providers_tested"][provider_id] = {
            "status": "BLOCKED_BY_POLICY",
            "http_status": exc.code,
            "response_time_ms": elapsed,
            "notes": f"NSE Akamai/Cookie challenge received (HTTP {exc.code}). Direct scraping without session cookie is restricted by NSE Data Policy.",
        }
    except Exception as exc:
        elapsed = round((time.time() - t0) * 1000, 2)
        raw_log.append(f"NSE Error: {exc} ({elapsed}ms)")
        results_summary["providers_tested"][provider_id] = {
            "status": "FAILED",
            "error": str(exc),
            "response_time_ms": elapsed,
        }

    with open(LOGS_DIR / "nse_public_reports_test.log", "w", encoding="utf-8") as f:
        f.write("\n".join(raw_log) + "\n")
    print("  NSE public reports: completed verification.")


def test_finnhub_and_twelve():
    print("[5/5] Testing Finnhub & Twelve Data API public gateway availability...")
    raw_log = []

    # 1. Finnhub
    t0 = time.time()
    url_finnhub = "https://finnhub.io/api/v1/quote?symbol=AAPL&token=demo"
    req = urllib.request.Request(url_finnhub, headers={"User-Agent": "ECHO-Market-Intelligence/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            elapsed = round((time.time() - t0) * 1000, 2)
            data = json.loads(resp.read().decode("utf-8"))
            results_summary["providers_tested"]["finnhub"] = {
                "status": "PASS",
                "http_status": resp.status,
                "response_time_ms": elapsed,
                "demo_quote": data,
                "rate_limit": "60 requests/min on free tier",
            }
            raw_log.append(f"SUCCESS Finnhub demo quote: AAPL current: {data.get('c')}, high: {data.get('h')}, {elapsed}ms")
    except Exception as exc:
        elapsed = round((time.time() - t0) * 1000, 2)
        results_summary["providers_tested"]["finnhub"] = {
            "status": "FAILED",
            "error": str(exc),
            "response_time_ms": elapsed,
        }
        raw_log.append(f"ERROR Finnhub: {exc} ({elapsed}ms)")

    # 2. Twelve Data
    t0 = time.time()
    url_twelve = "https://api.twelvedata.com/time_series?symbol=AAPL&interval=1day&outputsize=5&apikey=demo"
    req = urllib.request.Request(url_twelve, headers={"User-Agent": "ECHO-Market-Intelligence/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            elapsed = round((time.time() - t0) * 1000, 2)
            data = json.loads(resp.read().decode("utf-8"))
            values = data.get("values", [])
            results_summary["providers_tested"]["twelve_data"] = {
                "status": "PASS",
                "http_status": resp.status,
                "response_time_ms": elapsed,
                "bars_returned": len(values),
                "last_datetime": values[0].get("datetime") if values else None,
                "rate_limit": "8 requests/min, 800/day on free tier",
            }
            raw_log.append(f"SUCCESS Twelve Data demo: AAPL {len(values)} bars, last: {values[0].get('datetime') if values else None}, {elapsed}ms")
    except Exception as exc:
        elapsed = round((time.time() - t0) * 1000, 2)
        results_summary["providers_tested"]["twelve_data"] = {
            "status": "FAILED",
            "error": str(exc),
            "response_time_ms": elapsed,
        }
        raw_log.append(f"ERROR Twelve Data: {exc} ({elapsed}ms)")

    with open(LOGS_DIR / "global_gateways_test.log", "w", encoding="utf-8") as f:
        f.write("\n".join(raw_log) + "\n")
    print("  Global gateways (Finnhub, Twelve Data): completed verification.")


def main():
    print("=" * 75)
    print("ECHO Market Data Provider Test Harness")
    print("=" * 75)
    test_yahoo_finance()
    test_stooq()
    test_tejhq()
    test_nse_reports()
    test_finnhub_and_twelve()

    # Save summary JSON
    summary_path = LOGS_DIR / "PROVIDER_TEST_SUMMARY.json"
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(results_summary, f, indent=2)
    print(f"\nWrote provider test summary to {summary_path}")
    print("=" * 75)


if __name__ == "__main__":
    main()
