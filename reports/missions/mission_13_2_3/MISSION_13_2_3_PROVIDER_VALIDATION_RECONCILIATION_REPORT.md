# MISSION 13.2.3 — PROVIDER VALIDATION RECONCILIATION REPORT

**Harness Script:** `backend/scripts/test_market_data_providers.py`  
**Raw Summary JSON:** `reports/missions/mission_13_2_3/raw_provider_logs/PROVIDER_TEST_SUMMARY.json`  
**Report Table:** `reports/missions/mission_13_2_3/raw_provider_logs/PROVIDER_REPORT_TABLE.md`  
**Deterministic Unit Suite:** `backend/tests/test_provider_report_semantics.py` (2/2 passed)  

---

## 1. Separated Evaluation Dimensions

Every harness record independently evaluates and stores:
1. `test_execution_passed` — Did the test case assertion succeed (including expected HTTP 401 error-handling checks)?
2. `market_data_payload_validated` — Did a market-data request return a complete, validated financial payload? (`False` for all `error_handling` tests).
3. `authentication_successful` — Explicit boolean (`None` for public/non-auth providers, `False` for `DEMO_ONLY`, `AUTH_REQUIRED`, and `BLOCKED`).
4. `provider_reachable` — Network/library transport reachability.
5. `freshness_verified` — `True` only when backed by a parsed source observation timestamp (`False` for Yahoo `fast_info` quotes where `freshness_status = "UNVERIFIED"`).
6. `provenance_verified` — Independently verified source observation provenance.
7. `blocked_by_upstream_controls` — `True` when upstream anti-bot controls return an HTML challenge instead of market data (Stooq).

## 2. Reconciled Live Provider Run Summary

| Provider | Total Tests | Passed | Failed | Blocked (Subset of Failed) | Valid Market-Data Payloads | Invalid/Incomplete Payloads | Expected Auth/Error Cases | Primary Auth State | Data Validation Rate (Market-Data Only) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- | :---: |
| **Yahoo Finance** | 24 | 24 | 0 | 0 | 24 | 0 | 0 | `NOT_APPLICABLE` | 24/24 (100.0%) |
| **TejHQ** | 5 | 5 | 0 | 0 | 5 | 0 | 0 | `NOT_APPLICABLE (PUBLIC_API)` | 5/5 (100.0%) |
| **NSE Official Archives** | 1 | 1 | 0 | 0 | 1 | 0 | 0 | `NOT_APPLICABLE (PUBLIC_ARCHIVE)` | 1/1 (100.0%) |
| **Twelve Data** | 3 | 3 | 0 | 0 | 2 | 0 | 1 | `DEMO_ONLY` | 2/2 (100.0%) |
| **Finnhub** | 1 | 0 | 1 | 0 | 0 | 1 | 0 | `AUTH_REQUIRED` | 0/1 (0.0%) |
| **Stooq** | 1 | 0 | 1 | 1 | 0 | 1 | 0 | `BLOCKED (ANTI_BOT_GATED)` | 0/1 (0.0%) |
| **RECONCILED TOTAL** | **35** | **33** | **2** | **1** | **32** | **2** | **1** | **Separated Dimensions** | **32/34 (94.1%)** |

### Mathematical Reconciliation Invariants Verified
- `Total Tests (35) == Passed (33) + Failed (2)`
- `Blocked (1) <= Failed (2)` (Stooq anti-bot HTML challenge is a strict subset of failed tests)
- `Total Tests (35) == Valid Market-Data Payloads (32) + Invalid/Incomplete Payloads (2) + Expected Auth/Error Cases (1)`
- `Market-Data Validation Rate == 32 / (32 + 2) = 94.1%` (Twelve Data expected HTTP 401 error-handling case is counted in `Expected Auth/Error Cases = 1`, NOT in `Valid Market-Data Payloads` -> Twelve Data rate is `2/2`, never inflated to `3/3`).
