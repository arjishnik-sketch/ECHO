# ECHO Intelligence

**ECHO** — Evidence-driven Cross-market Historical Observation

A private, team-oriented market intelligence and historical analogue retrieval platform covering Indian (NSE, BSE) and Global (NASDAQ, NYSE) equities.

---

## Stack Overview

- **Frontend**: Next.js 14, React 18, TypeScript, Tailwind CSS, TradingView Lightweight Charts.
- **Backend**: Python 3.10+, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic.
- **Database**: PostgreSQL 16 (UTC timestamps, unique indexes, duplicate prevention).
- **Data Provider**: Pluggable provider layer with active Yahoo Finance integration (delayed 15m; personal research only).
- **Data Processing**: pandas, NumPy, httpx.
- **Testing**: pytest, pytest-asyncio, TypeScript type checking, ESLint.

---

## Repository Structure

```
ECHO/
├── apps/
│   └── web/                   # Next.js 14 Web Application
│       ├── app/               # Routes: Overview, Markets, Analogue, Signals, Backtesting, Settings
│       ├── components/        # Shell layout, TradingView Lightweight Charts
│       └── lib/               # Typed API client
├── backend/
│   ├── app/
│   │   ├── api/v1/            # API endpoints: health, markets, instruments, candles, quotes
│   │   ├── core/              # Config, settings, error definitions
│   │   ├── db/                # Engine, session, declarative base
│   │   ├── models/            # PostgreSQL SQLAlchemy models
│   │   ├── providers/         # Market data provider ABC & yfinance implementation
│   │   ├── schemas/           # Pydantic v2 validation contracts
│   │   ├── services/          # Market, instrument, and candle services
│   │   ├── analysis/          # Feature engineering (Prompt 2)
│   │   ├── analogue/          # Historical analogue matching engine (Prompt 2)
│   │   └── backtesting/       # Simulation & performance engine (Prompt 4)
│   ├── migrations/            # Alembic schema migrations
│   ├── tests/                 # Automated pytest suite
│   ├── alembic.ini
│   └── requirements.txt
├── docs/
│   ├── architecture.md        # Architecture overview & data flow
│   └── data-providers.md      # Provider evaluation, licensing, and freshness rules
├── scripts/
│   ├── run_dev.ps1            # Local full-stack launch script
│   └── run_tests.ps1          # Automated test execution script
├── docker-compose.yml         # Container configuration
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
# Set your DATABASE_URL in .env if credentials differ from default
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

Interactive API documentation will be available at:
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

### Backend Tests
```bash
# Run full pytest suite (10 test cases covering health, markets, instruments, provider, candle deduplication)
pytest -v
```

### Frontend Type-Check and Linting
```bash
cd apps/web
npm run type-check
npm run lint
npm run build
```

---

## Core API Endpoints

- `GET /api/v1/health`: Service status, PostgreSQL connectivity, provider reachability.
- `GET /api/v1/markets`: Supported exchange sessions, operating hours, timezones, and currencies.
- `GET /api/v1/instruments`: Searchable universe across NSE, BSE, NASDAQ, NYSE.
- `GET /api/v1/instruments/{instrument_id}/candles`: Real OHLCV candles with UTC timestamps, timeframe selection, and explicit data freshness metadata.
- `GET /api/v1/instruments/{instrument_id}/quote`: Latest delayed price quote snapshot.

---

## Four-Prompt Roadmap

- **Prompt 1 (Completed)**: Foundational Architecture, PostgreSQL Persistence, Alembic Migrations, Data Provider Interface, Next.js Dark Shell, Real Candle Charting, and Automated Tests.
- **Prompt 2**: Historical Analogue Engine, Feature Vectorization, Time-Warping (DTW) Distance Computation, and Forward Outcome Distributions.
- **Prompt 3**: Cross-Market Signal Generation, Macro Regime Detection, Multi-Timeframe Concordance, and Statistical Confidence Scoring.
- **Prompt 4**: Historical Backtesting Simulator, Transaction Cost Modeling, Slippage, Walk-Forward Validation, and Final Production Readiness.
