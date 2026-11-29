# MISSION 13.2.2 — MARKET REGIME & VIX FRESHNESS REPORT

**Target Endpoint:** `GET /api/v1/market-data/regime`  
**Source Files:** `backend/app/api/v1/endpoints/market_data.py`, `apps/web/lib/api.ts`, `apps/web/components/terminal/MarketRegimeWidget.tsx`  
**Test Suites:** `backend/tests/test_market_regime_and_vix_freshness.py` (6 tests), `backend/tests/test_mission_13_1_endpoints.py` (8 tests)  

---

## 1. Remediation of VIX Observation Freshness

Previously, India VIX was queried primarily via `fast_info`, which did not provide an identifiable observation date. Consequently, VIX freshness was either assumed fresh or inferred from NIFTY's observation date.

Under Mission 13.2.2:
1. **Independent Historical Query:** `t_vix.history(period="5d")` is invoked first. If bars exist, the latest bar's date is extracted as `vix_obs_date` and its closing value as `vix_val`.
2. **Freshness Classification:**
   - Age $\le 1$ calendar day: `vix_freshness_status = "CURRENT_SESSION"`
   - Age $2 \le \text{age} \le 5$ calendar days: `vix_freshness_status = "WEEKEND_OR_MARKET_HOLIDAY"`
   - Age $> 5$ calendar days: `vix_freshness_status = "STALE_DATA ({age}d age exceeds 5d threshold)"`
3. **Graceful Fallback:** If historical bars are unavailable but `fast_info.last_price` exists, it is marked with:
   - `vix_observation_date = null`
   - `vix_freshness_status = "UNVERIFIED_OBSERVATION_DATE"`
   - `vix_calculation_status = "FAST_INFO_UNVERIFIED_DATE"`
4. **Invalid Rejection:** Non-positive or non-finite VIX values are rejected and set to `null` with `vix_feed_status = "UNAVAILABLE"`.

## 2. API Contract Schema Updates

The `MarketRegimeResponse` schema now exposes independent telemetry for both underlying assets:
- `vix_observation_date`: ISO date string or null.
- `vix_freshness_status`: Independent freshness classification.
- `vix_calculation_status`: `AUTHENTICATED_HISTORICAL_FEED`, `FAST_INFO_UNVERIFIED_DATE`, `DATA_INVALID`, or `FETCH_FAILED`.
- `nifty_observation_date`: ISO date string of latest NIFTY close.
- `nifty_freshness_status`: Independent freshness classification.
- `nifty_calculation_status`: Calculation methodology status.

## 3. Elimination of Uncontrolled Randomness

Test fixtures previously utilized `np.random.normal(0, 10, 30)` to simulate market noise, introducing non-deterministic variances in SMA and volatility calculations. This has been replaced with a strictly deterministic sinusoidal progression:
$$P_t = 20000.0 + \frac{2000 \cdot t}{30} + 10.0 \cdot \sin\left(\frac{\pi \cdot t}{30}\right)$$
This guarantees identical SMA geometry and volatility bounds on every run.

## 4. Test Matrix Verification

The 6 required scenarios were implemented and verified in `backend/tests/test_market_regime_and_vix_freshness.py`:
1. `test_regime_fresh_nifty_and_fresh_vix`: Both assets current; empirical regime calculated.
2. `test_regime_fresh_nifty_and_stale_vix`: NIFTY fresh, VIX > 5d age marked `STALE_DATA`.
3. `test_regime_stale_nifty_and_fresh_vix`: NIFTY > 5d age marked `STALE_DATA`, VIX fresh.
4. `test_regime_missing_nifty`: Missing NIFTY history returns `UNAVAILABLE` and `INSUFFICIENT_OBSERVATIONS`.
5. `test_regime_missing_vix`: Missing VIX returns `null` VIX, `UNAVAILABLE` VIX status, while NIFTY calculates empirical volatility.
6. `test_regime_invalid_vix_value`: Negative VIX is rejected (`vix_val = null`, status `UNAVAILABLE`).
