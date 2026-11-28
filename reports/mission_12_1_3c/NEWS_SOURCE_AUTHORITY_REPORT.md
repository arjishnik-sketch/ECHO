# ECHO INTELLIGENCE — MISSION 12.1.3C
# NEWS SOURCE AUTHORITY & PROVENANCE INTEGRITY REPORT

**Document ID:** `CR-12-1-3C-009`  
**Classification:** Data Provenance & Source Reliability Enforcement  
**Component:** `backend/app/intelligence/news_engine.py`  
**Status:** FULLY CLOSED & VERIFIED

---

## 1. Executive Summary

In Mission 12.1.3B, callers could pass news items with caller-asserted `source_reliability` values (e.g. `0.99`), which the engine accepted and used in weighted sentiment fusion. Unrecognized sources could also default to arbitrary reliability ratings.

In Mission 12.1.3C, caller-injected `source_reliability` was completely decoupled and ignored. Reliability is resolved exclusively through the authoritative `SOURCE_QUALITY_REGISTRY` and recognized institutional aliases. Unknown sources receive `None` and are excluded from point-in-time scoring.

---

## 2. Implementation Architecture

Implemented in [news_engine.py](file:///D:/AI/Projects/ECHO/backend/app/intelligence/news_engine.py):

### 2.1 Authoritative Publisher Registry
`SOURCE_QUALITY_REGISTRY` maintains strict institutional reliability ratings:
- **Exchange Disclosures (0.95):** NSE Corporate Filings, BSE Filings, SEBI, RBI, Ministry of Petroleum & Natural Gas, Press Information Bureau (PIB).
- **Tier-1 Financial Media (0.90):** Reuters, Bloomberg.
- **Leading Institutional Press (0.85):** Press Trust of India (PTI), Mint / Livemint, The Economic Times, Business Standard.
- **Financial News Portals (0.80):** Financial Express, CNBC-TV18, Moneycontrol, The Hindu Business Line, NDTV Profit.

### 2.2 Complete Disregard of Caller-Supplied Reliability
```python
# Caller-injected "source_reliability" is completely ignored.
source_rel = resolve_source_reliability(item.get("source", ""))
```
Caller cannot inflate confidence or sentiment weighting by injecting custom reliability numbers.

### 2.3 Strict Exclusion of Unverified Sources
In `evaluate_news_evidence()`:
```python
if item.source_reliability is None:
    excluded_unknown_source += 1
    continue
```
Unrecognized publishers (e.g. blogs, unverified aggregators) receive `None` and are excluded from directional sentiment scoring.

---

## 3. Verification Evidence

- **Attack C33:** Caller-injected `source_reliability=0.99` on untrusted source completely overridden to `None` (PASSED).
- **Attack C34:** Unknown news sources excluded from sentiment scoring and counted in `excluded_unknown_source_count` (PASSED).
