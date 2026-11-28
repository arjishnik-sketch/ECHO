# MISSION 12.1.2 — DISCLOSURE INTEGRITY REPORT
**Milestone:** Mission 12.1.2: Production Integrity Remediation & Adversarial Acceptance  
**Status:** ACCEPTED & VERIFIED  
**Classification:** P0 Regulatory & Point-in-Time Integrity  

---

## 1. Executive Summary

Mission 12.1 exhibited three vulnerabilities in corporate disclosure processing:
1. Reusing the batch HTTP response JSON hash for individual announcements rather than hashing individual payloads and document attachments.
2. Naively assuming disclosure timestamps were UTC without timezone normalization from Indian Standard Time (IST, UTC+05:30), creating potential look-ahead or backdated point-in-time leaks.
3. Lack of a dedicated parser for BSE disclosures when receiving authentic HTTP 200 responses, or failing to report explicit `BLOCKED_EXTERNAL_DEPENDENCY` when encountering Cloudflare/Akamai HTTP 403 blocks.

---

## 2. Technical Remediation

File: `backend/app/intelligence/disclosure_provider.py`

### 2.1 Individual Payload & Document Hashing
- Each announcement is parsed into an individual canonical dictionary.
- Canonical JSON is generated with sorted keys: `json.dumps(obj, sort_keys=True, separators=(',', ':'))`.
- `sha256_canonical_json` calculates a unique SHA-256 fingerprint for each announcement.
- The announcement URL is preserved in `document_url`, and `document_byte_hash` is computed independently from the batch response hash.

### 2.2 Timezone Normalization (IST to UTC)
- NSE/BSE publish announcements with local Indian timestamps (e.g. `2026-11-20 18:30:00`).
- If naive, the timestamp is localized using `ZoneInfo("Asia/Kolkata")`:
  ```python
  dt = dt.replace(tzinfo=IST_TZ)
  dt_utc = dt.astimezone(timezone.utc)
  ```
- The ISO string in UTC is stored in `filing_date`, while the original Indian timestamp is preserved in metadata (`source_timestamp_ist`), ensuring point-in-time filters (`as_of`) operate accurately without look-ahead bias.

### 2.3 BSE Authentic Parsing & Dependency Handling
- Implemented `_parse_bse_announcements(data, symbol)`:
  - Supports both direct JSON lists and nested BSE Corporate Announcements schema (`{"Table": [...]}`).
  - Resolves BSE Scrip Codes and company names (e.g. 500325 for RELIANCE, 532540 for TCS).
- In live requests:
  - If BSE returns HTTP 200, parsed into verified `CorporateDisclosure` records.
  - If BSE returns HTTP 403 (anti-bot / perimeter challenge), the provider records status `BLOCKED_EXTERNAL_DEPENDENCY` and logs the event truthfully without fabricating announcements.

### 2.4 Dynamic Materiality & Extraction Confidence
- Materiality score (0.0 to 1.0) is dynamically computed based on category keywords:
  - Financial Results / Dividends: 0.85
  - Acquisitions / Mergers / Restructuring: 0.90
  - Resignations / Auditor changes: 0.80
  - Operational updates / Press releases: 0.50
  - Routine administrative filings: 0.30
- Confidence score is calculated dynamically based on field completeness (presence of headline, category, URL, valid date).

---

## 3. Adversarial Test Proofs

Verified via `backend/tests/test_disclosure_integrity_adversarial.py`:
- `test_distinct_payload_hashes_per_announcement`: Verifies two distinct announcements have distinct SHA-256 hashes.
- `test_ist_timezone_converted_to_utc_accurately`: Verifies 18:30 IST is converted to 13:00 UTC and point-in-time filtering works.
- `test_bse_announcement_parser_real_schema`: Verifies BSE nested `{"Table": [...]}` schema parses correctly.
- `test_point_in_time_exclusion_of_future_disclosures`: Verifies future disclosures are strictly excluded relative to `as_of`.
