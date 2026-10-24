# ECHO Intelligence

**ECHO** — Evidence-driven Cross-market Historical Observation

A private, team-oriented market intelligence, historical analogue retrieval, and backtesting platform covering Indian (**NSE**, **BSE**) and Global (**NASDAQ**, **NYSE**) equities.

---

## Stack Overview

- **Frontend**: Next.js 14 (App Router), React 18, TypeScript, Tailwind CSS, TradingView Lightweight Charts, Lucide Icons.
- **Backend**: Python 3.10+, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic.
- **Database**: PostgreSQL 16 (UTC timestamps, unique indexes, deduplication, persistent analogue and backtest runs).
- **Data Provider**: Pluggable provider layer with active Yahoo Finance integration (delayed 15m; personal research tier only).
- **Data Processing & Analytics**: pandas, NumPy, httpx.
- **Testing**: pytest (40 passing unit/integration tests), TypeScript type check (`tsc --noEmit`), ESLint (`next lint`).
- **Security & RBAC**: Header/Bearer API key authentication, role-based authorization (`admin`, `analyst`, `viewer`), readiness probe (`/ready`), audit logging.

---

## Repository Structure

```
ECHO/
├── apps/
│   └── web/                   # Next.js 14 Web Application
│       ├── app/
│       │   ├── page.tsx               # 1. Overview Dashboard
│       │   ├── markets/page.tsx       # 2. Markets & Instrument Universe
│       │   ├── instruments/[id]/      # 3. Dedicated Instrument Deep Dive & Chart
│       │   ├── analogue/page.tsx      # 4. Analogue Explorer
│       │   ├── forecast/page.tsx      # 5. Forward Outcome Distributions & Wilson CIs
│       │   ├── signals/page.tsx       # 6. Cross-Market Deterministic Signals
│       │   ├── backtesting/page.tsx   # 7. Walk-Forward Backtest Studio
│       │   └── settings/page.tsx      # 8. System Diagnostics, RBAC & Coverage
│       ├── components/        # Sidebar, Header, CandleChart (TradingView)
│       └── lib/               # Typed API client
├── backend/
│   ├── app/
│   │   ├── api/v1/            # API endpoints: health, ready, markets, instruments, candles, analogue, signals, backtesting
│   │   ├── core/              # Config, settings, error definitions, RBAC security & audit logging
│   │   ├── db/                # Engine, session, declarative base
│   │   ├── models/            # SQLAlchemy models: DataSource, MarketSession, Instrument, OHLCVCandle, AnalogueRun, BacktestRun
│   │   ├── providers/         # Market data provider ABC & yfinance implementation
│   │   ├── schemas/           # Pydantic v2 validation contracts
│   │   ├── services/          # Market, instrument, and candle services
│   │   ├── analysis/          # Scale-invariant feature extraction & technical indicators
│   │   ├── analogue/          # Deterministic analogue matching engine & outcome distributions
│   │   ├── signals/           # Versioned deterministic signal engine (v1.0.0)
│   │   └── backtesting/       # Walk-forward backtesting simulator with slippage & commission modeling
│   ├── migrations/            # Alembic schema migrations (001, 002, 003)
│   ├── tests/                 # 40 automated pytest tests
│   ├── alembic.ini
│   └── requirements.txt
├── docs/
│   ├── architecture.md        # Architecture overview & data flow
│   └── data-providers.md      # Provider evaluation, licensing, and freshness rules
├── scripts/
│   ├── run_dev.ps1            # Local full-stack launch script
│   └── run_tests.ps1          # Automated test execution script
├── docker-compose.yml         # Local container orchestration
└── .env.example               # Environment variables specification
```

---

## Quickstart

### 1. Prerequisites
- Python 3.10+
- Node.js 18+ (Node 20+ recommended)
- PostgreSQL 16+ running locally on port 5432 (or via Docker)

### 2. Configure Environment
```bash
cp .env.example .env
# Verify your DATABASE_URL in .env (e.g. postgresql://postgres:password@localhost:5432/echo_db)
```

