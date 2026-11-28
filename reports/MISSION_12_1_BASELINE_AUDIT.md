# ECHO INTELLIGENCE — MISSION 12.1 BASELINE AUDIT REPORT
## Forensics, Architecture Mapping, Data Integrity Audit & Remediation Plan

**Document Version:** 1.0.0  
**Audit Timestamp:** 2026-11-28T12:52:00+05:30  
**Auditor:** Principal Software Architect, Senior Quantitative Research Engineer, & QA Lead  
**Repository:** `D:\AI\Projects\ECHO`  
**Current Branch:** `main`  
**Baseline Commit:** `f4c47ab6233ab948011e41d603135df73921db80`  
**Git Working Tree:** Clean (0 uncommitted modifications)  
**PostgreSQL Database State:** `localhost:5432/echo_db` | 90,525 Total Candles (89,862 Daily + 663 Intraday) | 121 Active Instruments (120 Production + 1 Synthetic `TESTSTREAM`)  

---

## 1. Executive Forensic Summary

This baseline audit investigates the actual codebase, database, test suite, and operational pipelines of ECHO Intelligence following the completion of Mission 12.

While Mission 12 succeeded in architecting the structural multi-layer intelligence pipelines (Multi-Timeframe Weekly Resampling, Rolling 60d Volume Profile, Piotroski F-score, Altman Z-score, 10-Category Disclosures, Contradiction Penalties, and Dual Operational Modes A & B), this audit confirms the critical findings that necessitate Mission 12.1:

1. **Static In-Memory Fixtures in Production Paths:**
   - `backend/app/intelligence/news_engine.py` relies on `_HISTORICAL_NEWS_ARCHIVE` containing 10 hardcoded historical records for RELIANCE, TCS, and INFY.
   - `backend/app/intelligence/disclosure_engine.py` relies on `_RAW_DISCLOSURES` containing 7 static records.
   - `backend/app/intelligence/fundamental_engine.py` relies on `_FUNDAMENTALS_DATABASE` containing static financial metrics for only 7 companies. The remaining 114 eligible instruments have zero verified fundamental data.
2. **Unsupported Empirical Calibration Claims:**
   - `backend/app/intelligence/probabilistic_engine.py` computes target probabilities using closed-form barrier diffusion formulas (reflection principle) with a fixed Wilson score confidence interval based on a default `n=150` sample size, and labels scenarios with calibration tags that are theoretical rather than validated against observed historical outcomes.
3. **Experiment Ledger Metric Trust:**
   - `backend/app/intelligence/experiment_ledger.py` accepts candidate metrics directly as arguments without cryptographic verification that the metrics were generated from an immutable, chronological out-of-sample holdout dataset.
4. **41-Candle Database Coverage Drift Discrepancy:**
   - The discrepancy between the 90,476 candles reported in Mission 12 and the 90,517 candles in `canonical_instrument_coverage_audit.json` has been forensically traced: tests running `test_scanner.py` trigger background market scans (`_SCANNER_EXECUTOR`) that execute `get_instrument_candles(force_provider_fetch=True)` against live market providers, inserting fresh candles into the shared test/dev PostgreSQL database. An additional 8 candles were inserted during subsequent regression runs, reaching 90,525 candles today.
5. **Background Thread Lifecycle & Logging Exceptions:**
   - Background threads launched by `_SCANNER_EXECUTOR` in `backend/app/scanner/service.py` continue executing after pytest tears down and closes stdout/stderr, raising `ValueError: I/O operation on closed file` during background logger calls.

---

## 2. Intelligence Engine Architecture & Consumer Mapping

| Engine Module | Primary Responsibilities | Data Sources / Providers | API Endpoints | Consumers |
|---|---|---|---|---|
| `probabilistic_engine.py` | Multi-horizon price distributions ($1d-60d$), touch/close barrier probabilities, Wilson CI | Mathematical diffusion formulas, nominal sample size ($n=150$) | `/api/v1/intelligence/mode-b/deep/{symbol}` | Mode B Deep Dossier, Frontend `DeepIntelligenceView` |
| `disclosure_engine.py` | Point-in-time regulatory disclosures, 10 categories, SHA-256 hash | In-memory `_RAW_DISCLOSURES` fixture list | `/api/v1/intelligence/disclosures/{symbol}` | Mode B Dossier, Contradiction Engine |
| `news_engine.py` | News sentiment decay, event classification, evidence mapping | In-memory `_HISTORICAL_NEWS_ARCHIVE` fixture list | `/api/v1/intelligence/mode-b/deep/{symbol}` | Fusion Engine, Mode B Dossier |
| `fundamental_engine.py` | Financial health scoring, Piotroski F-score, Altman Z/Z'' solvency | In-memory `_FUNDAMENTALS_DATABASE` (7 scrips) | `/api/v1/intelligence/fundamentals/{symbol}` | Mode A Discovery, Mode B Dossier, Contradiction Engine |
| `contradiction_engine.py` | Cross-layer penalty discounts ($0.30 \le \text{penalty} \le 1.00$) | Ingestion outputs from technical, fundamental, and disclosure engines | Internal service | Mode A, Mode B, Fusion Engine |
| `fusion_engine.py` | Evidence synthesis, Expected Attractiveness Score (EAS $0-100$) | Decomposed layer conviction metrics | `/api/v1/intelligence/mode-a/discover` | Mode A Discovery Table, Mode B Deep Dossier |
| `experiment_ledger.py` | Challenger model registration and holdout evaluation | Caller-supplied metric parameters, JSON persistence | `/api/v1/intelligence/experiments/evaluate` | Quantitative Research Pipeline |
| `multi_timeframe.py` | Weekly `W-FRI` resampling, rolling 60d Volume Profile (POC/VAH/VAL) | PostgreSQL `ohlcv_candles` table | `/api/v1/intelligence/multi-timeframe/{symbol}` | Mode B Deep Dossier, Technical Analysts |

