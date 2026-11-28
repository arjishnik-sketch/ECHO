# ECHO Intelligence — Mission 09: Milestone Reconstruction
**Historical Engineering Chronicle: Phases 4 Through 8.3**

**Project**: ECHO Intelligence  
**Audit Date**: November 28, 2026  
**Auditor**: Principal Software Architect & QA Lead  
**Scope**: Historical Milestones 4, 5, 6, 7, 8, 8.1, 8.2, 8.3

---

## 1. Milestone Timeline Overview

```
[Prompt 1-4] Foundation Architecture & Deterministic Signals (v1.0.0)
     │
     ▼
[Phase 1] Provider Qualification Spike (Samco vs Breeze vs Yahoo)
     │
     ▼
[Phase 2] Universe Indexing & Resumable Historical Backfill
     │
     ▼
[Phase 3] Real-Time Streaming & Live Indicator Engine
     │
     ▼
[Phase 4] End-to-End Live Data Acceptance
     │
     ▼
[Phase 5] Premium Market Experience & Provider Switcher (Three-Fact Model)
     │
     ▼
[Phase 6] Market Scanner & Cross-Market Analogue Discovery
     │
     ▼
[Phase 7] Research Validation, Data Quality & Performance Audit (5 Defects Fixed)
     │
     ▼
[Phase 8] Continuous Prediction Validation Engine (SHA-256 Ledger)
     │
     ▼
[Phase 8.1] Operational Acceptance & First Prospective Run
     │
     ▼
[Phase 8.2] Historical Replay Experiment & Signal Diagnostics
     │
     ▼
[Phase 8.3] Multi-Horizon Analogue Outcome Experiment & Research Envelopes API
```

---

## 2. Detailed Milestone Audit

### Phase 4: End-to-End Live Data Acceptance
- **Objectives**: Validate end-to-end data ingestion, historical candle caching, quote freshness, and TradingView charting.
- **Repository Location**:
  - `backend/app/services/candle_service.py`
  - `backend/app/providers/yfinance_provider.py`
  - `apps/web/components/CandleChart.tsx`
- **Test Coverage**:
  - `backend/tests/test_candles.py` (5 tests)
  - `backend/tests/test_provider.py` (3 tests)
- **Operational Status**: **OPERATIONAL**. Finalized daily candles load cleanly, deduplicate on composite keys, and render via TradingView Lightweight Charts.
- **Documentation**: `docs/live-data-acceptance-report.md`.

---

### Phase 5: Premium Market Experience & Provider Switcher
- **Objectives**: Implement persistent data provider switching between Yahoo Finance and Samco Trade API, enforce institutional dark UI, and eliminate feed ambiguity through the "Three-Fact Semantic Model".
- **Repository Location**:
  - Backend: `backend/app/api/v1/endpoints/providers.py`, `backend/app/schemas/provider.py`, `backend/app/services/candle_service.py`
  - Frontend: `apps/web/context/ProviderContext.tsx`, `apps/web/components/ProviderSelector.tsx`, `apps/web/components/MarketStatusBadge.tsx`
- **Test Coverage**:
  - `backend/tests/test_provider_switcher.py` (8 tests)
  - `backend/tests/test_provider_qualification.py` (10 tests)
- **Operational Status**: **OPERATIONAL**. Switching updates runtime configuration, invalidates client query cache, and respects exchange boundaries.
- **Documentation**: `docs/provider-switcher-and-visual-refresh.md`.

---

### Phase 6: Market Scanner & Cross-Market Analogue Discovery
- **Objectives**: Multi-factor universe scanner across Trend, Momentum, Volume, Breakout, and Analogue confluence; cross-market candidate pooling; cooperative cancellation.
- **Repository Location**:
  - Backend: `backend/app/scanner/engine.py`, `backend/app/scanner/service.py`, `backend/app/api/v1/endpoints/scanner.py`, `backend/app/models/scanner.py`
  - Migration: `006_market_scanner.py`
  - Frontend: `apps/web/app/scanner/page.tsx`
- **Test Coverage**:
  - `backend/tests/test_scanner.py` (10 tests)
- **Operational Status**: **OPERATIONAL**. Background execution runs smoothly, non-maximum suppression de-overlaps candidates, and cooperative cancellation exits cleanly within ~55 ms.
- **Documentation**: `docs/market-scanner-analogue-report.md`.

---

### Phase 7: Research Validation, Data Quality & Performance Audit
- **Objectives**: Empirical database audit; discovery and repair of lookahead and data-integrity defects; chronological walk-forward harness; baseline benchmarking.
- **Key Defects Discovered & Resolved**:
  1. *Lookahead in Broad Market Context*: `indicators.py` used `pd.merge_asof(direction="nearest")`, leaking future benchmark bars into historical vectors. Fixed to `direction="backward"`.
  2. *Incomplete Streaming Candles in Analysis*: Partial-volume bars (`is_final=False`) were distorting historical indicators. Fixed by adding `final_only=True` filter across all retrieval methods.
  3. *Corrupt NaN Close Price Ingestion*: Corrupt record (Candle ID 5781, TCS) purged from `echo_db`. Added `is_valid_candle()` enforcing strict mathematical invariants.
  4. *PostgreSQL Schema "np" Does Not Exist*: `numpy.float64` values caused database batch insertion failures. Fixed by casting to native Python primitives.
  5. *Overlapping Candidate Distortion*: Fixed `independent_matches_count` calculation to prevent redundant sample inflation.
