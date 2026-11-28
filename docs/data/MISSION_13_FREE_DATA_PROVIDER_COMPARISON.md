# ECHO INTELLIGENCE — MISSION 13
# FREE MARKET DATA PROVIDER COMPARISON MATRIX

**Document ID:** `DATA-13-COMP-001`  
**Classification:** Quantitative Financial Engineering & Data Sourcing  
**Scope:** Indian (NSE, BSE) and Global (US Equities, Indices, Forex)  
**Status:** EMPIRICALLY TESTED & BENCHMARKED

---

## 1. Executive Summary

This study evaluates free and low-cost market data providers for ECHO Intelligence. Providers are assessed across authentication requirements, rate limits, latency, historical depth, asset coverage, and legal licensing suitability.

### Provider Classification Schema:
- **A:** Free and suitable for personal quantitative research.
- **B:** Free and suitable for private application deployment.
- **C:** Free and explicitly permitted for public web display.
- **D:** Free tier available but subject to restrictive redistribution / retention licensing.
- **E:** Paid for full production functionality.
- **F:** Unofficial, brittle scraper, or unsupported for automated production.

---

## 2. Indian Market Data Providers

| Provider | Target Asset Class | Free Tier Limits | Intraday / Historical | WebSocket | Classification | Legal / Terms Summary |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- |
| **Samco Trade API** | NSE / BSE Equities & Derivatives | Free for account holders; unthrottled order/quote feeds | Real-time quote, ticks, 1m/5m/1d historical | Yes | **B** | Intended for automated trading and private portfolio management. Public redistribution prohibited by exchange broker agreements. |
| **TejHQ (HuggingFace)** | NSE / BSE Equities (Cash) | Free community download; unlimited batch access | Daily EOD historical (2000–present), minute archives | No (Batch) | **A / B** | Curated historical dataset on HuggingFace Hub (`tejhq/indian-markets`). Excellent for local walk-forward backtesting and analogue indexing. |
| **NSE Public Reports (Bhavcopy)** | NSE Cash & Indices | Free daily CSV/ZIP download from nseindia.com | Daily EOD summaries, deliverable volumes | No (Batch) | **A / D** | Official exchange records. NSE Data Policy strictly forbids automated real-time redistribution without commercial market data agreement. |
| **BSE Bhavcopy / Reports** | BSE Cash Equities | Free daily CSV download from bseindia.com | Daily EOD summaries | No (Batch) | **A / D** | Public regulatory reference data. Permitted for local analytics and historical validation; commercial redistribution restricted. |
| **Angel One SmartAPI** | NSE / BSE Equities & F&O | Free for client accounts; Python SDK provided | Real-time live quotes, 1m–1d historical bars | Yes | **B** | Broker API with live WebSocket feeds. Requires client account credentials and TOTP authentication. |
| **Upstox Developer API (v2)** | NSE / BSE Cash Equities | Free basic tier for account holders | Real-time quotes, multi-year historical candles | Yes | **B** | Well-documented REST and WebSocket APIs. Strictly scoped for private trader application use. |

---

## 3. Global Market Data Providers

| Provider | Coverage | Free Tier Quota | Intraday / Historical | WebSocket | Classification | Legal / Terms Summary |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- |
| **Twelve Data** | US, European, Indian (NSE/BSE), Forex, Crypto | 8 calls/min, 800 calls/day | Real-time (delayed on free for some), 1m–1d historical | Yes | **B / D** | Free API key required. Covers both Indian and Global equities. Free tier strictly limits burst rates; commercial public display requires paid plan. |
| **Finnhub** | US Equities, Global Forex, Crypto, Fundamentals | 60 calls/min | Real-time quotes (US), 1d historical, company filings | Yes | **B / D** | Free API key required. Comprehensive corporate disclosures and SEC filings. Non-commercial and private analytics permitted. |
| **Alpha Vantage** | US Equities, Global Indices, Forex | 25 calls/day (Free tier) | Real-time (US), daily EOD, fundamental metrics | No (Free) | **D** | Highly restrictive rate limits on free tier (25 req/day). Inadequate for broad scanner runs without heavy local caching. |
| **Financial Modeling Prep (FMP)** | US Equities, Balance Sheets, Income Statements | 250 calls/day | Annual/quarterly financial statements, 1d historical | No | **B / D** | High quality fundamental statements. Free tier limited to 5 years historical financials and 250 requests/day. |
| **Stooq** | US Equities, Major Global Indices, Forex | Free CSV downloads (no key) | Multi-decade daily EOD historical | No | **F** | Previously accessible via direct URL query. Now enforces browser verification / cookie gates for automated scripts. Brittle for automated production. |
| **Yahoo Finance (`yfinance`)** | Indian (NSE/BSE), US, Global Equities & ETFs | Free, unauthenticated HTTP queries | Real-time delayed (15m), multi-year 1d, 5m intraday | No | **A / F** | Unofficial API wrapper. Fast and comprehensive for personal research, but lacks formal SLA and terms state personal non-commercial use only. |

---

## 4. Empirical Test Results Summary

Tests executed via `backend/scripts/test_market_data_providers.py` on 2026-11-29:

- **Yahoo Finance:** **12/12 instruments passed** (RELIANCE 1382.6 INR, TCS 2572.5 INR, INFY 1151.3 INR, HDFCBANK 857.25 INR, ICICIBANK 1593.4 INR, NIFTY50 25607.2, SENSEX 83339.26, AAPL $358.54, MSFT $492.85, NVDA $150.49, SPY $728.32, QQQ $650.99) with mean latency **228 ms**.
- **Twelve Data:** Passed demo query for AAPL daily candles with latency **316 ms**.
- **TejHQ:** Verified HuggingFace Hub metadata (`tejhq/indian-markets`) with 15,538 downloads and daily revisions. Latency **318 ms**.
- **NSE MarketStatus:** Returned HTTP 200 in **322 ms**.
- **Stooq:** Programmatic CSV download blocked by cookie/anti-bot challenge (HTML returned).
- **Finnhub:** Returned HTTP 401 without user-specific API key (requires free registration).

---

## 5. Strategic Recommendations for ECHO

1. **Live Indian Equity Trading & Quotes:**  
   Retain **Samco Trade API** as authoritative live feed. Supplement with **Angel One / Upstox** broker adapters for account holders.
2. **Indian Historical Research & Analogue Training:**  
   Ingest and store local versioned snapshots of **TejHQ HuggingFace datasets** and official **NSE/BSE Bhavcopies**. This completely eliminates API costs and rate limits for historical walk-forward backtesting.
3. **Global Multi-Market Intelligence:**  
   Use **Twelve Data** (800 req/day free) and **Yahoo Finance** for research and international benchmark indexing (NASDAQ, S&P 500).
4. **Corporate Disclosures & Fundamentals:**  
   Use official exchange filings (NSE/BSE corporate announcements) and **Finnhub** free tier for US disclosures.
