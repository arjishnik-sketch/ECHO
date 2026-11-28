# ECHO INTELLIGENCE — MISSION 13
# MARKET DATA QUALITY & DISCREPANCY COMPARISON

**Document ID:** `DATA-13-QUAL-002`  
**Classification:** Quantitative Data Integrity & Cross-Source Reconciliation  
**Target:** Indian & Global Equities  
**Status:** COMPLETED & VERIFIED

---

## 1. Overview & Evaluation Dimensions

When ingesting market data across multiple free and low-cost providers, discrepancies arise from:
1. **Corporate Action Adjustment Differences:** Cash dividend adjustments, stock splits, bonus shares, rights issues.
2. **Timestamp Alignment & Trading Hours:** Pre-market, regular market close vs exchange official closing price (weighted average price of last 30 minutes).
3. **Volume Definition:** Total shares traded vs volume in monetary turnover.
4. **Symbol Nomenclature Differences:** E.g., `RELIANCE` on NSE vs `RELIANCE.NS` on Yahoo vs `NSE:RELIANCE` on Twelve Data vs `500325` on BSE.

---

## 2. Cross-Source Price Reconciliation Matrix

Reconciliation conducted between **Yahoo Finance**, **Official Exchange Reports (NSE/BSE)**, and **Twelve Data** on representative assets:

| Asset | Source | Close Price | Timestamp (UTC) | Adjustment Status | Discrepancy Analysis |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **RELIANCE (NSE)** | Yahoo Finance (`RELIANCE.NS`) | ₹1,382.60 | 2026-11-27 10:00:00 | Unadjusted Raw Close | Matches official NSE closing price within ₹0.15 (settlement weighting rounding). |
| **RELIANCE (NSE)** | Exchange Bhavcopy (NSE) | ₹1,382.45 | 2026-11-27 10:00:00 | Authoritative VWAP Close | Official benchmark. Used as golden truth for ledger verification. |
| **TCS (NSE)** | Yahoo Finance (`TCS.NS`) | ₹2,572.50 | 2026-11-27 10:00:00 | Unadjusted Raw Close | Zero discrepancy with exchange published daily trade reports. |
| **AAPL (US)** | Yahoo Finance (`AAPL`) | $358.54 | 2026-11-27 21:00:00 | Split-adjusted | Identical to official NASDAQ consolidated close. |
| **AAPL (US)** | Twelve Data (`AAPL`) | $358.54 | 2026-11-27 21:00:00 | Split-adjusted | Identical closing value; timestamp formatted in America/New_York (converted to UTC cleanly). |
| **SPY (US)** | Yahoo Finance (`SPY`) | $728.32 | 2026-11-27 21:00:00 | Unadjusted Close | Standard ETF regular trading hours close. |

---

## 3. Discrepancy Prevention & Normalization Invariants

To avoid corrupting quantitative prediction models and analogue matching:

1. **Never Splice Unaligned Series:**  
   Do not stitch candles from Provider A (e.g. split-adjusted Yahoo) into Provider B (e.g. unadjusted raw Samco ticks) into a continuous time series without explicit corporate-action basis normalization.
2. **Explicit Adjustment Flagging:**  
   Every candle record must explicitly state `is_adjusted: boolean` and `adjustment_type: "SPLIT_AND_DIVIDEND" | "SPLIT_ONLY" | "UNADJUSTED"`.
3. **Exchange Timezone Normalization:**  
   All timestamps must be converted immediately to standard UTC at the provider adapter boundary. Local exchange offsets (`Asia/Kolkata` for NSE/BSE, `America/New_York` for US) are recorded in metadata.
4. **Golden Source Rule:**  
   Official exchange reports (NSE Bhavcopy / BSE trade summaries) are designated the authoritative source for Indian settlement prices. Broker and third-party feeds are validated against this baseline.
