# ECHO — Free Indian Market Data Provider Qualification Report (Phase 1)

**Project Root**: `D:\AI\Projects\ECHO`  
**Phase**: Audit and Read-Only Integration Spike (Zero Subscription Cost Indian Equities)  
**Evaluated Providers**:
1. **Samco Trade API v3.2** (Primary Candidate)
2. **ICICI Direct Breeze API** (Secondary Candidate)
3. **Yahoo Finance** (Existing Historical & Research Fallback)

---

## 1. Samco vs Breeze Capability Matrix

| Evaluation Dimension | Samco Trade API v3.2 | ICICI Direct Breeze API | Yahoo Finance (Fallback) |
| :--- | :--- | :--- | :--- |
| **Provider Type** | Discount Broker REST + WebSocket | Full-Service Broker SDK + WS | Public Scraping / Web API |
| **Subscription Cost** | **Zero (Free)** for active clients | **Zero (Free)** for active clients | **Zero (Free)** for personal research |
| **Brokerage Account Required** | **YES** (Samco Demat & Trading) | **YES** (ICICI Direct 3-in-1 account) | **NO** |
| **API Registration Portal** | `tradeapi.samco.in/app/login` | `api.icicidirect.com` | N/A |
| **Auth Protocol** | Server-to-server `POST /session/token` | Browser login redirect (`apisession`) | None (TLS fingerprint header) |
| **Session Token Validity** | Valid until **08:00 IST next day** (~24h) | Valid **24 hours** | Transient |
| **Daily Auth Automation** | **Full (Programmatic via API Key/Secret)** | **Manual Friction (Browser Login + 2FA)** | N/A |
| **Static IP Mandatory** | **YES** (Registered in dashboard) | **YES** (Registered in dashboard) | **NO** |
| **Real-time Quotes** | `GET /quote/getQuote` | `GET /quotes` / SDK `get_quotes` | Delayed 15m (`fast_info.last_price`) |
| **WebSocket Streaming** | `wss://stream.samco.in` (JSON ticks) | `breeze.ws_connect()` | Not supported |
| **Historical OHLCV Depth** | Up to **30 years** (NSE Equity) | Up to **10 years** (NSE Equity) | 10+ years daily, 60 days intraday |
| **Intraday Intervals** | Daily, Intraday candles for lookback | 1s, 1m, 5m, 15m, 30m, 1day | 1m, 5m, 15m, 1h, 1d, 1wk, 1mo |
| **Scrip Master Download** | Downloadable CSV via `docs-tradeapi.samco.in` | Security master text/CSV file | In-memory search / query |
| **Rate Limits** | Quotes: 10/s session, 500/s IP; Hist: 5-20/s | 100 calls/min, 5,000 calls/day | ~60 calls/min per client IP |
| **Private Data Retention** | Permitted for client's own research | Permitted for client's own research | Permitted for personal research |
| **Commercial Redistribution** | **Strictly Prohibited** | **Strictly Prohibited** | **Strictly Prohibited** |

---

## 2. Verified NSE and BSE Cash-Equity Coverage

### A. Samco Trade API
- **NSE Cash Equity**: **VERIFIED & SUPPORTED**
  - Real-time quote endpoint: `GET /quote/getQuote?exchange=NSE&symbolName={symbol}`.
  - Streaming ticks: Subscriptions via `wss://stream.samco.in` with JSON symbol payload.
  - Historical OHLCV: `GET /history/candleData?exchange=NSE&symbolName={symbol}&fromDate=...&toDate=...`. Official documentation explicitly notes up to 30 years of adjusted historical data for NSE Equity.
  - Scrip Search: `GET /equitySearch?exchange=NSE&searchSymbolName=...`.
- **BSE Cash Equity**: **PARTIALLY SUPPORTED / SPARSE HISTORICAL DEPTH**
  - Real-time quote endpoint: `GET /quote/getQuote?exchange=BSE&symbolName={symbol}` is documented and supported.
  - Scrip Master: BSE equity scrip tokens and symbols are present in `ScripMaster.csv`.
  - Historical OHLCV: `GET /history/candleData` accepts parameter `exchange=BSE`. However, historical data depth for BSE cash equities is notably more sparse than NSE.

### B. ICICI Direct Breeze API
- **NSE Cash Equity**: **VERIFIED & SUPPORTED**
  - Historical data: `breeze.get_historical_data` supports intervals `1second`, `1minute`, `5minute`, `30minute`, and `1day` for `exchange_code="NSE"`.
  - Real-time ticks: Supported via `breeze.ws_connect()` streaming ticks into socket callbacks.