---

## 3. Data Source and Provider Status

| Data Domain | Current Implementation | Real Provider Status | Limitations / Integrity Risk |
|---|---|---|---|
| **Daily OHLCV Candles** | YFinance + Yahoo Scraping fallback | Operational (120 Indian + 8 Global) | Drifts during live scanner test runs; coverage varies from 10+ years (21 scrips) to ~1-2 years (93 scrips) |
| **Weekly OHLCV** | Resampled from Daily (`W-FRI`) | Internal Engine | High integrity; strictly adheres to point-in-time closed-week bounds |
| **Volume Profile** | Rolling 60d price/volume histogram | Internal Engine | High mathematical integrity (VAH/VAL covers exactly 70% volume) |
| **Corporate Disclosures** | Hardcoded static dictionary | No external live adapter | **CRITICAL:** Static fixture for only RELIANCE and TCS; no live NSE/BSE integration |
| **Financial News** | Hardcoded static dictionary | No external live adapter | **CRITICAL:** Static fixture for only RELIANCE, TCS, INFY; no live RSS/feed ingestion |
| **Fundamentals** | Hardcoded static dictionary | No external live adapter | **CRITICAL:** Covers only 7 scrips; remaining 114 scrips return `None` (unsupported) |
| **Probabilistic Targets**| Reflection diffusion formula | Analytical formulas | **CRITICAL:** Unvalidated default drift/volatility parameters; nominal sample sizes |

---

## 4. Fixture versus Production Data Classification

To eliminate deceptive data presentation, all data in ECHO must be partitioned into machine-readable classifications:

| Category | Definition | Current State in Repository | Required Remediation in Mission 12.1 |
|---|---|---|---|
| `VERIFIED_PRODUCTION` | Data retrieved from authentic external providers with documented timestamps, URL, and raw payload hash | OHLCV candles in PostgreSQL | Establish universal `DataProvenance` model with SHA-256 hashes |
| `FIXTURE` | Curated static test cases intended exclusively for deterministic unit/integration testing | `_RAW_DISCLOSURES`, `_HISTORICAL_NEWS_ARCHIVE`, `_FUNDAMENTALS_DATABASE` | Relocate to `backend/tests/fixtures/`; isolate from default production queries |
| `SYNTHETIC` | Artificially generated market data for stress/testing pipelines | Instrument 107 (`TESTSTREAM`) | Multi-tier query quarantine enforced in Mission 11.2 (preserved) |
| `UNAVAILABLE` | Scrips where external providers do not have complete fundamental or event records | 114 instruments without fundamental records | Explicitly label as `UNAVAILABLE` rather than defaulting to zero or fabricating |
| `BLOCKED_EXTERNAL_DEPENDENCY` | External integrations requiring credentials, paid subscriptions, or blocked network access | Live BSE/NSE feeds if CAPTCHA/session-gated | Provide robust adapter with safe fallback and explicit blocked status documentation |

---

## 5. Forecasting & Validation Methodology Forensics

### 5.1 Probability Engine Forensics
- In `compute_target_probabilities`:
  - Uses drift-adjusted barrier first-passage formulas: $P(\max_{t \le T} S_t \ge K)$.
  - Confidence interval: Wilson score interval using `n = max(30, sample_size)`. Here, `sample_size` defaults to 150 regardless of actual historical candle count.
  - **Violation:** A fixed sample size artificially constrains the Wilson confidence interval, creating an illusion of statistical precision.
- In `generate_multi_horizon_distribution`:
  - Horizon map: $1d, 3d, 5d, 10d, 20d, 60d$.
  - Generates $P_{10}, P_{25}, P_{50}, P_{75}, P_{90}$ based on a normal distribution shifted by expected drift.
  - **Violation:** The model outputs theoretical quantiles, but labels them as if they were empirically calibrated historical distributions.