### 3. Backend Setup
```bash
# Create and activate virtual environment
python -m venv backend/.venv
.\backend\.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r backend/requirements.txt

# Run database migrations
alembic -c backend/alembic.ini upgrade head

# Start FastAPI server
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
```

Interactive API documentation:
- Swagger UI: `http://localhost:8000/api/v1/docs`
- ReDoc: `http://localhost:8000/api/v1/redoc`

### 4. Frontend Setup
```bash
cd apps/web
npm install
npm run dev
```
Open `http://localhost:3000` in your browser.

---

## Verification & Automated Tests

### Full Backend Pytest Suite
```bash
cd D:\AI\Projects\ECHO
.\backend\.venv\Scripts\pytest -v
```
**Result**: 40 passed in ~5 seconds across:
- Health & Readiness Probes (`test_health.py`, `test_security.py`)
- Markets & Instrument Universe (`test_markets.py`, `test_instruments.py`)
- Market Data Integrity & Freshness (`test_candles.py`, `test_provider.py`)
- Scale-Invariant Feature Extraction (`test_features.py`)
- Deterministic Analogue Retrieval & Leakage Controls (`test_analogue_engine.py`, `test_analogue_api.py`)
- Rule-Based Signal Synthesis (`test_signals.py`)
- Walk-Forward Strategy Backtester (`test_backtesting.py`)

### Frontend Verification
```bash
cd apps/web
npm run type-check   # tsc --noEmit (0 errors)
npm run lint         # next lint (0 warnings, 0 errors)
npm run build        # next build (production build, 10 static/dynamic routes compiled)
```

---

## Core API Endpoints

### Health, Telemetry & Security
- `GET /api/v1/health`: Service status, PostgreSQL connectivity, active provider.
- `GET /api/v1/ready`: Kubernetes / orchestration readiness probe.

### Markets & Data
- `GET /api/v1/markets`: Supported exchange sessions, operating hours, timezones, and currencies.
- `GET /api/v1/instruments`: Searchable universe across NSE, BSE, NASDAQ, NYSE.
- `GET /api/v1/instruments/{id}/candles`: Real OHLCV candles with UTC timestamps, timeframe selection, and explicit data freshness metadata (`delayed_15m`).
- `GET /api/v1/instruments/{id}/quote`: Latest delayed price quote snapshot.

### Historical Analogue Engine
- `GET /api/v1/instruments/{id}/analysis`: Scale-invariant feature vector at current market state.
- `GET /api/v1/instruments/{id}/analogues`: Top-K closest historical analogue matches with distance, similarity, and post-match trajectories.
- `GET /api/v1/instruments/{id}/forecast`: Multi-horizon forward return distributions (T+1, T+5, T+10, T+20), MFE/MAE excursions, and Wilson score 95% confidence intervals.
- `GET /api/v1/analogues/{run_id}`: Stored historical analogue run inspection.

### Explainable Signals
- `GET /api/v1/signals`: Universe-wide deterministic signals with multi-timeframe concordance, evidence breakdown, and invalidation criteria.
- `GET /api/v1/instruments/{id}/signal`: Single-instrument signal payload with rule version `v1.0.0`.

### Walk-Forward Backtesting
- `POST /api/v1/backtesting/run`: Execute walk-forward simulation with explicit fees, slippage, and performance KPIs.
- `GET /api/v1/backtesting/runs`: List historical backtest runs.
- `GET /api/v1/backtesting/runs/{run_id}`: Detailed backtest report with trade records and equity curve points.

---

## Non-Fabrication Policy

ECHO operates strictly on transparent market data contracts. Under the current free personal research tier via Yahoo Finance, equity quotes and intraday candles are subject to a mandatory 15-minute dissemination delay. Historical end-of-day candles are finalized post-settlement. **No synthetic or fabricated market prices are ever generated or disguised as live feeds.** Synthetic fixtures exist strictly in isolated automated unit tests and are explicitly labelled as synthetic.