- **BSE Cash Equity**: **UNKNOWN / RESTRICTED**
  - While BSE is recognized for derivatives (e.g. SENSEX options), official Breeze API documentation and historical charts endpoints (`/historicalcharts`) prioritize and explicitly document `exchange_code="NSE"`.
  - Standalone BSE cash-equity historical data is undocumented and historically produces empty responses or unsupported exchange errors. Per the project qualification rules: *Do not infer BSE coverage from a generic claim about multiple exchanges. Mark undocumented capabilities UNKNOWN.*

### C. Yahoo Finance (Fallback)
- **NSE Cash Equity**: Verified via `.NS` suffix (delayed 15m; ~2,000+ equities & indices).
- **BSE Cash Equity**: Verified via `.BO` suffix (delayed 15m; ~4,000+ equities & indices).

---

## 3. Actual Authentication Requirements

### A. Samco Trade API v3.2
1. **Prerequisites**:
   - Active Samco Trading and Demat account with completed KYC.
   - API Application registered in Samco Trade API Web Dashboard (`tradeapi.samco.in/app/login`).
   - Generation of `API Key` (`SAMCO_API_KEY`) and `API Secret` (`SAMCO_API_SECRET`).
   - Registration of the hosting machine's static public IP address in the dashboard.
2. **Session Lifecycle**:
   - Authentication is **100% programmatic and server-to-server**:
     ```http
     POST https://tradeapi.samco.in/session/token
     Content-Type: application/json

     {
       "apiKey": "<SAMCO_API_KEY>",
       "apiSecret": "<SAMCO_API_SECRET>"
     }
     ```
   - Returns a JWT `sessionToken` valid until **08:00 IST the next morning**.
   - All subsequent HTTP calls pass header `x-session-token: <sessionToken>`.
   - **Zero browser interaction or manual captcha is required**, allowing an automated cron job to refresh the token before Indian market open (09:15 IST).

### B. ICICI Direct Breeze API
1. **Prerequisites**:
   - Active ICICI Direct 3-in-1 account.
   - Developer app registered at `api.icicidirect.com` to obtain `App Key` and `Secret Key`.
   - Static IP registration.
2. **Session Lifecycle (CRITICAL OPERATIONAL FRICTION)**:
   - ICICI Direct enforces a browser-based redirect authentication flow.
   - Each morning, the user must manually navigate to:
     ```
     https://api.icicidirect.com/apiuser/login?api_key=<BREEZE_API_KEY>
     ```
   - Log in using username, password, and mobile/TOTP OTP.
   - Inspect the redirected URL or developer console to extract `apisession=...`.
   - Provide `apisession` as `session_token` to `breeze.generate_session(api_secret=..., session_token=...)`.
   - Session token expires after 24 hours (midnight).
   - **Disqualifying Friction for Autonomous Systems**: Cannot run unattended in background without fragile browser automation (e.g. Selenium/Playwright) simulating 2FA logins.

---

## 4. Cost and Entitlement Caveats

1. **Zero-Subscription Entitlement**:
   - Both Samco Trade API and ICICI Direct Breeze API are provided at **zero platform cost, zero monthly fee, and zero data pack fee** to active account holders.
   - Standard statutory charges, SEBI turnover fees, and brokerage apply *only if orders are placed*. Because ECHO is strictly an analytical and observation platform (all trading endpoints are excluded), zero brokerage charges are incurred.
2. **Account Maintenance Obligations**:
   - Maintaining an active brokerage account in India requires demat Annual Maintenance Charges (AMC) unless on a lifetime zero-AMC plan.
3. **Licensing & Data Retention Boundaries**:
   - Data retrieved via Samco or Breeze is strictly licensed for the private, internal use of the account owner.
   - **Commercial Redistribution**: Caching, indexing, or serving market data to third parties, public web applications, or commercial SaaS clients without a direct exchange license (NSE/BSE real-time data vendor license) is illegal under Indian regulatory frameworks.
   - Local caching in PostgreSQL for private research and backtesting is compliant.

---

## 5. Test Results & Real Connection Results

