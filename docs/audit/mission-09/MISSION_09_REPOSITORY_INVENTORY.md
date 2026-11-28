# ECHO Intelligence — Mission 09: Repository Inventory
**Complete Source Code, Endpoint, Schema & Dependency Audit**

**Project**: ECHO Intelligence  
**Audit Date**: November 28, 2026  
**Local Project Root**: `D:\AI\Projects\ECHO`  
**Git Commit**: `f9a6c90` (`feat(envelopes): integrate multi-horizon research envelopes into API and UI`)

---

## 1. Top-Level Directory Tree

```text
D:\AI\Projects\ECHO\
├── .env                              # Local runtime environment file (excluded from git)
├── .env.example                      # Complete environment configuration template
├── .gitignore                        # Git exclusion rules (venv, node_modules, .env, caches)
├── docker-compose.yml                # Multi-container orchestration (PostgreSQL 16, Backend, Web)
├── pytest.ini                        # Pytest configuration (pythonpath = .)
├── README.md                         # Project overview (early artifact; see divergence note)
│
├── apps/
│   └── web/                          # Next.js 14 App Router Frontend (TypeScript, Tailwind)
│       ├── app/                      # 12 Page routes and layouts
│       ├── components/               # 20+ Financial terminal UI components
│       ├── context/                  # React contexts (ProviderContext)
│       ├── lib/                      # Typed API client and math utilities
│       ├── package.json              # Web dependencies (Next 14.2, React 18, Lightweight-charts)
│       ├── tsconfig.json             # Strict TypeScript configuration
│       └── tailwind.config.js        # Institutional dark midnight theme tokens
│
├── backend/
│   ├── alembic.ini                   # Database migration tool configuration
│   ├── Dockerfile                    # Python 3.10 production container specification
│   ├── requirements.txt              # Backend dependencies (FastAPI, SQLAlchemy, Pandas, etc.)
│   ├── app/                          # Core application package
│   │   ├── analogue/                 # Analogue matching engine, outcomes, research envelopes
│   │   ├── analysis/                 # Scale-invariant feature extraction, indicators, walk-forward
│   │   ├── api/v1/                   # 11 REST API endpoint routers
│   │   ├── backtesting/              # Walk-forward simulation engine with friction modeling
│   │   ├── core/                     # Config, security, errors, RBAC, audit logging
│   │   ├── db/                       # SQLAlchemy engine, session factory, base models
│   │   ├── indicators/               # Technical indicator engine (SMA, EMA, RSI, MACD, ATR, VWAP)
│   │   ├── models/                   # 10 SQLAlchemy ORM models
│   │   ├── providers/                # Pluggable provider layer (Yahoo, Samco, Breeze)
│   │   ├── scanner/                  # Market scanner condition evaluator & service
│   │   ├── schemas/                  # Pydantic v2 validation contracts
│   │   ├── services/                 # Business logic services (Candle, Instrument, Prediction, etc.)
│   │   ├── signals/                  # Deterministic rule-based signal engine (v1.0.0)
│   │   ├── streaming/                # WebSocket connection manager, tick aggregator, parser
│   │   └── main.py                   # FastAPI application factory and lifecycle hooks
│   ├── migrations/                   # Alembic migration scripts
│   │   ├── env.py                    # Migration execution environment
│   │   └── versions/                 # 7 versioned migration files (001 to 007)
│   └── tests/                        # 19 automated pytest test suites (119 test cases)
│
├── DELIVERABLES/
│   └── MISSION_09/                   # Mission 09 audit deliverables directory
│       ├── CHECKSUMS/                # Cryptographic checksum files
│       ├── EVIDENCE/                 # Sanitized raw outputs and dumps
│       ├── MANIFEST/                 # Complete file manifest
│       ├── REPORTS/                  # 8 comprehensive audit reports
│       ├── TEST_RESULTS/             # Automated test logs and benchmarks
│       └── MISSION_09_COMPLETE.zip   # Final shareable package
│
├── docs/                             # 15+ Engineering reports and design specifications
│   ├── architecture.md               # Core architecture overview
│   ├── continuous-prediction-validation-report.md  # Phase 8 report
│   ├── data-providers.md             # Provider evaluations and licensing
│   ├── historical-replay-experiment-report.md      # Historical replay report
│   ├── live-data-acceptance-report.md# Phase 4 report
│   ├── market-scanner-analogue-report.md           # Phase 6 report
│   ├── multi-horizon-analogue-experiment-report.md # Phase 8.3 report
│   ├── phase-8-1-operational-acceptance-report.md  # Phase 8.1 report
│   ├── provider-qualification.md     # Phase 1 spike report
│   ├── provider-switcher-and-visual-refresh.md     # Phase 5 report
│   ├── realtime-streaming-report.md  # Phase 3 report
│   ├── research-envelopes-api.md     # Research envelopes API guide
│   ├── research-validation-report.md # Phase 7 validation report
│   ├── signal-diagnostics-report.md  # Signal diagnostics report
│   ├── universe-indexing-report.md   # Phase 2 universe indexing report
│   └── audit/mission-09/             # Mission 09 repository copy of audit reports
│
└── scripts/                          # Operational and research execution scripts
    ├── database_audit.py             # Empirical database data quality script
    ├── run_dev.ps1                   # Local full-stack launch script
    ├── run_historical_replay_experiment.py # 5-stock historical replay execution
    ├── run_multi_horizon_experiment.py     # Multi-horizon envelope experiment
    ├── run_performance_benchmark.py  # Latency and throughput benchmark
    ├── run_signal_diagnostics.py     # Signal diagnostic scoring script
    ├── run_tests.ps1                 # Full test suite runner
    └── run_walk_forward_audit.py     # Chronological walk-forward test harness
```

