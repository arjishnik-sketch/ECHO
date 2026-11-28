# ECHO INTELLIGENCE — MISSION 12.1.3C
# FROZEN HOLDOUT DATASET INTEGRITY & VALIDATION REPORT

**Document ID:** `CR-12-1-3C-005`  
**Classification:** Quantitative Governance & Dataset Integrity  
**Component:** `backend/app/intelligence/experiment_ledger.py`  
**Status:** FULLY CLOSED & VERIFIED

---

## 1. Executive Summary

Mission 12.1.3B identified that holdout dataset records could contain duplicate observation timestamps, boolean ground-truth values masquerading as integers, empty feature dictionaries, or non-chronological sequences without detection. Furthermore, holdout dataset content hashes did not capture complete schema definitions.

In Mission 12.1.3C, `HoldoutDatasetRegistry` enforces deep immutability, canonical multi-field hashing, duplicate observation rejection, strict binary ground-truth validation (0 or 1, rejecting booleans), and usage exhaustion limits.

---

## 2. Ingestion & Integrity Invariants

Implemented in [experiment_ledger.py](file:///D:/AI/Projects/ECHO/backend/app/intelligence/experiment_ledger.py):

1. **Mandatory Ingestion Authorization:**
   `register_dataset()` requires `Permission.DATASET_INGESTION`.
2. **Duplicate Observation Rejection:**
   Every record must have a unique `(timestamp, symbol)` coordinate. Any duplicate timestamp within the dataset raises `ValueError`.
3. **Strict Binary Ground-Truth Validation:**
   `actual_outcome` must be `int` with value exactly `0` or `1`. Booleans (`isinstance(v, bool)`) are rejected because in Python `isinstance(True, int)` evaluates to True. Missing outcomes raise `ValueError`.
4. **Non-Empty Feature Dictionary Schema:**
   Each record must provide a valid non-empty `features` mapping. Empty dicts `{}` and missing features fail closed.
5. **Strict Chronological Sequence:**
   Observations must be strictly monotonically increasing by timestamp. Out-of-order records raise `ValueError("Chronological ordering violation")`.
6. **Canonical Multi-Field Hashing:**
   The dataset hash binds dataset ID, version, tier, universe, horizon, target definition, and canonical JSON records.
7. **Exhaustion Policies:**
   Protected acceptance holdouts (`FINAL_ACCEPTANCE_HOLDOUT`) enforce a hard budget of maximum evaluations (e.g. 2 runs), throwing `HoldoutExhaustedError` if exceeded to eliminate test-set overfitting.

---

## 3. Verification Evidence

- **Attack C18:** Holdout registration with duplicate observation timestamps rejected (PASSED).
- **Attack C19:** Holdout registration with boolean ground-truth labels (`True`/`False`) rejected (PASSED).
- **Attack C20:** Holdout registration with non-integer or out-of-range labels rejected (PASSED).
- **Attack C21:** Holdout registration with empty feature dictionaries rejected (PASSED).
- **Attack C22:** Holdout registration with non-chronological records rejected (PASSED).
- **Attack C23:** Holdout exhaustion policy triggers `HoldoutExhaustedError` on 3rd evaluation (PASSED).
