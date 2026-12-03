# MISSION 13.2.3 — RESIDUAL RISK REPORT

**Project:** ECHO Intelligence  
**Mission:** 13.2.3  
**Date:** 2026-12-03  

---

## 1. Remaining Upstream Constraints & Operational Boundaries

1. **Finnhub Authentication (`AUTH_REQUIRED`):**
   - Unauthenticated requests to Finnhub return HTTP 401 (`0/1` valid payloads).
   - ECHO requires a valid user-configured `FINNHUB_API_KEY` before Finnhub can supply quotes; no fallback fabrication occurs.
2. **Stooq Anti-Bot Controls (`BLOCKED (ANTI_BOT_GATED)`):**
   - Stooq endpoints return an HTML JavaScript/anti-bot verification page rather than CSV (`0/1` valid payloads, `blocked_tests = 1`).
   - ECHO never attempts to bypass anti-bot controls and continues rejecting non-CSV HTML responses.
3. **Twelve Data Free Tier (`DEMO_ONLY`):**
   - Live Twelve Data validation uses the public `demo` key restricted to sample tickers (e.g., `AAPL`) and 8 req/min rate limits; production use requires an authenticated user API key and exchange licensing review.
4. **Yahoo Finance `fast_info` Provenance:**
   - Yahoo `fast_info` does not include an exchange observation timestamp. ECHO now leaves `source_timestamp = None` and classifies quote freshness as `UNVERIFIED` rather than fabricating a timestamp from retrieval time. Users requiring verified timestamped quotes should inspect historical bars (`history`) or authenticated broker feeds (`Samco`/`Breeze`).
5. **Licensing Verification:**
   - Provider licensing stances remain explicitly labeled `UNVERIFIED` unless supported by signed enterprise redistribution documentation.

## 2. Test Coverage & Non-Blocking Warnings
- All 386 backend tests and 13 frontend tests (7 component + 6 state-machine) pass cleanly without skipped or weakened assertions.
- Backend pytest emits 54 pre-existing deprecation/numpy runtime warnings (`PydanticDeprecatedSince20`, `PytestUnknownMarkWarning`, `RuntimeWarning` in empty-slice test fixtures) unrelated to Mission 13.2.3 changes.
