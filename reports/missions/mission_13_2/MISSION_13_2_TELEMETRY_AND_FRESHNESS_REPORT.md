# ECHO INTELLIGENCE — MISSION 13.2 TELEMETRY & FRESHNESS REPORT
## Operational Telemetry Decomposition & Frontend Freshness Architecture

**Project:** ECHO Intelligence  
**Scope:** Backend Provider Telemetry & Frontend Workstation Freshness  
**Standard:** Orthogonal Operational Dimensions | Explicit Stale State Handling | Zero False Live Claims  

---

## 1. TELEMETRY DECOMPOSITION

In previous iterations, provider telemetry reduced complex operational reality to a single binary status badge (`CONNECTED` vs `DISCONNECTED`), obscuring critical nuances such as rate limits, missing credentials, demo restrictions, and redistributive licensing.

Mission 13.2 decomposes provider telemetry into seven orthogonal dimensions:

```json
{
  "provider": "Twelve Data",
  "configuration_status": "CONFIGURED",
  "authentication_status": "DEMO_ONLY",
  "reachability_status": "REACHABLE",
  "payload_validity": "VALID_SCHEMA",
  "data_availability": "DEMO_RESTRICTED",
  "licensing_status": "UNVERIFIED",
  "market_session_date": "2026-11-27",
  "round_trip_latency_ms": 218.4,
  "notes": "Free tier API key active. Rate limited to 8 calls/minute."
}
```

### 1.1 Orthogonal Dimensions Defined
1. **`configuration_status`:** Indicates whether API keys, endpoints, or base configurations are present in the environment (`CONFIGURED` vs `MISSING_CONFIGURATION`).
2. **`authentication_status`:** Distinguishes between validated credentials (`AUTHENTICATED`), missing/unauthorized credentials (`AUTH_REQUIRED`), free tier constraints (`DEMO_ONLY`), and public libraries (`NOT_APPLICABLE`).
3. **`reachability_status`:** Measures low-level network connectivity (`REACHABLE` vs `UNREACHABLE`).
4. **`payload_validity`:** Validates incoming payload JSON/CSV schema against strict structural contracts (`VALID_SCHEMA` vs `INVALID_SCHEMA`).
5. **`data_availability`:** Classifies current market depth and coverage (`HISTORICAL_AVAILABLE`, `LIVE_AVAILABLE`, `DELAYED_AVAILABLE`, `DEMO_RESTRICTED`).
6. **`licensing_status`:** Reports legal redistribution status (`LICENSED`, `PUBLIC_DOMAIN`, or `UNVERIFIED`).
7. **`market_session_date`:** The genuine exchange trading date of the returned data, ensuring previous-session data is never labeled as today's live session.

---

## 2. PROVIDER OPERATIONAL PROFILES

### 2.1 Samco Trade API
- **Configuration:** Keys may be defined in environment.
- **Authentication Reality:** Samco requires daily session generation via client code, password, and TOTP. If session generation is not executed or verified, it is reported as `AUTH_REQUIRED` or `CONFIGURED_NOT_VERIFIED`. It is never falsely presented as `READY_ON_DEMAND`.

### 2.2 Twelve Data
- **Authentication Reality:** Free demo keys are subject to 8 calls/minute and 800 calls/day. Reported as `DEMO_ONLY`. Downstream components display demo constraints rather than full institutional connectivity.

### 2.3 Yahoo Finance
- **Operational Reality:** Reported as `NOT_APPLICABLE (LIBRARY_CALL)`. Freshness is classified as `DELAYED_15M` during trading sessions.

---

## 3. FRONTEND FRESHNESS & CONCURRENCY CONTROLS

To prevent false claims of real-time market connectivity, frontend components implement explicit staleness tracking and concurrency locks:

### 3.1 Overlapping Request Prevention (`isFetchingRef`)
In `MarketTickerRibbon.tsx` and `WatchlistPanel.tsx`, rapid filter changes or short polling intervals could queue multiple concurrent network requests, leading to out-of-order state updates. An `isFetchingRef` lock guards all polling loops:
```typescript
if (isFetchingRef.current) return;
isFetchingRef.current = true;
try {
  // execute fetch
} finally {
  isFetchingRef.current = false;
}
```

### 3.2 Explicit Stale State Exposure
When network requests fail during background polling:
- Previous valid data is retained for user visibility rather than blanking the screen.
- The UI transitions to an explicit stale state:
  - An amber badge displays `STALE QUOTES (RETRYING...)`.
  - The exact timestamp of the last successful quote is rendered: `[lastUpdated.toLocaleTimeString()]`.
  - No false claim of active live streaming is maintained.

### 3.3 Timer Cleanup on Unmount
All interval timers (`setInterval`) cleanly unregister when components unmount, eliminating memory leaks and orphaned background network activity.