- **Empirical Finding**: Walk-forward holdout trades totaled $N = 7$ across the universe. Statistical predictive validation was formally declared **BLOCKED / PILOT ONLY**.
- **Repository Location**: `backend/app/analysis/walk_forward.py`, `scripts/database_audit.py`, `scripts/run_walk_forward_audit.py`.
- **Test Coverage**: `backend/tests/test_validation_audit.py` (9 regression tests).
- **Operational Status**: **OPERATIONAL / VALIDATION BLOCKED**.
- **Documentation**: `docs/research-validation-report.md`.

---

### Phase 8: Continuous Prediction Validation Engine
- **Objectives**: Immutable prediction ledger, decoupled evaluation windows, cryptographic SHA-256 data hashing, Wilson score 95% confidence intervals, and automated accuracy metrics.
- **Repository Location**:
  - Models: `backend/app/models/prediction_ledger.py` (table `prediction_records`)
  - Migration: `007_prediction_validation_ledger.py`
  - Services: `backend/app/services/prediction_service.py`, `evaluator_service.py`, `validation_metrics_service.py`
  - API: `backend/app/api/v1/endpoints/predictions.py`
  - Frontend: `apps/web/app/predictions/page.tsx`
- **Test Coverage**: `backend/tests/test_prediction_validation.py` (9 tests).
- **Operational Status**: **OPERATIONAL**.
- **Documentation**: `docs/continuous-prediction-validation-report.md`.

---

### Phase 8.1: Operational Acceptance & First Prospective Run
- **Objectives**: Execute operational acceptance on live `echo_db` without assuming broker feeds or synthetic data; create bounded prospective forecasts; verify pending immutability.
- **Empirical Execution**:
  - Generated single prospective forecast on `RELIANCE` (SHA-256: `530e4e45...`).
  - Implemented duplicate prevention safeguard in `PredictionService`.
  - Executed bounded batch across 7 NSE equities (`RELIANCE`, `TCS`, `INFY`, `HDFCBANK`, `BAJAJINDEF`, `VIPCLOTHNG`, `NESTLEIND`).
  - Confirmed all 7 records remained strictly `PENDING`.
- **Operational Status**: **OPERATIONAL**. (During Mission 09 audit, verified that after 7+ days elapsed, the evaluator cleanly transitioned these historical predictions to `EXPIRED` status as required by business logic).
- **Documentation**: `docs/phase-8-1-operational-acceptance-report.md`.

---

### Post-8.1 Advancements: Phase 8.2 & Phase 8.3
- **Phase 8.2: Historical Replay & Signal Diagnostics**:
  - Replayed 1,235 daily bars across 5 NSE equities (930 simulation steps).
  - Validated all technical indicators against first-principles reference formulas.
  - Discovered that 1-day point predictions have zero linear correlation with price changes ($r = +0.0014$, Spearman $\text{IC} = +0.0287$).
  - Proved that `neutral` signals are abstentions, not zero-volatility point forecasts.
  - Documented in `docs/historical-replay-experiment-report.md` and `docs/signal-diagnostics-report.md`.
- **Phase 8.3: Multi-Horizon Analogue Experiment & Research Envelopes**:
  - Replaced 1-day point forecasts with non-parametric empirical envelopes ($P_{10}, P_{50}, P_{90}$) at 5d and 10d horizons.
  - Out-of-sample holdout coverage reached **79.03%** (matching nominal 80.0% within cluster-robust 95% CI: [73.2%, 84.8%]).
  - 10-day $P_{50}$ reduced MAE by 29 bps compared to zero-return baseline.
  - Built endpoint `GET /api/v1/instruments/{id}/research-envelopes` and `ResearchEnvelopesCard.tsx`.
  - Documented in `docs/multi-horizon-analogue-experiment-report.md` and `docs/research-envelopes-api.md`. Covered by `backend/tests/test_research_envelopes.py`.

---

## 3. Provider Reconciliation: Samco vs. Yahoo Finance

A prominent question during repository recovery is the discrepancy between the historical Samco/Yahoo switching decision and the root `README.md`'s claim of a "Yahoo-only active integration".

### Ground Truth Verification:
1. **Samco is Fully Implemented**:
   `backend/app/providers/samco_provider.py` contains 427 lines of production adapter code implementing:
   - Session authentication via `POST https://tradeapi.samco.in/session/token`.
   - Instrument search via `GET /equitySearch`.
   - Historical OHLCV candle retrieval via `GET /history/candleData`.
   - Live quote retrieval and ScripMaster CSV parsing.
2. **Provider Switcher is Fully Functional**:
   `backend/app/api/v1/endpoints/providers.py` exposes `GET /providers/active` and `POST /providers/select`. The UI `ProviderSelector.tsx` allows instant switching.
3. **The "Three-Fact Semantic Model"**:
   - *Selected Provider*: User's choice in browser `localStorage`.
   - *Active Provider*: Authoritative backend setting (`settings.ECHO_DATA_PROVIDER`).
   - *Feed Mode*: Live connection status (`REAL_TIME`, `DELAYED`, `UNAVAILABLE`).
4. **Fallback & Routing Guarantees**:
   - If Samco is selected for a NASDAQ or NYSE instrument, `CandleService` cleanly routes to Yahoo Finance with transparent provenance: `"Yahoo Finance (Global Fallback for NASDAQ)"`.
   - If Samco is selected but credentials (`SAMCO_API_KEY`, `SAMCO_API_SECRET`) are missing in `.env`, `CandleService` safely loads historical candles via Yahoo Finance with explicit disclosure: `"Yahoo Finance (Credentials Missing Fallback)"`.
5. **Why the README Stated "Yahoo-Only"**:
   The root `README.md` was authored during Prompt 3/4 before the provider spike and Phase 5 switcher were added. It was never updated to reflect subsequent phases, even though the source code and `docs/provider-switcher-and-visual-refresh.md` fully implement the multi-provider architecture.
