# ECHO INTELLIGENCE — MISSION 12.1.2
## BASELINE FORENSIC AUDIT & DEFECT TRACEABILITY REPORT

**Date:** 2026-11-28  
**Baseline Commit:** `8389732a9308190720667d447659b6e62c091254`  
**Parent Commit:** `f4c47ab6233ab948011e41d603135df73921db80`  
**Branch:** `main`  
**Working Tree Status:** Clean  
**Audit Classification:** P0 — Production Integrity  

---

### 1. Executive Summary

An exhaustive independent forensic inspection was conducted on baseline commit `8389732a9308190720667d447659b6e62c091254`.
While the Mission 12.1 packaging was structurally complete, critical source-code defects were identified where production execution paths either permitted silent fixture fallback, fabricated fundamental financial metrics, lacked validation artifacts for probabilistic forecasts, permitted external metric injection in model promotion, reused top-level API hashes for individual regulatory documents, or misinterpreted source timezones.

This document records each defect, its exact file and line location, execution path, systemic impact, and planned corrective engineering for Mission 12.1.2.

---

### 2. Forensic Defect Registry & Traceability

#### Defect 1: Automatic Production Fixture Fallback on Empty Live Feeds
- **Source Files & Lines:**
  - `backend/app/intelligence/news_engine.py`: Lines 101-105:
    ```python
    if self.allow_fixtures or not raw_items:
        fixture_items = self._fixture_provider.fetch_news(sym, limit=10)
        raw_items.extend(fixture_items)
    ```
  - `backend/app/intelligence/disclosure_engine.py`: Lines 201-206:
    ```python
    if self.allow_fixtures or not candidates:
        for fixture_item in self._cached_disclosures:
            if fixture_item.symbol == sym_clean:
                candidates.append(fixture_item)
    ```
  - `backend/app/intelligence/fundamental_engine.py`: Lines 228-231:
    Fallback to `_FUNDAMENTALS_DATABASE` and `_fixture_provider` when live fundamentals fail or when `allow_fixtures` is active.
- **Execution Path:** Mode A/B -> `DeepNewsIntelligenceEngine` / `CorporateDisclosureEngine` / `FundamentalIntelligenceEngine` -> Live Provider returns `[]` or throws -> Engine automatically injects fixture items into `raw_items`/`candidates`.
- **Impact:** In production (`ENABLE_DEMONSTRATION_FIXTURES = False`), whenever a live network request times out, returns 403, or returns 0 items, synthetic fixtures are silently served to end users and scanner ranking models, presenting synthetic records as verified live data.
- **Planned Remediation:** Enforce centralized fixture policy: when `ENABLE_DEMONSTRATION_FIXTURES = False`, fixture providers are NEVER queried, cached fixtures are not injected, and the engine returns an honest empty state tagged `NO_VERIFIED_RECORDS` or `UNAVAILABLE`.

---

#### Defect 2: Fabricated Default Values in Fundamental Provider & Engines
- **Source Files & Lines:**
  - `backend/app/intelligence/fundamental_provider.py`: Lines 73, 89, 131-144:
    - P/E ratio defaults to `20.0`
    - P/B ratio defaults to `2.0`
    - ROE defaults to `15.0%`
    - ROCE derived as `ROE * 1.15` (or `15.0%`)
    - Free cash flow estimated as `cfo_cr * 0.75`
    - Promoter holding defaults to `50.0%` (`heldPercentInsiders, 0.50`)
    - Institutional holding defaults to `30.0%` (`heldPercentInstitutions, 0.30`)
    - Promoter pledge hardcoded to `0.0%`
  - `backend/app/intelligence/fundamental_engine.py`: Lines 242-286:
    - `roce = data.get("roce_pct", 0.0)`
    - `de = data.get("debt_to_equity", 0.0)` -> If missing, evaluated as `0.0` and awarded a +12 point "Zero long-term debt" bonus!
    - `fcf = data.get("free_cash_flow_cr", 0.0)` -> If missing, penalized as cash burn.
- **Execution Path:** `YFinanceFundamentalProvider.fetch_fundamentals()` -> missing fields populated with hardcoded values -> returned as "VERIFIED" -> `FundamentalIntelligenceEngine` computes health score based on invented numbers.
- **Impact:** Financial health scores and valuation verdicts are fabricated; missing financial data is rewarded or penalized erroneously; investors receive fictional ratios.
- **Planned Remediation:**
  - Remove all fallback defaults in provider: missing metrics must be stored as explicit `None` / `null`.
  - Derived metrics (FCF, ROCE) permitted ONLY when all required source inputs are present and compatible; marked `DERIVED`.
  - Implement field-level completeness and explicit statuses (`VERIFIED_COMPLETE`, `VERIFIED_PARTIAL`, `DERIVED`, `UNAVAILABLE`).
  - Update scoring engines (Piotroski, Altman, financial health) so missing values are treated as missing (`UNAVAILABLE`), never defaulted to 0 or arbitrary constants.

---

#### Defect 3: Arbitrary Sample Size Default & Caller-Injected Empirical Calibration
- **Source Files & Lines:**
  - `backend/app/intelligence/probabilistic_engine.py`:
    - Line 35: `sample_size: int = 150` hardcoded in function signature of `calculate_price_target_probabilities`.
    - Lines 160-162:
      ```python
      if is_empirically_validated:
          cal_status = "EMPIRICALLY_VALIDATED"
      ```
