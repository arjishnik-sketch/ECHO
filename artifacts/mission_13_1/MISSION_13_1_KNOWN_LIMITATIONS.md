# ECHO INTELLIGENCE — MISSION 13.1 KNOWN LIMITATIONS & OPERATIONAL BOUNDARIES
## Technical Constraints, Provider Thresholds & Future Roadmap

**Report Date:** 2026-11-29  
**Repository:** `D:\AI\Projects\ECHO`  
**Classification:** Operational Transparency Documentation

---

### 1. Market Data Provider Constraints

1. **Stooq Anti-Bot Gating (Category F):**
   - Direct HTTP requests to `stooq.com/q/d/l/?s=...` are intercepted by a Cloudflare-style JavaScript browser challenge.
   - Programmatic unauthenticated scraping is officially rejected and marked `FAILED (ANTI_BOT_BLOCKED)`.

2. **Finnhub Authentication Requirement:**
   - Finnhub endpoints reject unauthenticated queries with `HTTP 401 Unauthorized`.
   - Free account registration grants an API key supporting 60 calls/minute. Without a user-supplied key in `FINNHUB_API_KEY`, Finnhub is honestly classified as unconfigured.

3. **Twelve Data Free Tier Thresholds:**
   - The public demo key (`apikey=demo`) is restricted to select symbols (such as `AAPL`).
   - Broad equity and ETF queries require a personal registered API key with rate limits of 8 requests/minute and 800 requests/day.

4. **TejHQ End-of-Day Publication Schedule & Licensing:**
   - TejHQ provides daily settlement Bhavcopy data straight from exchange closing files.
   - Files land daily between 19:00 and 22:00 IST. It cannot provide intraday live tick streams during active trading hours.
   - Derived from public exchange files; commercial multi-tenant SaaS redistribution requires direct agreements with NSE/BSE.

5. **Yahoo Finance Dissemination Delays:**
   - Yahoo Finance is used as an unauthenticated research fallback.
   - Quotes and intraday bars are subject to a 15-minute exchange dissemination delay and must never be labeled as real-time tick data.

---

### 2. Analytical & Execution Boundaries

1. **Non-Execution Mandate:**
   - ECHO remains strictly an institutional analytics, forecasting, and risk intelligence platform.
   - Live broker order submission and direct execution routing are disabled by policy.

2. **Historical VaR Minimum Observations:**
   - Historical Simulation Value at Risk (95% 1-Day) requires a minimum of 20 historical sessions.
   - If an asset lacks sufficient trading history, ECHO explicitly outputs: `"Insufficient data to calculate VaR"`.
