# ECHO INTELLIGENCE — MISSION 12.1.3B FX PROVENANCE REPORT
## Strict As-Of Temporal Integrity, Timezone Invariants & Authoritative Rate Registry

**Repository:** `D:\AI\Projects\ECHO`  
**Component:** `backend/app/intelligence/fundamental_provider.py`  
**Milestone:** Mission 12.1.3B  
**Date:** 2026-11-29  
**Status:** FULLY ENFORCED & AUDITED  

---

### 1. The Vulnerability

In previous implementations of currency normalization in `fundamental_provider.py`:
1. `normalize_financial_amount` accepted naive timestamps and silently assigned UTC to them via `.replace(tzinfo=timezone.utc)` without validating caller timezone intent.
2. Any arbitrary non-empty string was accepted as `fx_source`, allowing unverified or fabricated FX feeds.
3. Currency conversion did not cross-check the statement's historical `as_of` date against the FX rate timestamp, permitting future FX rates to contaminate historical financial metrics (Lookahead Bias).
4. No maximum staleness window was enforced, allowing decades-old FX rates to convert modern financial statements.

---

### 2. Remediation Architecture

#### 2.1 Authoritative FX Source Registry
Currency conversions require an FX source registered in `FX_SOURCE_REGISTRY`:
```python
FX_SOURCE_REGISTRY = {
    "RBI_REF", "RBI_REFERENCE", "RBI_OFFICIAL",
    "FED_H10", "ECB_REF", "BLOOMBERG_FIXING",
    "REUTERS_WM", "DIRECT_DOMESTIC_INR",
    "NSE_HISTORICAL_FX", "BSE_HISTORICAL_FX"
}
```
If `fx_source` is not in this registry, conversion fails closed:
- Returns `None`
- `conversion_status = "CONVERSION_FAILED_UNREGISTERED_SOURCE"`

#### 2.2 Rejection of Naive Timestamps
Any timestamp passed to `normalize_financial_amount` must be timezone-aware:
```python
if fx_timestamp.tzinfo is None:
    return None, {
        "status": "CONVERSION_FAILED_NAIVE_TIMESTAMP",
        "error": "FX rate timestamp must be timezone-aware UTC."
    }
```
Silent timezone assignment is prohibited.

#### 2.3 Historical As-Of Temporal Integrity & Staleness Window
The conversion method takes an optional `as_of: Optional[datetime]` parameter:
1. **No Lookahead:** If `fx_timestamp > as_of`:
   - Returns `None`
   - `conversion_status = "CONVERSION_FAILED_AS_OF_VIOLATION"`
2. **Staleness Policy:** The FX rate timestamp must not be older than 7 calendar days before `as_of`:
   ```python
   if (as_of - fx_timestamp).total_seconds() > (7 * 86400):
       return None, {
           "status": "CONVERSION_FAILED_STALE_FX",
           "error": "FX rate exceeds 7-day maximum staleness threshold."
       }
   ```
This guarantees that all normalized financial metrics are mathematically and historically point-in-time sound.

---

### 3. Adversarial Test Coverage

| Attack ID | Test Name | Attack Description | Result |
| :--- | :--- | :--- | :--- |
| **B27** | `test_b27_naive_fx_timestamp_rejected` | Naive datetime passed to `normalize_financial_amount` | **BLOCKED (CONVERSION_FAILED_NAIVE_TIMESTAMP)** |
| **B28** | `test_b28_arbitrary_fx_source_rejected` | Arbitrary source string (`UNVERIFIED_BLOG_FX`) passed | **BLOCKED (CONVERSION_FAILED_UNREGISTERED_SOURCE)** |
| **B29** | `test_b29_historical_fx_as_of_violation_rejected` | FX rate timestamp newer than statement `as_of` date | **BLOCKED (CONVERSION_FAILED_AS_OF_VIOLATION)** |