- **Execution Path:** Caller invokes `generate_multi_horizon_distribution(..., is_empirically_validated=True)` -> status is marked `EMPIRICALLY_VALIDATED` with zero holdout evidence; Wilson confidence interval uses nominal $n=150$ if not overridden.
- **Impact:** Misleading statistical confidence; unverified models masquerade as empirically validated; caller-controlled boolean bypasses scientific rigor.
- **Planned Remediation:**
  - Remove nominal $n=150$ default from all function signatures. Require explicit observed count; if $n=0$ or insufficient, return honest wide interval or report insufficient evidence.
  - Require a verified, immutable `ValidationArtifact` with content hashes, dataset ID, Brier score, and evaluation window before `EMPIRICALLY_VALIDATED` status can be assigned.
  - Parametric outputs without verified artifacts strictly labeled `THEORETICAL_MODEL_ESTIMATE` or `PARAMETRIC_UNVALIDATED`.

---

#### Defect 4: Model Promotion via Caller-Injected Metrics and Permissive Accuracy
- **Source Files & Lines:**
  - `backend/app/intelligence/experiment_ledger.py`:
    - Lines 75-88: `evaluate_and_register_candidate()` takes bare floats (`candidate_brier`, `baseline_brier`, `candidate_acc`, `baseline_acc`, etc.) directly from caller arguments.
    - Line 100: `beats_accuracy = candidate_acc >= (baseline_acc - 0.5)` allows candidate accuracy to degrade by 0.5%.
- **Execution Path:** External caller submits arbitrary floats -> ledger evaluates conditions -> model is promoted without inspecting the actual predictions or holdout dataset.
- **Impact:** Vulnerable to metric spoofing; unvetted or degraded models can be promoted into production; accuracy degradation violates non-inferiority guarantees.
- **Planned Remediation:**
  - Promote models ONLY via verified `ValidationArtifact` generated from actual holdout evaluations.
  - Reject bare metric injection.
  - Enforce non-inferior directional accuracy (`candidate_acc >= baseline_acc`).
  - Enforce $\ge 1.5\%$ relative Brier score improvement: `(baseline_brier - candidate_brier) / baseline_brier * 100 >= 1.5`.
  - Enforce $n \ge 50$ effective sample size.

---

#### Defect 5: Disclosure Byte Hashing, Timezones, and BSE Parsing
- **Source Files & Lines:**
  - `backend/app/intelligence/disclosure_provider.py`:
    - Line 125, 144: Top-level API response hash `raw_hash` reused as `original_payload_hash` for every individual disclosure item.
    - Line 84: `pub_dt = datetime.strptime(an_dt_str, fmt).replace(tzinfo=timezone.utc)` — naive IST timestamp from NSE API is assigned UTC tzinfo, causing a 5.5 hour temporal distortion.
    - Lines 178-180: BSE provider reads JSON but returns `[]` without parsing, or returns `[]` on HTTP 403 without structured blocked status.
- **Execution Path:** NSE JSON fetched -> all announcements inherit the batch hash -> timestamps misaligned -> BSE data discarded even if received.
- **Impact:** Cryptographic non-repudiation compromised (individual filings cannot be verified against their source bytes); temporal boundary checks fail around market open/close due to 5.5h offset.
- **Planned Remediation:**
  - Ingest individual announcements: compute individual announcement payload hash and resolve/hash original document bytes when available.
  - Parse naive NSE timestamps as `Asia/Kolkata` (`ZoneInfo("Asia/Kolkata")`) and convert to UTC for internal storage, preserving original source timezone representation.
  - Implement genuine BSE announcement parsing for HTTP 200 responses and explicit `BLOCKED_EXTERNAL_DEPENDENCY` for HTTP 403.

---

#### Defect 6: Release Packaging Completeness Discrepancy
- **Source Files & Lines:** `backend/scripts/package_mission_12_1.py`:
  - 31 files archived in `releases/MISSION_12_1_COMPLETE.zip` vs 41 files modified/added in Git commit `8389732`.
- **Execution Path:** Hardcoded list of files in `package_mission_12_1.py` omitted newly created reports and modified models/schemas.
- **Impact:** Release archive does not contain the complete change set needed for independent reproduction.
- **Planned Remediation:** Dynamic packaging script verifying Git diff inventory against ZIP contents, ensuring 100% of mission deliverables and changed files are archived.

---

### 3. Execution & Remediation Strategy

| Phase | Target Area | Implementation Scope | Verification Test |
|:---|:---|:---|:---|
| Phase 1 | Fixture Isolation | Central policy, remove `or not raw_items` fallback across all engines | `test_fixture_isolation_adversarial.py` |
| Phase 2 | Fundamental Integrity | Eliminate defaults, handle missing values, field provenance, update scoring | `test_fundamental_integrity_adversarial.py` |
| Phase 3 | Forecast & Validation | Remove $n=150$, introduce `ValidationArtifact`, honest calibration | `test_forecast_integrity_adversarial.py` |
| Phase 4 | Ledger & Promotion | Require artifact, reject metric injection, strict $\ge 1.5\%$ Brier & non-inferior accuracy | `test_experiment_promotion_adversarial.py` |
| Phase 5 | Disclosure Integrity | Individual payload hashes, IST source timezone conversion, BSE parser | `test_disclosure_integrity_adversarial.py` |
| Phase 6 | Provider Failures | Provider failure matrix (timeouts, 403, 404, empty, corrupted) | `test_provider_failure_matrix.py` |
| Phase 7 | Mode A & Mode B | Adversarial runs: healthy, unavailable, partial, fixture contamination | `test_mode_a_b_adversarial.py` |
| Phase 8 | Release & Packaging | Complete ZIP archive with git diff inventory and verified checksums | `verify_release_completeness.py` |
| Phase 9 | Test Truthfulness | Automated pytest reporting capturing exact stdout, counts, exit codes | Full regression execution |

This audit serves as the binding baseline for Mission 12.1.2 execution.
