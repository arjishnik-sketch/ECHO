# MISSION 13.2.3 — NSE BHAVCOPY VALIDATION REPORT

**Source Files:**
- `backend/app/api/v1/endpoints/market_data.py` (`validate_nse_bhavcopy_archive`, `get_providers_telemetry`)
- `backend/scripts/test_market_data_providers.py` (`test_nse_official_bhavcopy`)
- `backend/tests/test_provider_telemetry_validation.py`

---

## 1. Defects Identified in Mission 13.2.2

1. `required_cols` excluded `TOTTRDQTY` and `TIMESTAMP`.
2. `clean_row.get("TOTTRDQTY", 0)` silently turned missing volume into `0`.
3. `TIMESTAMP` was only parsed on the first valid row (`if ts_col and session_date is None:`), silently swallowing parse errors and allowing empty or inconsistent dates across rows.
4. Telemetry caller substituted `nse_session_date = session_date or "2024-01-01"`, creating a hardcoded date fallback if parsing failed.

## 2. Remediations Applied

1. **Strict 8-Column Header Requirement:** Enforces `{"SYMBOL", "SERIES", "OPEN", "HIGH", "LOW", "CLOSE", "TOTTRDQTY", "TIMESTAMP"}`.
2. **Every-Row Validation:**
   - Rejects empty/missing `SYMBOL`, `SERIES`, `TOTTRDQTY`, or `TIMESTAMP` (never substitutes `0` for volume).
   - Validates finite positive OHLC, OHLC invariants, and non-negative finite `TOTTRDQTY`.
   - Parses every row's exact `TIMESTAMP` string via `datetime.strptime(ts_col, "%d-%b-%Y")` without truncation.
3. **Single-Session Consistency:** Tracks `seen_session_dates` across all rows; if more than one distinct date is present, marks the archive invalid with `session_date = None`.
4. **No Hardcoded Session Date Fallback:** Removed `or "2024-01-01"` from `get_providers_telemetry()`.
5. **ZIP vs Data Separation:** Preserves magic-byte and CRC32 checks (`zf.testzip()`) while ensuring a CRC-valid ZIP containing missing/malformed market data fails validation (`is_valid = False`).

## 3. Verification Results

- Unit tests (`test_provider_telemetry_validation.py`): Valid 3-row archive (`2024-01-01`), missing `TOTTRDQTY` header/value, missing `TIMESTAMP` header/value, malformed timestamp, trailing timestamp garbage, mixed session dates, late malformed row, corrupted ZIP, OHLC breach, and telemetry non-fallback behavior all verified passing.
- Live NSE Archives (`nse_official_reports_validation.log`): Downloaded 82,251 bytes (`cm01JAN2024bhav.csv`), verified 2,683 rows row-by-row with CRC=True, invalid=0, single consistent session date `2024-01-01`.