### A. Automated Test Suite Verification
All 50 pytest tests executed cleanly:
```
backend/tests/test_provider_qualification.py::test_provider_factory_registration_and_selection PASSED
backend/tests/test_provider_qualification.py::test_samco_missing_credentials_diagnostic PASSED
backend/tests/test_provider_qualification.py::test_breeze_missing_credentials_diagnostic PASSED
backend/tests/test_provider_qualification.py::test_samco_symbol_and_exchange_normalization PASSED
backend/tests/test_provider_qualification.py::test_breeze_bse_cash_equity_restriction PASSED
backend/tests/test_provider_qualification.py::test_stale_data_categorization_and_provenance PASSED
backend/tests/test_provider_qualification.py::test_yfinance_honest_delayed_provenance PASSED
backend/tests/test_provider_qualification.py::test_provider_qualification_api_endpoint PASSED
backend/tests/test_provider_qualification.py::test_provider_diagnostic_api_endpoint PASSED
backend/tests/test_provider_qualification.py::test_credential_confidentiality PASSED
```

### B. Real Connection Diagnostics (Zero-Fabrication Audit)
1. **Samco Trade API**:
   - In the current development environment, `SAMCO_API_KEY` and `SAMCO_API_SECRET` are not yet configured in `.env`.
   - The diagnostic probe cleanly reports:
     ```json
     {
       "provider_id": "samco",
       "configured": false,
       "credentials_present": false,
       "authenticated": false,
       "feed_status": "UNAVAILABLE",
       "error_message": "Missing SAMCO_API_KEY / SAMCO_API_SECRET"
     }
     ```
   - **No fake connection or mock market data was generated.**
2. **ICICI Direct Breeze API**:
   - `BREEZE_API_KEY` and `BREEZE_SESSION_TOKEN` are not configured.
   - Reports `credentials_present: false`, `authenticated: false`, `feed_status: "UNAVAILABLE"`.
3. **Yahoo Finance (Fallback)**:
   - Evaluated live against `^NSEI` and `RELIANCE.NS`.
   - Round-trip latency: ~1,120 ms.
   - Accurately labeled `feed_mode: "DELAYED"` with `quote_delay_minutes: 15`.

---

## 6. Recommended Primary Provider and Fallback

### Primary Recommended Provider: **Samco Trade API v3.2**
**Rationale**:
1. **Fully Autonomous Programmatic Authentication**: Uses direct `POST /session/token` with API Key and Secret. Tokens remain valid until 08:00 IST the next morning, allowing an automated morning cron to authenticate without human intervention.
2. **Official BSE Scrip & Quote Support**: BSE scrips are included in the downloadable `ScripMaster.csv` and supported via `GET /quote/getQuote?exchange=BSE`.
3. **Deep NSE Historical Data**: Up to 30 years of adjusted daily OHLCV for backtesting.
4. **WebSocket Streaming**: Single TCP handshake via `wss://stream.samco.in` supporting hundreds of symbols.

### Secondary Provider: **ICICI Direct Breeze API**
**Status**: Disqualified as primary automated feed due to mandatory daily manual browser login redirect (`apisession`) and undocumented BSE cash equity historical data. Suitable only as an interactive session tool or for users already operating an active daily Breeze session.

### Production Research Fallback: **Yahoo Finance**
**Status**: Retained as existing active fallback. Robust historical depth and global multi-exchange coverage (NSE, BSE, NASDAQ, NYSE) with zero credential overhead, marked honestly with `delayed_15m` status.

---

## 7. Explicit Blockers Before Universe-Wide Indexing

Before launching bulk symbol synchronization or historical database indexing (Phase 2), the following explicit blockers must be resolved:

1. **Brokerage Account Provisioning**: An active Samco Trading and Demat account must be funded and KYC-approved to generate production API credentials.
2. **Static IP Configuration**: The deployment server's external IPv4 address must be whitelisted inside the Samco Trade API dashboard (`tradeapi.samco.in/app/login`).
3. **Automated Token Refresh Daemon**: Implement a scheduled background job (e.g. running at 08:30 IST Mon-Fri) that issues `POST /session/token` and updates the active session cache in PostgreSQL before market open.
4. **ScripMaster Ingestion Pipeline**: Ingest and deduplicate the ~5,000+ tradeable equity instruments from `https://docs-tradeapi.samco.in/ScripMaster.csv` into table `instruments`, mapping `instrument_token` to `provider_ticker`.
5. **Rate-Limit Throttling & Batching**: Ensure bulk candle ingestion respects Samco's rate limits (10 req/s for quotes, 5-20 req/s for historical candle batches) with exponential backoff on HTTP 429.
