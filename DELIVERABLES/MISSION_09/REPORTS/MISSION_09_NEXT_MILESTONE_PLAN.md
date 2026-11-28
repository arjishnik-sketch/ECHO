# ECHO Intelligence — Mission 09: Next Milestone Plan
**Phase 9.0: Multi-Year Historical Ingestion, Universe Expansion & Production Hardening**

**Project**: ECHO Intelligence  
**Author**: Principal Software Architect & Quantitative Research Lead  
**Planning Date**: November 28, 2026  
**Target Horizon**: Q1 2027

---

## 1. Executive Summary & Strategic Rationale

The technical audit in Mission 09 established that ECHO's architectural foundation, mathematical feature extraction, scale-invariant analogue matching, and continuous validation ledger are **fully operational, tested (119/119 passing tests), and rigorously constructed**.

However, **quantitative validation remains formally BLOCKED / PILOT ONLY** because the local database holds only ~250 daily bars per instrument across 15 stocks. The analogue engine cannot retrieve multi-year macroeconomic regimes, and walk-forward holdout tests yield insufficient trade sample sizes ($N = 7$). Furthermore, operational validation currently stalls because outcome evaluation requires manual REST triggers.

Therefore, the highest-value, non-negotiable next milestone is:  
**Phase 9.0: Multi-Year Historical Ingestion, Universe Expansion & Production Hardening.**

Do not build speculative AI predictors or additional UI dashboards until the underlying empirical data layer possesses statistical scale.

---

## 2. Milestone Objectives

1. **Universe Scale-Out**: Expand indexed equity coverage from 15 instruments to the complete **NIFTY 50** and **NIFTY Next 50** universes (100 liquid NSE equities), plus benchmark indices (`^NSEI`, `^CRSLDX`, `SPY`, `QQQ`).
2. **Multi-Year Historical Depth**: Ingest and finalize **10+ years of split-adjusted daily OHLCV candles (2015 to 2026)** across all 100 instruments (~270,000 finalized bars), verified through `is_valid_candle()` invariant checks.
3. **Automated Operational Scheduler**: Implement an in-process or containerized asynchronous scheduler (APScheduler / Celery Beat) that automatically triggers:
   - Daily post-market candle ingestion at **18:00 IST / 12:30 UTC**.
   - Prospective prediction outcome evaluation for all elapsed windows.
   - Next-day prospective forecast generation for indexed equities.
4. **Production Security Hardening**: Enforce API key authentication (`ECHO_AUTH_ENABLED=True`), Pydantic v2 deprecation cleanup (`model_dump`, `ConfigDict`), and production secret management.
5. **Statistical Re-evaluation**: Re-run the Phase 7 walk-forward validation harness across the 100-instrument universe over the 10-year period, obtaining $N \ge 500$ non-overlapping holdout trades to **unblock formal empirical predictive validation**.

---

## 3. Scope & Boundaries

### In Scope:
- Ingestion of 10-year historical daily bars via Yahoo Finance batch adapter and/or Samco historical API.
- Database index optimization for large-scale candle queries (`btree` composite indexing on `instrument_id`, `timeframe`, `timestamp`).
- Asynchronous background worker for resumable backfill and daily post-settlement evaluation.
- Point-in-time constituent mapping for NIFTY 50 to mitigate survivorship bias.
- Pydantic v2 warning cleanup across schemas.
- Full walk-forward re-audit with statistical significance testing ($p$-values, Spearman IC, Benjamini-Hochberg FDR).
- Updating root `README.md` to reflect true system state.

### Explicitly Out of Scope:
- No real-money brokerage order execution or automated trading.
- No high-frequency intraday tick backfilling (daily and 15m intraday bars only).
- No complex black-box deep learning models that compromise explainability.
- No commercial white-labeling or external user billing infrastructure.

---

## 4. Dependencies & Technical Prerequisites

| Dependency | Requirement / Version | Purpose |
| :--- | :--- | :--- |
| **PostgreSQL 16** | Local or Dockerized port 5432 | Storage for ~300,000 candles and large analogue index scans |
| **Python Environment** | Python 3.10.4 in `backend/.venv` | Core analytics and backtesting runtime |
| **APScheduler / Redis** | `apscheduler>=3.10.4` or `redis>=5.0` | Asynchronous task scheduling and daily market-close triggers |
| **Storage Capacity** | ~1.5 GB free disk space | Database tables, indexes, and historical parquet caches |
| **Network Access** | Unrestricted HTTPS to Yahoo Finance | Batch ingestion of 10-year historical daily candles |

---

## 5. Work Breakdown Structure (Implementation Tasks)

```
Phase 9.0 Execution Roadmap:
┌─────────────────────────────────────────────────────────────┐
│ Task 1: Universe Expansion (NIFTY 100 Master Ingestion)     │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ Task 2: 10-Year Historical Ingestion & Database Tuning      │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ Task 3: Automated Market-Close Scheduler Daemon (18:00 IST) │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ Task 4: Security Hardening & Pydantic v2 Modernization      │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ Task 5: 10-Year Walk-Forward Statistical Validation Audit   │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ Task 6: Documentation Modernization & README Synchronization│
└─────────────────────────────────────────────────────────────┘
```

