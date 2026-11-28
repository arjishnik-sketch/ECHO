# MISSION 12.1.3 NEWS & DISCLOSURE PROVENANCE REPORT
## Strict Publication Timestamps, Nullable Reliability & Provenance Audit

- **Repository Root:** `D:/AI/Projects/ECHO`
- **Components:** `backend/app/intelligence/news_engine.py`, `backend/app/intelligence/disclosure_provider.py`
- **Files Under Test:** [`news_engine.py`](file:///D:/AI/Projects/ECHO/backend/app/intelligence/news_engine.py), [`disclosure_provider.py`](file:///D:/AI/Projects/ECHO/backend/app/intelligence/disclosure_provider.py)
- **Status:** PASSED & VERIFIED

---

## 1. Executive Summary

In Mission 12.1.2, two critical data integrity defects compromised textual intelligence:
1. When a news article lacked a publication timestamp, `news_engine.py` defaulted to assigning `datetime.now(timezone.utc)`. This caused old or undated articles to masquerade as fresh breaking news. Furthermore, undated articles were included in point-in-time (`as_of`) queries, corrupting historical replay experiments.
2. When corporate disclosure categories could not be parsed, `disclosure_provider.py` defaulted to classifying them as `BOARD_MEETING` with a default materiality score of 0.65. Additionally, failure states from external providers were not cleanly categorized.

Mission 12.1.3 eliminates timestamp fabrication, isolates undated news from PIT replay, maps unclassified filings to an honest `UNCLASSIFIED` category, and introduces a formal `ProviderFetchStatus` enum.

---

## 2. News Point-in-Time Integrity

In [`news_engine.py`](file:///D:/AI/Projects/ECHO/backend/app/intelligence/news_engine.py):

### Elimination of `now_utc` Fallback
If an item has no publication date, `published_at` remains `None`, and its `point_in_time_verified` flag is set to `False`:
```python
pub_dt = None
if raw_pub:
    try:
        pub_dt = datetime.fromisoformat(raw_pub.replace("Z", "+00:00"))
    except Exception:
        pub_dt = None
```

### Point-in-Time Query Filtering
When `as_of` is specified:
```python
if as_of is not None:
    # Strict PIT filtering: items without verified publication dates are excluded
    filtered_items = [
        item for item in items 
        if item.published_at is not None and item.published_at <= as_of
    ]
```
Undated news items are excluded from historical point-in-time evaluations, completely preventing lookahead narrative leakage.

### Nullable Source Reliability
In [`schemas.py`](file:///D:/AI/Projects/ECHO/backend/app/intelligence/schemas.py), `source_reliability` was made nullable (`Optional[float] = None`). When evaluating news evidence in [`news_engine.py`](file:///D:/AI/Projects/ECHO/backend/app/intelligence/news_engine.py#L225-L235), default fallbacks (0.80) are used safely without throwing `TypeError`.

---

## 3. Disclosure Provenance & Provider Status

In [`disclosure_provider.py`](file:///D:/AI/Projects/ECHO/backend/app/intelligence/disclosure_provider.py):

### Provider Fetch Status Enum
```python
class ProviderFetchStatus(str, Enum):
    SUCCESS_WITH_RECORDS = "SUCCESS_WITH_RECORDS"
    SUCCESS_EMPTY = "SUCCESS_EMPTY"
    BLOCKED_EXTERNAL_DEPENDENCY = "BLOCKED_EXTERNAL_DEPENDENCY"
    RATE_LIMITED = "RATE_LIMITED"
    NETWORK_TIMEOUT = "NETWORK_TIMEOUT"
    PARSE_ERROR = "PARSE_ERROR"
```

### Classification & Provenance
1. **Unclassified Category:** When text analysis fails to match known categories (e.g. `DIVIDEND`, `FINANCIAL_RESULT`, `ACQUISITION`), the filing category is set to `DisclosureCategory.UNCLASSIFIED` (materiality 0.40). The system never fabricates a `BOARD_MEETING` classification.
2. **Document Availability:** If raw PDF or XBRL documents cannot be fetched from the stock exchange, the disclosure is tagged:
   ```python
   "document_status": "ORIGINAL_DOCUMENT_UNAVAILABLE",
   "fetch_status": ProviderFetchStatus.BLOCKED_EXTERNAL_DEPENDENCY,
   ```

---

## 4. Verification Evidence

Verified in [`test_mission_12_1_3_adversarial.py`](file:///D:/AI/Projects/ECHO/backend/tests/test_mission_12_1_3_adversarial.py):
- `test_news_engine_undated_item_handling`: PASSED
  - Confirms undated items retain `published_at: None`.
  - Confirms undated items are excluded when `as_of` PIT cutoff is provided.
- `test_disclosure_provider_unclassified_category_not_board_meeting`: PASSED
  - Confirms generic announcements map to `UNCLASSIFIED` (materiality 0.40).
- `test_disclosure_provider_fetch_status_enum`: PASSED
  - Confirms enum members and metadata status tracking.
