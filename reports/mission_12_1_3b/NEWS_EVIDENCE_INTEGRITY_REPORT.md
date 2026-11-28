# ECHO INTELLIGENCE — MISSION 12.1.3B NEWS EVIDENCE INTEGRITY REPORT
## Zero Fabricated Reliability, Undated Exclusion & Explicit Credibility Metrics

**Repository:** `D:\AI\Projects\ECHO`  
**Component:** `backend/app/intelligence/news_engine.py`  
**Milestone:** Mission 12.1.3B  
**Date:** 2026-11-29  
**Status:** FULLY ENFORCED & AUDITED  

---

### 1. The Vulnerability

In previous implementations:
1. When external news items had an unknown source, `news_engine.py` applied an arbitrary fallback reliability score of `0.50`.
2. When an article lacked a publication timestamp, an arbitrary decay multiplier of `0.40` was assigned, effectively guessing an age and fabricating a historical time decay.
3. When potential impact was unspecified, the engine defaulted it to `"MEDIUM"`.
4. Overall evidence confidence was computed using heuristic count formulas (e.g. `min(0.95, 0.4 + 0.1 * n)`) without labeling what the metric represented.

---

### 2. Remediation Architecture

#### 2.1 Complete Removal of Fallback Source Reliability
In `backend/app/intelligence/news_engine.py`:
- Unknown sources are looked up in `SOURCE_QUALITY_REGISTRY`.
- If a source is unverified or unregistered, `source_rel = None`.
- In `evaluate_news_evidence()`:
  ```python
  if it.source_reliability is None:
      excluded_unknown_source_count += 1
      continue  # Excluded from weighted directional scoring
  ```
- Unverified sources cannot contribute to quantitative news scores.

#### 2.2 Strict Point-in-Time Quarantine of Undated Items
- Articles lacking valid ISO or UTC timestamps receive `is_pit_verified = False`.
- In historical evaluations with `as_of`, undated news cannot enter the historical window.
- In live evaluations:
  ```python
  if it.published_at is None:
      excluded_undated_count += 1
      continue  # Excluded from time-decayed scoring
  ```
- No arbitrary `0.40` decay factor is ever assigned. Undated news is quarantined and counted in `excluded_undated_count`.

#### 2.3 Strict Handling of Potential Impact
- Missing impact values remain `"UNKNOWN"`.
- Items with `"UNKNOWN"` impact are excluded from directional impact multiplication and tallied in `excluded_unknown_impact_count`.

#### 2.4 Explicitly Labeled Credibility & Provenance Metric
- Confidence is computed as a weighted coverage and source credibility ratio:
  ```python
  confidence = (valid_weight / total_weight) * avg_reliability
  ```
- Explicitly labeled in evidence details as:
  `"EVIDENCE_PROVENANCE_AND_SOURCE_CREDIBILITY": confidence`
- All excluded items are transparently recorded in `details`:
  - `excluded_unknown_source_count`
  - `excluded_undated_count`
  - `excluded_unknown_impact_count`

---

### 3. Adversarial Test Coverage

| Attack ID | Test Name | Attack Description | Result |
| :--- | :--- | :--- | :--- |
| **B24** | `test_b24_unknown_news_reliability_remains_unknown` | News from unregistered blog receives no fallback reliability | **VERIFIED (None)** |
| **B25** | `test_b25_undated_news_has_no_fabricated_decay` | Undated news excluded from time decay calculation | **VERIFIED (Excluded)** |
| **B26** | `test_b26_missing_news_impact_remains_unknown` | Missing impact receives "UNKNOWN" and excluded from directional weighting | **VERIFIED (Excluded)** |
