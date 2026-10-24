# ECHO Intelligence — Architecture Overview

ECHO (Evidence-driven Cross-market Historical Observation) is a private, team-oriented market analysis platform covering Indian (NSE, BSE) and Global (NASDAQ, NYSE) equities.

The core differentiator is **Historical Analogue Retrieval**: rather than treating price movement as an unpredictable continuous time series or relying on black-box neural forecasters, ECHO vectorizes market setups, queries a high-dimensional index of historical price action, isolates historically similar market conditions, and calculates empirical forward outcome distributions.

---

## 1. System Topology

```
+-----------------------------------------------------------------------------------+
|                              ECHO Frontend (Next.js 14)                            |
|  - Dark-First Institutional Shell                                                |
|  - TradingView Lightweight Charts (Candlesticks + Volume Histograms)               |
|  - Navigation: Overview | Markets | Analogue Explorer | Signals | Backtesting    |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          | HTTP / REST (CORS Restricted)
                                          v
+-----------------------------------------------------------------------------------+
|                                FastAPI Backend (Python)                           |
|  - App Router: /api/v1/{health, markets, instruments, candles, quotes}            |
|  - Pydantic v2 Type-Safe Contracts & Validation Envelopes                         |
|  - Custom Exception Hierarchy (EchoException, ResourceNotFound, ProviderUnavailable)|
+-------------------+-----------------------------------------+---------------------+
                    |                                         |
     SQLAlchemy 2.0 |                                         | Data Provider ABC
                    v                                         v
+-----------------------------------+     +-----------------------------------------+
|     PostgreSQL Persistence        |     |      Market Data Provider Factory        |
|  - data_sources                   |     |  - YahooFinanceProvider (Active)        |
|  - market_sessions                |     |    * Delayed 15m (Personal Research)   |
|  - instruments                    |     |    * NSE, BSE, NASDAQ, NYSE, AMEX       |
|  - ohlcv_candles                  |     |  - Pluggable Interface for Enterprise   |
|    * (inst_id, timeframe, ts) UQ  |     |    Feeds (Polygon, Tiingo, Direct Feed) |
|    * UTC Normalization            |     +-----------------------------------------+
+-----------------------------------+
```

---

## 2. Core Architectural Pillars

### A. Strict Data Provenance & Anti-Hallucination
1. **Zero Synthetic Production Data**: No mock market prices, synthetic tickers, or fake candles are permitted in production paths.
2. **Explicit Delay & Freshness Disclosures**: If a feed has dissemination latency (e.g., Yahoo Finance 15-minute delay), the API returns `data_freshness: "delayed_15m"` and `is_live_feed: false`. Delayed data is never falsely advertised as real-time.
3. **Isolated Test Fixtures**: Synthetic fixtures are restricted strictly to isolated unit tests (e.g. duplicate detection and edge case testing).

### B. Normalized UTC Temporal Storage
1. All candlestick timestamps are ingested, converted, and stored as timezone-aware UTC timestamps (`TIMESTAMP WITH TIME ZONE`).
2. Exchange-native timezones (`Asia/Kolkata` for NSE/BSE, `America/New_York` for NASDAQ/NYSE) are retained in metadata to preserve session alignment.

### C. Database Concurrency & Deduplication
Candlestick records in `ohlcv_candles` enforce a unique constraint across:
```sql
UNIQUE (instrument_id, timeframe, timestamp)
```
Ingestion pipelines utilize PostgreSQL `ON CONFLICT (instrument_id, timeframe, timestamp) DO UPDATE` to guarantee idempotency and prevent duplicate records.

---

## 3. Directory Structure

```
ECHO/
├── apps/
│   └── web/                   # Next.js 14 Frontend Application
│       ├── app/               # App Router pages (Overview, Markets, Analogue, etc.)
│       ├── components/        # Shell, Navigation, TradingView CandleChart
│       ├── lib/               # Typed API client
│       └── package.json
├── backend/
│   ├── app/
│   │   ├── api/v1/            # FastAPI API v1 endpoints
│   │   ├── core/              # Config, settings, error definitions
│   │   ├── db/                # SQLAlchemy session, engine, declarative base
│   │   ├── models/            # SQLAlchemy database models
│   │   ├── providers/         # Market data provider ABC & implementations
│   │   ├── schemas/           # Pydantic request/response schemas
│   │   ├── services/          # Business logic (market, instrument, candle)
│   │   ├── analysis/          # Feature engineering (Prompt 2)
│   │   ├── analogue/          # Pattern matching & distance metrics (Prompt 2)
│   │   └── backtesting/       # Simulation engine (Prompt 4)
│   ├── migrations/            # Alembic database migrations
│   ├── tests/                 # Pytest test suite
│   ├── alembic.ini
│   └── requirements.txt
├── docs/                      # Architecture, provider contracts, guides
├── scripts/                   # Local execution scripts
├── docker-compose.yml         # Container orchestration
└── .env.example               # Environment variables template
```
