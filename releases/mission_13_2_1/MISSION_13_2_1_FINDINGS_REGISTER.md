# ECHO INTELLIGENCE — MISSION 13.2.1 FINDINGS REGISTER

**Mission:** Mission 13.2.1 — Provider Validation Correction, Telemetry Truthfulness & Evidence Closure  
**Status:** ALL FINDINGS RESOLVED & INDEPENDENTLY VERIFIED

---

### Finding 1: Fabricated Provider Validation Metadata
- **Severity:** P0 (Truthfulness & Integrity)
- **Defect:** `test_market_data_providers.py` previously recorded synthetic `http_status=200`, `content_type="application/json"`, and simulated byte lengths for Python in-process library calls (`yfinance.Ticker.fast_info`). Furthermore, unapplicable validation dimensions were recorded as `valid=True`, artificially inflating pass counts.
- **Remediation:** Refactored result logging schema to explicitly differentiate between *applicability* and *validity*. In-process library calls record `transport_type="IN_PROCESS_LIBRARY"`, `http_status="NOT_APPLICABLE (LIBRARY_CALL)"`, `http_status_valid=None`, `response_size_bytes=None`. An overall test is marked `passed=True` only when all *applicable* dimensions are valid.

### Finding 2: Incomplete Row-by-Row Dataset Validation
- **Severity:** P0 (Quantitative Integrity)
- **Defect:** TejHQ and NSE Bhavcopy validation previously sampled rows or assumed structural validity without examining every data point, risking silent row corruption.
- **Remediation:** 
  1. TejHQ endpoint testing validates all rows in returned payloads (checking timestamp monotonicity, non-empty symbols, finite positive prices, and recording `malformed_row_count`).
  2. NSE Bhavcopy zip testing downloads official zip archive, checks zip file integrity, extracts expected CSV member (`cm...bhav.csv`), verifies zip CRC32, parses all 2,683 rows, enforces column completeness, valid series, finite positive prices, and invariants ($L \le O \le H$, $L \le C \le H$).

### Finding 3: Inaccurate Twelve Data Test Accounting & Classification
- **Severity:** P1 (Provider Accounting)
- **Defect:** Twelve Data tests were counted generically without mapping to distinct documented API endpoints, and demo API key usage was conflated with production authentication.
- **Remediation:** Harness tests 3 distinct documented endpoints:
  - Endpoint 1: `/time_series` daily candles (tested with allowed demo asset `AAPL`).
  - Endpoint 2: `/quote` real-time/delayed quote (tested with `AAPL`).
  - Endpoint 3: `/quote` on Indian equity `RELIANCE:NSE`, verifying honest rejection under demo tier limits with documented HTTP 401 error schema.
  - Telemetry clearly records Twelve Data authentication state as `DEMO_ONLY`.

### Finding 4: Static Stooq Anti-Bot Assumption
- **Severity:** P1 (Provider Truthfulness)
- **Defect:** Stooq was statically assumed to fail due to anti-bot challenges without dynamically inspecting the payload.
- **Remediation:** Dynamic inspection now checks payload content type and body: if a valid CSV is received, it validates header and rows; if an HTML challenge is received (e.g. anti-bot/Cloudflare challenge), it accurately logs `BLOCKED (ANTI_BOT_GATED)` with `transport_reachable=True`, `content_type_valid=False`.

### Finding 5: Telemetry Overstatement (Samco & Commercial Licensing)
- **Severity:** P1 (Telemetry Truthfulness)
- **Defect:** Samco was reported as reachable/available without active TOTP credentials. Providers with restrictive or non-commercial terms were marked as verified.
- **Remediation:** Samco endpoint telemetry updated to `configuration_status: "CONFIGURED_NOT_VERIFIED"`, `reachability_status: "NOT_CHECKED"`, `data_availability: "UNAVAILABLE"` with notes explaining missing session credentials. Licensing across unverified providers updated to `UNVERIFIED`.

### Finding 6: Market Regime Geometric & Staleness Indicators
- **Severity:** P0 (Quantitative Correctness)
- **Defect:** Market regime lacked explicit SMA10 vs SMA20 directional trend geometry, coupled VIX validity to NIFTY, and lacked staleness thresholds.
- **Remediation:** Added `directional_trend` (`BULLISH_EXPANSION`, `BEARISH_CONTRACTION`, `SIDEWAYS_CONSOLIDATION`), `sma_10`, `sma_20`, independent India VIX query (`india_vix`, `vix_feed_status`, `vix_calculation_status`), staleness detection with 5-day age threshold (`is_stale`, `freshness_status`).

### Finding 7: VaR Observation Accounting & Boundary Enforcement
- **Severity:** P0 (Quantitative Correctness)
- **Defect:** VaR dropped missing observations silently without pre-drop tracking and lacked support for exact calendar vs trading-session boundaries.
- **Remediation:** Added `missing_observation_count` before dropping NaNs, returns `calendar_start_date` and `calendar_end_date`, anchors historical simulation lookback to latest observation in series, and supports explicit `lookback_trading_sessions`.

### Finding 8: Network-Dependent Endpoint Tests
- **Severity:** P1 (Test Isolation)
- **Defect:** `backend/tests/test_mission_13_1_endpoints.py` attempted live network calls, making regression runs brittle and non-deterministic.
- **Remediation:** Refactored endpoint tests to use offline unittest mocks for providers and yfinance, moving live calls to smoke tests. Tests run 100% offline in <0.3s.

### Finding 9: Missing Frontend Freshness State-Machine Tests
- **Severity:** P1 (Frontend Reliability)
- **Defect:** Freshness state-machine behavior was untested for failed refreshes, timestamp retention, unmount cleanup, and concurrency locks.
- **Remediation:** Authored comprehensive frontend test suite in `apps/web/tests/freshness_state_machine.test.mjs` verifying all 6 state-machine transitions, executed with Node test runner.