---

## 2. Backend FastAPI Endpoint Inventory

The backend exposes **37 distinct REST endpoints** organized across 11 feature routers:

### Health, Probes & Security
- `GET /api/v1/health` — Service health, PostgreSQL connectivity, active provider.
- `GET /api/v1/ready` — Orchestration readiness probe (database + provider check).

### Markets & Universe
- `GET /api/v1/markets` — Supported exchange sessions, operating hours, timezones (`Asia/Kolkata`, `America/New_York`).
- `GET /api/v1/markets/{code}` — Detailed market configuration and active session status.
- `GET /api/v1/instruments` — Searchable universe with exchange and asset filters.
- `GET /api/v1/instruments/{id}` — Instrument profile, token, provider ticker.
- `GET /api/v1/instruments/{id}/candles` — OHLCV candles with timeframe, provider query parameter, and data freshness metadata.
- `GET /api/v1/instruments/{id}/quote` — Latest price quote snapshot.
- `GET /api/v1/instruments/{id}/analysis` — Scale-invariant feature vector at current market state.

### Historical Analogue Engine & Research Envelopes
- `GET /api/v1/instruments/{id}/analogues` — Top-K closest historical analogue matches with trajectories.
- `GET /api/v1/instruments/{id}/forecast` — Multi-horizon forward return distributions and Wilson score CIs.
- `GET /api/v1/instruments/{id}/research-envelopes` — Non-parametric empirical multi-horizon return envelopes ($P_{10}, P_{50}, P_{90}$).
- `GET /api/v1/analogues/{run_id}` — Stored historical analogue run inspection.
- `GET /api/v1/analogues/cross-market` — Multi-instrument analogue candidate discovery.

### Explainable Deterministic Signals
- `GET /api/v1/signals` — Universe-wide deterministic signals with confluence scoring.
- `GET /api/v1/instruments/{id}/signal` — Single-instrument signal payload with rule version `v1.0.0`.

### Walk-Forward Backtesting Studio
- `POST /api/v1/backtesting/run` — Run walk-forward backtest simulation with explicit fees and slippage.
- `GET /api/v1/backtesting/runs` — List historical backtest runs.
- `GET /api/v1/backtesting/runs/{run_id}` — Detailed backtest run report with equity curve points and trade ledger.

### Data Provider Management & Switcher
- `GET /api/v1/providers` — List all registered market data providers and capabilities.
- `GET /api/v1/providers/active` — Active provider status, feed mode, and credential status.
- `POST /api/v1/providers/select` — Authoritatively switch backend provider (`samco`, `yfinance`, `breeze`).

### Universe Management & Backfill
- `GET /api/v1/universe/summary` — Universe instrument counts by exchange and asset class.
- `POST /api/v1/universe/import` — Import instrument master CSV / ScripMaster.
- `GET /api/v1/universe/jobs` — List background backfill and import jobs.
- `POST /api/v1/universe/backfill` — Trigger resumable historical candle backfill.

### Real-Time Streaming & Indicators
- `GET /api/v1/streaming/status` — WebSocket feed status and active subscriptions.
- `GET /api/v1/streaming/indicators/{id}` — Live indicators (SMA, EMA, RSI, MACD, VWAP) computed from streaming ticks.
- `GET /api/v1/streaming/ticks/{id}` — Recent raw tick cache.

### Market Scanner
- `POST /api/v1/scanner/run` — Initiate asynchronous universe market scan.
- `GET /api/v1/scanner/runs` — List recent scanner runs.
- `GET /api/v1/scanner/runs/{run_id}` — Scanner run status and summary statistics.
- `POST /api/v1/scanner/runs/{run_id}/cancel` — Cooperative cancellation of running scan.
- `GET /api/v1/scanner/results` — Query filtered scanner match results.
- `GET /api/v1/scanner/coverage` — Universe coverage and indicator readiness breakdown.

### Continuous Prediction Validation Ledger
- `POST /api/v1/predictions` — Create single prospective prediction with cryptographic input hash.
- `POST /api/v1/predictions/batch` — Bounded prospective prediction batch generation with duplicate prevention.
- `GET /api/v1/predictions` — Query prediction ledger records with status/horizon filters.
- `GET /api/v1/predictions/{id}` — Full prospective prediction audit record and evidence snapshot.
- `POST /api/v1/predictions/evaluate` — Idempotent outcome evaluation against finalized post-settlement candles.
- `GET /api/v1/predictions/metrics/summary` — Aggregate directional accuracy and Wilson score CIs.
- `GET /api/v1/predictions/evaluator/health` — Evaluator daemon health, pending count, overdue count.

