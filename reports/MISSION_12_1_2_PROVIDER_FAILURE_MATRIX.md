# MISSION 12.1.2 — PROVIDER FAILURE MATRIX
**Milestone:** Mission 12.1.2: Production Integrity Remediation & Adversarial Acceptance  
**Status:** ACCEPTED & VERIFIED  
**Classification:** P0 Resilience & Failure Traceability  

---

## 1. Provider Operational & Failure State Mapping

The table below documents how ECHO Intelligence handles provider availability, network errors, upstream timeouts, and rate limits in production mode (`ENABLE_DEMONSTRATION_FIXTURES = False`):

| Intelligence Domain | Upstream Source / Provider | Upstream Failure Mode | Engine Behavior & Returned Status | Fixture Leaked? | Evidence Score |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Financial News** | Google News RSS / Yahoo Finance RSS | HTTP 429 Rate Limit | Logs warning; returns `NO_VERIFIED_RECORDS` with `confidence=0.0` | **NO** | 0.0 |
| **Financial News** | Google News RSS | Network Timeout / DNS failure | Catches exception; returns `NO_VERIFIED_RECORDS` | **NO** | 0.0 |
| **Financial News** | Upstream RSS | 0 items found for ticker | Returns empty news list, `confidence=0.0` | **NO** | 0.0 |
| **Corporate Disclosures** | NSE Corporate Filings API | HTTP 403 Forbidden | Logs upstream block; returns empty list | **NO** | 0.0 |
| **Corporate Disclosures** | BSE Corporate Filings API | Cloudflare WAF 403 | Sets `BLOCKED_EXTERNAL_DEPENDENCY`; returns 0 items | **NO** | 0.0 |
| **Corporate Disclosures** | Any | Future timestamps | Excluded by Point-in-Time filter | **NO** | 0.0 |
| **Fundamentals** | yfinance / Yahoo Finance | Empty financials dict / 404 | Returns `None` with `DataQualityStatus.UNAVAILABLE` | **NO** | 0.0 |
| **Fundamentals** | Upstream Source | Missing balance sheet items | Altman returns `INSUFFICIENT_DATA`, `score=None` | **NO** | 0.0 |
| **Fundamentals** | Upstream Source | Missing prior period items | Piotroski returns `INSUFFICIENT_DATA`, `score=None` | **NO** | 0.0 |
| **Fundamentals** | Banking Sector (HDFCBANK) | Non-manufacturing | Altman returns `NOT_APPLICABLE` (legitimate exemption) | **NO** | Sector-adjusted |
| **Probabilistic Engine** | Evaluation Pipeline | Caller injected $n=0$ | Returns unconstrained Wilson CI `[0.0, 1.0]` | **NO** | Unconstrained |
| **Probabilistic Engine** | Evaluation Pipeline | Tampered `ValidationArtifact` | Signature check fails; reverts to `THEORETICAL` | **NO** | Fallback |
| **Model Promotion** | Holdout Evaluation | Missing `ValidationArtifact` | Rejects promotion (`is_promoted=False`) | **NO** | N/A |
| **Model Promotion** | Holdout Evaluation | Accuracy drops by 0.1% | Rejects promotion (`is_promoted=False`) | **NO** | N/A |

---

## 2. Integrity Guarantee

Under no condition does any module in ECHO Intelligence fall back to demonstration or synthetic fixture data when operating with `ENABLE_DEMONSTRATION_FIXTURES = False`. Upstream failures are reported truthfully to callers, preserving institutional analytical integrity.
