# MISSION 12.1.3 — IMPLEMENTATION PLAN
**Milestone:** Mission 12.1.3: Quantitative Integrity, Trusted Validation & Point-in-Time Data Remediation  
**Status:** AUTHORIZED FOR EXECUTION  
**Execution Strategy:** Sequential, Phase-Gated, Adversarially Verified  

---

## Phase A: Baseline Forensics & Inventory (Complete)
- Inspect commit `ee70d25`, verify working tree cleanliness.
- Reproduce all 8 defect areas with line numbers.
- Publish `MISSION_12_1_3_BASELINE_REPORT.md`, `MISSION_12_1_3_IMPLEMENTATION_PLAN.md`, `MISSION_12_1_3_FILE_CHANGE_REGISTER.md`.

## Phase B: Fundamental Mathematics & Financial Data Integrity
- **Piotroski F-Score:**
  - Strictly implement all 9 standard signals using audited GAAP/IndAS current and comparable prior periods:
    1. Positive ROA: requires reported Net Income / Total Assets $> 0$.
    2. Positive CFO: requires reported Cash Flow from Operations $> 0$ (never substitute FCF).
    3. Delta ROA: requires reported current ROA $>$ reported prior ROA.
    4. Accrual test: requires reported CFO $>$ reported Net Income.
    5. Delta Leverage: requires reported current long-term D/E $<$ prior long-term D/E (never self-compare).
    6. Delta Liquidity: requires reported current ratio $\ge$ prior current ratio.
    7. Share Dilution: requires reported shares outstanding current $\le$ prior (never use promoter holding proxy).
    8. Gross Margin: requires reported gross margin current $>$ prior (never substitute EBITDA margin).
    9. Asset Turnover: requires reported turnover (`Revenue / Total Assets`) current $>$ prior (never substitute revenue growth).
  - Production rule: standard F-Score returned ONLY when all 9 signals are evaluable. Otherwise, `score = None`, `status = INSUFFICIENT_DATA`, returning component-level availability and missing field details.
- **Altman Z-Score:**
  - Strictly use actual EBIT (never EBITDA).
  - Strictly use actual Total Liabilities (never total debt, never 35% of total assets).
  - Derive working capital strictly as `Current Assets - Current Liabilities` (or reported working capital).
  - Check sector applicability; banking/financial institutions return `NOT_APPLICABLE`.
  - Missing inputs return `score = None`, `zone = UNAVAILABLE`, `status = INSUFFICIENT_DATA`.
- **Fundamental Health Score:**
  - Purge default neutral 50 score.
  - Implement component-level scoring with minimum coverage threshold (Piotroski complete + Altman evaluable + solvency + efficiency).
  - Return `composite_score = None` with explicit reason when threshold is not met.
- **PIT Fundamental Data & Currency Normalization:**
  - Flag snapshot `yfinance` data as `PIT_UNSUPPORTED` for historical evaluation.
  - Preserve source currency, original units, exchange rates, and conversion timestamp.
  - Implement explicit currency normalization functions with tests for INR, USD, missing currency, and inconsistent units.

## Phase C: Trusted Validation Infrastructure & Artifact Signing
- **HMAC-SHA-256 Authenticated Artifact Signing:**
  - Implement trusted signing service `ArtifactSigningService`.
  - Secret managed via environment variable `ECHO_ARTIFACT_SIGNING_KEY` (with secure fail-closed defaults).
  - Explicit Key ID tracking for key rotation.
  - No blank signatures permitted.
  - Authenticated canonical payload includes all 21 material fields.
- **Verification Service:**
  - `verify_validation_artifact()` validates key ID, recomputes HMAC signature, verifies timestamp consistency, dataset content hash, metric ranges, and schema version.

## Phase D: Controlled Holdout Dataset Registry & Promotion Pipeline
- **Frozen Holdout Dataset Registry:**
  - `HoldoutDatasetRegistry`: freeze datasets before evaluation (ID, content hash, schema, universe, timestamps, target definition, horizon, start/end).
  - Recompute SHA-256 from actual dataset content.
- **Controlled Evaluation Pipeline:**
  - Load registered frozen dataset.
  - Run predictions through controlled model interface.
  - Compute metrics internally.
  - Sign artifact with `ArtifactSigningService`.
  - Register in `ExperimentLedger`.
- **Strict Promotion Gates:**
  - Verified trusted signature.
  - Registered frozen dataset match.
  - Relative Brier improvement $\ge 1.5\%$.
  - Strict directional accuracy non-inferiority ($\ge \text{Baseline}$).
  - Log loss tail risk $\le 1.05 \times \text{Baseline}$.
  - Sample size $n \ge 50$.
  - Reject all caller-injected metric arrays or fake hashes.

## Phase E: Statistically Correct Wilson Intervals
- Implement event-based `compute_wilson_confidence_interval(successes: int, trials: int, confidence_level: float = 0.95)`:
  - Validates $0 \le \text{successes} \le \text{trials}$, $\text{trials} > 0$.
  - Observed proportion $\hat{p} = \text{successes} / \text{trials}$.
  - In `compute_target_probabilities`: clearly label model-based theoretical probabilities vs empirical event-based confidence intervals.
  - Support effective sample size adjustment for serially dependent observations.

## Phase F: News & Disclosure Point-in-Time Integrity
- **News Engine:**
  - Missing publication timestamps remain `None`. Never substitute `datetime.now()`.
  - `point_in_time_verified = False` unless supported by authentic source timestamp.
  - Separate `source_timestamp`, `retrieval_timestamp`, and `normalized_utc_timestamp`.
  - Purge hardcoded `source_reliability = 0.95`.
- **Corporate Disclosures:**
  - Distinguish API item hash from original document byte hash.
  - If original document bytes not retrieved, mark `ORIGINAL_DOCUMENT_UNAVAILABLE`.
  - Never replace missing announcement timestamp with current time.
  - Unknown category is `UNCLASSIFIED` (never default to `BOARD_MEETING`).
  - Structured provider outcomes: `SUCCESS_WITH_RECORDS`, `SUCCESS_EMPTY`, `BLOCKED_EXTERNAL_DEPENDENCY`, `RATE_LIMITED`, `NETWORK_ERROR`, `SCHEMA_ERROR`.

## Phase G: Adversarial Testing & Integration
- Create dedicated `backend/tests/test_mission_12_1_3_adversarial.py` testing every attack vector.
- Execute full regression test suite (204+ tests).
- Validate frontend lint and TypeScript.

## Phase H: Documentation, Packaging, and Git
- Author all 12 Mission 12.1.3 reports.
- Package `releases/MISSION_12_1_3_COMPLETE.zip` with manifest and SHA-256 checksums.
- Git commit and push to `origin main`.
