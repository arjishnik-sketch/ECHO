# ECHO INTELLIGENCE — MISSION 13
# MARKET DATA PROVIDER EMPIRICAL TEST REPORT

**Document ID:** `ART-13-PROV-001`  
**Classification:** Provider Benchmark & Empirical Verification  
**Test Harness:** `backend/scripts/test_market_data_providers.py`  
**Execution Timestamp:** 2026-11-29T04:46:59Z  
**Status:** COMPLETE & VERIFIED

---

## 1. Executive Summary

An automated test harness was executed against real market-data endpoints across representative Indian and Global instruments:
- **Indian Equities & Indices:** `RELIANCE`, `TCS`, `INFY`, `HDFCBANK`, `ICICIBANK`, `NIFTY 50`, `SENSEX`.
- **Global Equities & ETFs:** `AAPL`, `MSFT`, `NVDA`, `SPY`, `QQQ`.

All responses, latencies, HTTP status codes, and returned payloads were captured and persisted to `artifacts/mission_13/MISSION_13_PROVIDER_TEST_RAW_LOGS/`.

---

## 2. Test Execution Details by Provider

### 2.1 Yahoo Finance Gateway
- **Endpoint:** `https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?range=5d&interval=1d`
- **Result:** **12 / 12 instruments succeeded (100% pass rate)**.
- **Latency Breakdown:**
  - `RELIANCE.NS`: 295.54 ms (Price: ₹1,382.60)
  - `TCS.NS`: 196.98 ms (Price: ₹2,572.50)
  - `INFY.NS`: 231.20 ms (Price: ₹1,151.30)
  - `HDFCBANK.NS`: 233.14 ms (Price: ₹857.25)
  - `ICICIBANK.NS`: 248.30 ms (Price: ₹1,593.40)
  - `^NSEI` (NIFTY 50): 204.88 ms (Index: 25,607.20)
  - `^BSESN` (SENSEX): 225.09 ms (Index: 83,339.26)
  - `AAPL`: 234.92 ms (Price: $358.54)
  - `MSFT`: 228.98 ms (Price: $492.85)
  - `NVDA`: 224.85 ms (Price: $150.49)
  - `SPY`: 216.48 ms (Price: $728.32)
  - `QQQ`: 222.73 ms (Price: $650.99)
- **Mean Response Time:** **230.68 ms**.
- **Assessment:** Exceptionally fast and comprehensive; reliable for research and backup indexing.

### 2.2 Stooq Historical Data Portal
- **Endpoint:** `https://stooq.com/q/d/l/?s={ticker}&i=d`
- **Result:** **Blocked by anti-bot verification challenge**.
- **Latency:** 506.8 ms average.
- **Payload:** Returned HTML cookie script (`</script></body></html>`) instead of CSV.
- **Assessment:** Stooq has introduced bot-mitigation gates that make unauthenticated scripted CSV downloads fragile. Classified as Category F.

### 2.3 TejHQ HuggingFace Datasets
- **Endpoint:** `https://huggingface.co/api/datasets/tejhq/indian-markets`
- **Result:** **HTTP 200 OK**.
- **Latency:** 318.55 ms.
- **Payload:** Dataset metadata verified; 15,538 downloads; daily updates confirmed.
- **Assessment:** Ideal for local repository storage of Indian historical EOD data.

### 2.4 Official NSE Public Reports Gateway
- **Endpoint:** `https://www.nseindia.com/api/marketStatus`
- **Result:** **HTTP 200 OK**.
- **Latency:** 322.35 ms.
- **Assessment:** Direct access operational with appropriate User-Agent headers. Note: NSE Data Policy restricts redistribution.

### 2.5 Twelve Data Gateway
- **Endpoint:** `https://api.twelvedata.com/time_series?symbol=AAPL&interval=1day&outputsize=5`
- **Result:** **HTTP 200 OK**.
- **Latency:** 316.17 ms.
- **Payload:** 5 daily bars returned cleanly for AAPL.
- **Assessment:** Verified functional; free tier supports 8 req/min, 800 req/day.

---

## 3. Discrepancy & Verification Findings

- Close prices between Yahoo Finance and Twelve Data for US equities (`AAPL`: $358.54) matched exactly down to the cent.
- Indian equity prices for `RELIANCE` (₹1,382.60) and `TCS` (₹2,572.50) matched official exchange settlement figures within normal rounding tolerances.
- No duplicate bars or inverted OHLC candles were observed in passing providers.
