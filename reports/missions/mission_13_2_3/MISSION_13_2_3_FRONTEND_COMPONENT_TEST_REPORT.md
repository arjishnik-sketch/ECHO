# MISSION 13.2.3 — FRONTEND COMPONENT TEST REPORT

**Component Suite:** `apps/web/tests/actual_components.test.tsx` (`npm --prefix apps/web run test:components`)  
**State-Machine Suite:** `apps/web/tests/freshness_state_machine.test.mjs` (`npm --prefix apps/web run test:state-machine`)  
**Environment:** Node Test Runner (`tsx` + `node:test`), JSDOM, `@testing-library/react`  

---

## 1. Independent Test Counts

| Test Suite | Script | File | Tests Executed | Passed | Failed |
| :--- | :--- | :--- | :---: | :---: | :---: |
| **Actual React Component Tests** | `npm --prefix apps/web run test:components` | `apps/web/tests/actual_components.test.tsx` | **7** | **7** | **0** |
| **Standalone State-Machine Tests** | `npm --prefix apps/web run test:state-machine` | `apps/web/tests/freshness_state_machine.test.mjs` | **6** | **6** | **0** |

The two suites are executed and reported completely separately; state-machine tests are never combined into component-test claims.

## 2. Actual Component Assertions Verified (7/7 Passed)

### MarketTickerRibbon (4 tests)
1. **Initial live quote rendering:** Mounts `<MarketTickerRibbon />` inside `ProviderContext.Provider`, intercepts `global.fetch`, and asserts rendered `^NSEI`, formatted price (`24,350.25`), and positive delta (`+125.50`).
2. **Interval cleanup verified via timer spy:** Spies on `globalThis.setInterval` and `globalThis.clearInterval`, asserts a `30000ms` interval ID is registered while mounted and NOT cleared before unmount, calls `unmount()`, and asserts `clearInterval` is invoked with that exact timer ID.
3. **Failed refresh retains quote AND renders visible STALE badge:** Captures the `30000ms` scheduled polling callback via timer spy; waits for initial load (`24,350.25`, no STALE badge), invokes the scheduled refresh callback when `fetch` rejects with a network timeout, and asserts BOTH `24,350.25` remains visible AND `STALE QUOTES (RETRYING)` renders in the DOM; then triggers a recovery refresh (`24,410.00`) and confirms `STALE QUOTES` clears.
4. **In-flight request resolution after unmount:** Starts a second refresh whose `fetch` promise remains pending, calls `unmount()` while in-flight, resolves the deferred `fetch` with new payload (`99999.99`), waits asynchronously, and asserts `container.innerHTML === ""` and zero `console.error` diagnostics.

### MarketRegimeWidget (2 tests)
5. Renders empirical classification (`LOW VOLATILITY BULLISH`), `india_vix` (`13.85`), and `vix_observation_date` (`2024-01-15`).
6. Renders neutral fallback classification when upstream regime values are `UNAVAILABLE`.

### WatchlistPanel (1 test)
7. Fetches instrument universe (`RELIANCE`) and batch quotes (`2,950.00`, `+35.50%`) and renders them inside the component DOM.

## 3. Standalone State-Machine Assertions (6/6 Passed)
Verified separately via `test:state-machine` in `freshness_state_machine.test.mjs` covering state-machine transitions, stale timestamp retention, timer cancellation, concurrency locking, neutral fallback, and recovery cycle.
