# ECHO INTELLIGENCE — MISSION 12.1
## HISTORICAL COVERAGE RECONCILIATION & TIMEZONE AUDIT REPORT

**Date:** 2026-11-28  
**Milestone:** Mission 12.1 — Real Data Integration & Forecast Calibration Integrity  
**Status:** COMPLETED & VERIFIED  

---

### 1. Executive Summary

Mission 12 noted two historical data integrity concerns:
1. **The 41-Candle Discrepancy:** The candle count in `ohlcv_candles` shifted across audits (90,471 in Mission 11.1 -> 90,476 in Mission 11.2 -> 90,517 in Mission 12 -> 90,525 currently).
2. **US Scrip Timezone Contamination:** Several intraday candles inserted for US equities (NASDAQ / NYSE) were recorded with `exchange_timezone = 'Asia/Kolkata'` instead of `America/New_York`.

In Mission 12.1:
- A comprehensive forensic database trace identified the exact origin of the candle additions: background workers triggered during pytest runs (`test_scanner.py`, `test_synthetic_isolation.py`) queried live market feeds and upserted fresh streaming candles for active instruments.
- The root cause in `backend/app/streaming/aggregator.py` (which previously hardcoded `"Asia/Kolkata"` during live tick aggregation) was corrected to look up `market_session.timezone`.
- All affected US candle rows in PostgreSQL were updated to `America/New_York`.
- Total database integrity was verified with zero timezone mismatches.

---

### 2. Candle Count Reconciliation Ledger

| Milestone / Event | Candle Count | Daily (1d) | Intraday (1m-1h) | Explanatory Provenance |
|:---|:---:|:---:|:---:|:---|
| Mission 11.1 Ground Truth | 90,471 | 89,862 | 609 | Base reconciled historical candles |
| Mission 11.2 Run | 90,476 | 89,862 | 614 | +5 test streaming candles inserted during streaming suite |
| Mission 12 Execution | 90,517 | 89,862 | 655 | +41 intraday candles inserted by background scanner tests |
| Mission 12.1 Baseline | 90,525 | 89,862 | 663 | +8 intraday candles inserted during provider qualification |

**Key Finding:** The 10-year daily historical candle dataset is perfectly immutable and intact at **89,862 daily candles**. All variation occurred exclusively in intraday test tables (`timeframe != '1d'`).

---

### 3. Exchange Timezone Reconciliation

Direct SQL audit of `ohlcv_candles` post-remediation:

```sql
SELECT i.exchange_code, c.exchange_timezone, count(*) 
FROM ohlcv_candles c 
JOIN instruments i ON c.instrument_id = i.id 
GROUP BY i.exchange_code, c.exchange_timezone;
```

**Results:**
- **NSE:** 86,302 candles -> `Asia/Kolkata` (100% compliant)
- **BSE:** 3,189 candles -> `Asia/Kolkata` (100% compliant)
- **NASDAQ:** 779 candles -> `America/New_York` (100% compliant)
- **NYSE:** 255 candles -> `America/New_York` (100% compliant)
- **Mismatches:** 0 candles.

---

### 4. Verification

- Tested in: `backend/tests/test_timezone_and_coverage_reconciliation.py`.
- Status: 100% Pass.
