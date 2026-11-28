# MISSION 12.1.3A NEWS PROVENANCE REPORT
## Strict Publication Timestamps, Future Date Quarantine & Source Quality Registry

- **Repository Root:** `D:/AI/Projects/ECHO`
- **Component:** `backend/app/intelligence/news_engine.py`
- **File Under Test:** [`news_engine.py`](file:///D:/AI/Projects/ECHO/backend/app/intelligence/news_engine.py)
- **Status:** PASSED & INDEPENDENTLY VERIFIED

---

## 1. Architectural Implementation Overview

In previous versions, news articles with missing publication dates defaulted to using the evaluation cutoff (`cutoff_utc`), which caused undated articles to masquerade as breaking news and leaked into point-in-time replay simulations. Furthermore, missing source reliability defaulted to an arbitrary `0.80`.

In Mission 12.1.3A:
1. **Undated News Isolation:**
   - If an article has no publication date, `published_at` remains strictly `None` and `point_in_time_verified = False`.
   - In `get_news_for_instrument` and `evaluate_news_evidence`, when historical `as_of` is provided, all undated news items are excluded from scoring.
2. **Future Timestamp Quarantine:**
   - Articles with publication timestamps in the future ($t > \text{now} + 5\text{min}$) are quarantined (`published_at = None`, `point_in_time_verified = False`) rather than silently clamped to current time.
3. **Source Quality Registry:**
   - Established `SOURCE_QUALITY_REGISTRY` mapping institutional providers (BSE_FILINGS: 0.95, REUTERS: 0.90, BLOOMBERG: 0.90, MINT: 0.85, etc.).
   - Removed hardcoded `0.80` fallback. Unknown sources retain `source_reliability = None`.
4. **Heuristic vs Calibrated Confidence:**
   - Headline keyword counts are explicitly labeled in evidence details as `"confidence_type": "HEURISTIC_KEYWORD_ESTIMATE"` and `"calibrated_confidence": None`.

---

## 2. Categorized Verification Status

### Implemented
- `SOURCE_QUALITY_REGISTRY` mapping in `news_engine.py`.
- Strict future date quarantine logic.
- Total exclusion of undated items from historical `as_of` queries.
- Transparent reporting of heuristic confidence.

### Tested
- `test_news_engine_quarantines_future_timestamps`: PASSED
- `test_news_engine_undated_news_excluded_from_pit_scoring`: PASSED
- `test_news_engine_uses_source_quality_registry_and_rejects_hardcoded_fallback`: PASSED

### Independently Verified
- Tested via automated test runner in [`test_mission_12_1_3a_trust_boundary.py`](file:///D:/AI/Projects/ECHO/backend/tests/test_mission_12_1_3a_trust_boundary.py) (Group E). Raw evidence captured in [`MISSION_12_1_3A_ADVERSARIAL_RAW.txt`](file:///D:/AI/Projects/ECHO/evidence/MISSION_12_1_3A_ADVERSARIAL_RAW.txt).

### Blocked
- None.

### Deferred
- None.
