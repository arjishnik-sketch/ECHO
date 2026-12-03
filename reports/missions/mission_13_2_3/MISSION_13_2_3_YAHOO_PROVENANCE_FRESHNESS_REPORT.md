# MISSION 13.2.3 — YAHOO QUOTE PROVENANCE & FRESHNESS REPORT

**Source Files:**
- `backend/app/schemas/candle.py` (`QuoteData`)
- `backend/app/providers/yfinance_provider.py` (`YFinanceProvider.get_latest_quote`)
- `backend/app/api/v1/endpoints/market_data.py` (`assess_yahoo_quote_payload`, `validate_yahoo_quote_payload`, `get_providers_telemetry`, `get_batch_quotes`)
- `backend/tests/test_provider_telemetry_validation.py`

---

## 1. Defects Identified in Mission 13.2.2

1. `QuoteData.populate_provenance()` copied `timestamp` (often retrieval time) into `source_timestamp` whenever `source_timestamp` was `None`.
2. `YFinanceProvider.get_latest_quote()` fabricated `source_timestamp = recv_now - timedelta(minutes=15)` when reading `fast_info`, which carries no observation timestamp.
3. `validate_yahoo_quote_payload()` allowed empty `actual_sym`, did not validate `source_timestamp` format or future dates, and did not expose `UNVERIFIED` vs `STALE` freshness separately from payload validity.
4. `get_providers_telemetry()` computed `elapsed_yf` immediately after `prov.check_health()` before calling `prov.get_latest_quote()`.

## 2. Remediations Applied

1. **No Timestamp Fabrication:**
   - Removed retrieval-time-to-source-time copying in `QuoteData.populate_provenance()`.
   - Updated `YFinanceProvider.get_latest_quote()` so `fast_info` retrieval leaves `source_timestamp = None`, and `history()` fallback extracts the actual exchange bar timestamp from `df.index[-1]`.
   - Updated `get_batch_quotes()` to return `timestamp = None` instead of `datetime.now()` when `source_timestamp` is absent.
2. **Separated Assessment (`assess_yahoo_quote_payload`):**
   - Enforces non-empty matching instrument identity (`symbol`).
   - Enforces non-bool, finite, positive `price`.
   - Inspects ONLY `quote.source_timestamp` (ignores `timestamp` and `receive_timestamp`).
   - If `source_timestamp` is absent -> `payload_validity = "VALID"`, `freshness_status = "UNVERIFIED"`, `provenance_verified = False`, `observation_timestamp = None`.
   - If `source_timestamp` is malformed or future-dated (`> ref_now + 60s`) -> **REJECTED** (`is_valid = False`, `payload_validity = "INVALID"`, `freshness_status = "UNVERIFIED"`).
   - If `source_timestamp` is older than 5 days -> `payload_validity = "VALID"`, `freshness_status = "STALE"`, `provenance_verified = True`.
3. **Accurate Telemetry Latency:** `elapsed_yf` is now measured *after* `prov.get_latest_quote(test_sym, "NSE")` completes (or fails), capturing the actual quote retrieval cost.

## 3. Verification Results

- Unit tests (`test_provider_telemetry_validation.py`): Verified valid recent quote, rejections (None, <=0, NaN/Inf, wrong/empty symbol), absent `source_timestamp` (`freshness_status == "UNVERIFIED"`), malformed/integer/future timestamps rejected, stale timestamp (`payload_validity == "VALID"`, `freshness_status == "STALE"`), health-check-only failure handling, and latency measurement >= 30ms when `get_latest_quote` takes 35ms.