### 5.2 Experiment Ledger Forensics
- `evaluate_and_register_candidate` in `experiment_ledger.py` takes raw float metrics: `candidate_brier`, `baseline_brier`, `candidate_acc`, etc.
- **Violation:** The ledger does not run the evaluation itself or check that the predictions and ground truth came from a registered out-of-sample holdout dataset with cryptographic hash verification. Anyone could register a promoted model by passing invented numbers.

---

## 6. Coverage Discrepancy & Worker Lifecycle Forensics

### 6.1 The 41-Candle Discrepancy
- Database count prior to Mission 11.2: 90,471 candles.
- At 10:22 on 2026-11-28, scanner integration tests executed:
  `client.post("/api/v1/scanner/runs", json=payload)`
- Background thread executed `_execute_scanner_run_background`, calling `get_instrument_candles` which connected to `yfinance` for BSE scrips (e.g. `RELIANCE.BO`), upserting 41 new candles into `ohlcv_candles`.
- When `generate_mission12_coverage_evidence.py` ran, it queried the live database and found 90,517 candles.
- During subsequent regression runs, an additional 8 candles were inserted (reaching 90,525).
- **Remediation:**
  1. Automated test runs must mock external data fetch or run against a sandboxed test fixture database rather than mutating the persistent development/production database.
  2. Implement a reconciliation script verifying the exact 41 candles and locking the canonical database count.

### 6.2 Worker Lifecycle & Closed File Error
- `_SCANNER_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="echo_scanner")` in `backend/app/scanner/service.py` runs daemon worker threads.
- When `pytest` finishes, stdout/stderr streams close. The background thread continues attempting to write to `logger.info(...)`, producing:
  `ValueError: I/O operation on closed file`
- **Remediation:**
  1. Add explicit shutdown hook: `shutdown_scanner_executor(wait=True, timeout=5.0)`.
  2. Register cleanup handlers in FastAPI lifespan and pytest fixtures to gracefully drain or cancel running scanner tasks before test teardown.

---

## 7. Implementation Plan for Mission 12.1

```mermaid
flowchart TD
    P0[Phase 0: Baseline Audit] --> P1[Phase 1: Universal Data Provenance Model]
    P1 --> P2[Phase 2: Live News Provider Adapter & Fixture Isolation]
    P1 --> P3[Phase 3: Corporate Disclosure Pipeline & Original Hash]
    P1 --> P4[Phase 4: Fundamental Data Provider & PIT Filing Dates]
    P2 & P3 & P4 --> P5[Phase 5: Forecast Calibration & Statistically Defensible CI]
    P5 --> P6[Phase 6: Independent Holdout Validation & Experiment Ledger Gating]
    P0 --> P7[Phase 7: Historical Coverage Reconciliation & Timezone Fix]
    P5 & P6 & P7 --> P8[Phase 8: Mode A & Mode B Real-Data Acceptance]
    P8 --> P9[Phase 9: Frontend & API Truthfulness: Honest Quality Badges]
    P0 --> P10[Phase 10: Worker Lifecycle Graceful Shutdown & Test Hygiene]
    P9 & P10 --> P11[Phase 11: Security, SSRF & Outbound Constraint Review]
    P11 --> P12[Phase 12: Comprehensive Audit Reports in reports/]
    P12 --> P13[Phase 13: Full Regression Suite Verification 100% Pass]
    P13 --> P14[Phase 14: Release Packaging: ZIP, Manifest, SHA256 Checksums]
    P14 --> P15[Phase 15: Clean Git Commit & Remote Push]
```

### Key Milestones:
1. **Provenance Layer:** Create `backend/app/intelligence/provenance.py` with `ProvenanceRecord`, `DataQualityStatus`, `VerificationStatus`, and SHA-256 byte hashing.
2. **Provider Adapters:** Implement pluggable abstract interfaces `BaseNewsProvider`, `BaseDisclosureProvider`, and `BaseFundamentalProvider` with real provider adapters (e.g., RSS, SEC/BSE/NSE scrapers or open financial APIs) and tested `BLOCKED_EXTERNAL_DEPENDENCY` safe fallbacks.
3. **Fixture Isolation:** Move hardcoded dicts to `backend/tests/fixtures/`, requiring explicit opt-in flags for demonstration mode.
4. **Forecast Integrity:** Remove nominal sample size approximations; calculate true degrees of freedom; label distributions as `THEORETICAL_MODEL_ESTIMATE` unless backed by an evaluated walk-forward holdout set.
5. **Experiment Ledger:** Enforce that promotions only evaluate cryptographically hashed out-of-sample prediction arrays.
6. **Worker Lifecycle:** Implement cooperative task cancellation and pytest fixture teardown hooks.

---
*End of Baseline Audit Report. Saved prior to source modifications.*