### Task 1: Universe Expansion (NIFTY 100 Master Ingestion)
- Extract authoritative constituent list for NIFTY 50 and NIFTY Next 50 from NSE official scrip archives.
- Register scrips into `instruments` table with correct `provider_ticker` (`.NS`), exchange code (`NSE`), and sector tags.
- *Deliverable*: 100 active NSE equities registered in `echo_db`.

### Task 2: 10-Year Historical Ingestion & Database Tuning
- Extend `BackfillService` to ingest 10-year date range (`2015-01-01` to `2026-11-28`) in 2-year chunks with exponential backoff.
- Validate all incoming bars with `is_valid_candle()`. Exclude invalid or corrupt data.
- Optimize PostgreSQL indexes:
  ```sql
  CREATE INDEX IF NOT EXISTS idx_candles_inst_tf_final_ts 
  ON ohlcv_candles (instrument_id, timeframe, is_final, timestamp DESC);
  ```
- *Deliverable*: ~270,000 finalized, deduplicated, invariant-checked daily bars in `ohlcv_candles`.

### Task 3: Automated Market-Close Scheduler Daemon
- Implement `backend/app/core/scheduler.py` using `APScheduler`.
- Schedule daily job at 18:00 IST (12:30 UTC), Monday through Friday:
  1. Fetch newly closed daily candles for all 100 instruments.
  2. Invoke `EvaluatorService.evaluate_pending_predictions()` to score all due predictions.
  3. Invoke `PredictionService.create_batch_prospective()` to generate prospective forecasts for the next trading session.
- *Deliverable*: Autonomous daily prediction validation cycle running without manual intervention.

### Task 4: Security Hardening & Pydantic v2 Modernization
- Replace deprecated Pydantic v1 methods:
  - Migrate class-based `Config` to `model_config = ConfigDict(...)`.
  - Replace `.dict()` with `.model_dump()`.
  - Replace `.construct()` with `.model_construct()`.
- Add environment check: raise startup error if `ENVIRONMENT == "production"` and `ECHO_AUTH_ENABLED == False`.
- *Deliverable*: Zero deprecation warnings during pytest execution; enforced authentication in production mode.

### Task 5: 10-Year Walk-Forward Statistical Validation Audit
- Execute `run_walk_forward_audit.py` across all 100 instruments over 10 years (2015–2026).
- Partition into:
  - In-Sample Training (2015–2021, ~1,500 bars).
  - Validation (2022–2023, ~500 bars).
  - Strictly untouched Holdout Test (2024–2026, ~700 bars).
- Evaluate trade sample size ($N_{\text{trades}}$), win rate, Wilson 95% CIs, profit factor, Sharpe ratio, and Benjamini-Hochberg adjusted $p$-values.
- *Deliverable*: Unblock validation status from `BLOCKED / PILOT` to `EMPIRICALLY VALIDATED` or `REJECTED`.

### Task 6: Documentation Modernization & README Synchronization
- Overhaul root `README.md` to accurately reflect:
  - 119+ tests.
  - 7 migrations.
  - Multi-provider architecture (Yahoo, Samco, Breeze).
  - 12 Next.js routes.
  - Multi-horizon research envelopes.
  - Continuous prediction validation ledger.
- *Deliverable*: Synchronized, professional root `README.md`.

---

## 6. Acceptance Criteria

1. **Universe & Coverage**: $\ge 100$ liquid Indian equities indexed with $\ge 2,500$ finalized daily bars each.
2. **Data Integrity**: Zero invalid candles ($High < Low$, non-positive prices, NaNs) and zero duplicates.
3. **Automated Evaluation**: Daily market-close scheduler runs at 18:00 IST, automatically transitioning pending predictions to `EVALUATED` upon settlement.
4. **Zero Test Failures & Clean Logs**: All pytest test cases pass (expected count $\ge 130$) with 0 warnings.
5. **Statistical Power**: Holdout walk-forward trade count exceeds $N \ge 300$ non-overlapping trades across the universe, providing statistically significant confidence intervals.
6. **Frontend & Types**: `npx tsc --noEmit` and `npm run lint` pass with 0 errors.

---

## 7. Known Risks & Mitigations

| Risk | Impact | Mitigation Strategy |
| :--- | :--- | :--- |
| **Yahoo Finance Rate Limiting** | Backfill timeouts or IP throttling | Enforce 1-second polite inter-request sleep and chunked backfill checkpoints. |
| **Exchange Holiday Misalignment** | False missing candle flags | Map official NSE trading holiday calendar directly into market session rules. |
| **Survivorship Bias** | Inflated historical win rates | Integrate historical point-in-time constituent lists for NIFTY 50. |
| **Database Bloat** | Slower scan query latencies | Apply composite B-tree indexing and cluster tables on `instrument_id, timestamp`. |