---

## 3. Database Schema & Migration Inventory

PostgreSQL 16 database (`echo_db`) tracked via Alembic:

| Table Name | Purpose | Primary Key | Key Foreign Keys & Indexes |
| :--- | :--- | :--- | :--- |
| `alembic_version` | Migration state tracker | `version_num` | Head: `007_prediction_validation_ledger` |
| `markets` | Exchange definitions & hours | `id` (int) | `exchange_code` (unique) |
| `data_sources` | Provider metadata & tier rules | `id` (int) | `code` (unique) |
| `instruments` | Universe master repository | `id` (int) | `symbol`, `exchange_code`, `instrument_token`, `provider_ticker` |
| `ohlcv_candles` | Historical & live price bars | `id` (bigint) | Unique: `(instrument_id, timeframe, timestamp)`. Index on `(instrument_id, timeframe, is_final)` |
| `analogue_runs` | Persisted analogue retrieval runs | `id` (str) | `instrument_id`, `created_at` |
| `backtest_runs` | Persisted walk-forward simulations | `id` (str) | `instrument_id`, `strategy_name`, `created_at` |
| `instrument_backfill_status` | Resumable backfill checkpoints | `id` (int) | Unique: `(instrument_id, timeframe, provider_source)` |
| `universe_jobs` | Background job execution log | `id` (str) | `job_type`, `status`, `created_at` |
| `universe_import_runs` | ScripMaster import history | `id` (str) | `exchange`, `status`, `started_at` |
| `scanner_runs` | Market scan execution headers | `id` (str) | `status`, `exchange`, `created_at` |
| `scanner_results` | Individual matched scan records | `id` (str) | `run_id`, `instrument_id`, `composite_score` |
| `prediction_records` | Immutable prediction ledger | `id` (str) | Unique: `(instrument_id, forecast_horizon, prediction_engine_version, input_candle_timestamp)`. Index on `(status, earliest_evaluation_time)` |

### Alembic Migration History
1. `001_initial_schema.py` — Markets, data sources, instruments, candles.
2. `002_analogue_runs.py` — Analogue run persistence.
3. `003_backtest_runs.py` — Backtesting run persistence.
4. `004_universe_indexing.py` — Universe backfill status, jobs, import runs.
5. `005_realtime_streaming.py` — Streaming subscription tables and live candles.
6. `006_market_scanner.py` — Scanner run and result tables.
7. `007_prediction_validation_ledger.py` — Prediction ledger (`prediction_records`).

---

## 4. Frontend Application Inventory (Next.js 14)

### Page Routes (`apps/web/app/`)
1. `/` (`page.tsx`) — Overview dashboard with system telemetry, market status, and active feed badges.
2. `/markets` (`markets/page.tsx`) — Markets explorer, exchange calendars, and multi-symbol charts.
3. `/instruments/[id]` (`instruments/[id]/page.tsx`) — Dedicated instrument deep-dive, TradingView chart, live indicators, multi-horizon research envelopes card.
4. `/analogue` (`analogue/page.tsx`) — Historical analogue pattern matcher, trajectory visualizer, envelope summary.
5. `/forecast` (`forecast/page.tsx`) — Forward return outcome distributions, Wilson score confidence intervals.
6. `/signals` (`signals/page.tsx`) — Deterministic cross-market signals, multi-factor confluence breakdown.
7. `/backtesting` (`backtesting/page.tsx`) — Walk-forward backtesting studio, equity curves, trade logs.
8. `/universe` (`universe/page.tsx`) — Universe indexing status, ScripMaster importer, backfill progress.
9. `/scanner` (`scanner/page.tsx`) — Market scanner control panel, condition filters, cross-market discovery.
10. `/predictions` (`predictions/page.tsx`) — Continuous prediction validation dashboard, accuracy tracking, audit modal.
11. `/settings` (`settings/page.tsx`) — Diagnostics, provider switcher, credentials status, Samco runbook.
12. `/_not-found` — Standard 404 handler.

### Key Components (`apps/web/components/`)
- `CandleChart.tsx` — TradingView Lightweight Charts integration with volume histogram and dark theme.
- `ProviderSelector.tsx` — Institutional header popover with Three-Fact status matrix.
- `MarketStatusBadge.tsx` — Live IST exchange calendar (`Asia/Kolkata` 09:15–15:30).
- `DataProvenanceBadge.tsx` — Data source, freshness mode, and latency attribution pill.
- `ResearchEnvelopesCard.tsx` — Visualizer for $P_{10}, P_{50}, P_{90}$ multi-horizon return envelopes.
- `MovementBadge.tsx` — Tabular numeral price movement pill.
- `Header.tsx` & `Sidebar.tsx` — Responsive navigation and system telemetry strip.
