# ECHO — Real-Time Streaming & Live Indicator Engine Report (Phase 3)

**Project Root**: `D:\AI\Projects\ECHO`  
**Phase**: Phase 3 — Real-Time Streaming & Live Indicator Engine  
**Target Coverage**: NSE & BSE Cash Equities (Samco Trade API WebSocket)  
**Date**: October 2026  

---

## 1. Executive Summary

Phase 3 establishes an authorized, lifecycle-managed real-time market data streaming service and live technical indicator engine for Indian cash equities within ECHO Intelligence.

The implementation preserves all existing functionality: universe indexing, ScripMaster ingestion, historical backfilling, analogue pattern retrieval, probabilistic outcome forecasting, deterministic market signals, backtesting studio, RBAC, and the dark financial terminal user interface.

### Key Milestones Delivered
1. **Samco WebSocket Integration Protocol**: Formalized connection handling to `wss://stream.samco.in` using session tokens (`x-session-token`), structured JSON subscriptions, tick-by-tick message normalization, and duplicate suppression.
2. **Intraday Candlestick Aggregation**: Implemented `CandleAggregator` supporting `1m`, `5m`, and `15m` intervals aligned to the Asia/Kolkata regular trading session (`09:15` to `15:30` IST, Mon–Fri). Open bars are maintained with `is_final=False` and `source_type='LIVE_AGGREGATED'`, finalized on close, with zero synthetic or empty candles created.
3. **Verified Live Indicator Engine**: Built deterministic indicator calculators for SMA (20, 50, 200), EMA (12, 26, 50), RSI (14 Wilder), MACD (12, 26, 9), ATR (14), Relative Volume (20), and Session VWAP (intraday). Indicator warm-up periods are strictly enforced with transparent status tracking.
4. **Database Migration `005_realtime_streaming`**: Added `realtime_quotes` and `streaming_subscriptions` tables, and extended `ohlcv_candles` with `source_type` to distinguish live-aggregated observations from historical/delayed data.
5. **REST & Server-Sent Events (SSE) APIs**: Authenticated endpoints under `/api/v1/streaming/` (`status`, `subscriptions`, `subscribe`, `unsubscribe`, `quotes/{id}`, `quotes`, `indicators/{id}`, `events`) with RBAC enforcement.
6. **Frontend Real-Time UI**: Enhanced `Header.tsx` with honest feed status pills and built a real-time quote bar and Live Indicator Grid on the instrument detail page (`/instruments/[id]`).
7. **Strict Zero-Fabrication & Safety**: No mock ticks or fabricated prices are generated when credentials are absent or feeds disconnect. Streaming service status honestly reports `UNAVAILABLE` until real credentials and a whitelisted static IP are supplied.

---

## 2. Verified Samco WebSocket Protocol & Authentication

### Protocol Specification
Based on official Samco Trade API v3.2 / Stocknote documentation:

| Dimension | Specification |
| :--- | :--- |
| **WebSocket URL** | `wss://stream.samco.in` |
| **Transport** | Secure WebSocket over TLS (WSS) |
| **Authentication Header** | `x-session-token: <sessionToken>` passed during HTTP handshake |
| **Session Generation** | `POST https://tradeapi.samco.in/session/token` with `apiKey` and `apiSecret` |
| **Token Validity** | Valid until **08:00 IST next morning** (~24 hours) |
| **Subscription Format** | `{"streaming_type": "quote", "data": {"symbols": [{"symbol": "<token>"}]}, "request_type": "subscribe", "response_format": "json"}` |
| **Unsubscription Format** | `{"streaming_type": "quote", "data": {"symbols": [{"symbol": "<token>"}]}, "request_type": "unsubscribe", "response_format": "json"}` |
| **Data Format** | JSON packets containing LTP, OHLC, volume, and last traded time |

### Verified Message Payload Formats
The tick parser (`backend/app/streaming/parser.py`) normalizes both verbose and abbreviated JSON structures returned by the feed:
```json
{
  "symbol": "29678_NSE",
  "lastTradedPrice": 2450.50,
  "lastTradedTime": "2026-10-24 13:25:00",
  "totalTradedVolume": 1542030,
  "openPrice": 2420.00,
  "highPrice": 2460.00,
  "lowPrice": 2415.00,
  "closePrice": 2418.00,
  "changeValue": 32.50,
  "changePercentage": 1.34
}
```
All exchange timestamps (IST) are normalized to UTC datetimes. Ticks with non-positive prices ($\le 0$) or unrecognized tokens are rejected.

---

## 3. Database Schema & Migration `005_realtime_streaming`

Alembic migration `005_realtime_streaming` was applied to `echo_db`:

1. **`realtime_quotes` Table**:
   - Persists the latest verified quote for an instrument:
     - `instrument_id`: Unique integer foreign key to `instruments.id` (ON DELETE CASCADE).
     - `symbol`, `exchange_code`: String identifiers.
     - `price`: Numeric(18, 4) not null.
     - `change`, `percent_change`: Numeric price differences.
     - `volume`: BigInteger cumulative session volume.
     - `open_price`, `high_price`, `low_price`, `close_price`: Numeric session bounds.
     - `source_timestamp`: DateTime(UTC) as reported by exchange.
     - `receive_timestamp`: DateTime(UTC) recorded upon packet arrival at ECHO.
     - `provider`: String (e.g. `'samco'`).
     - `feed_status`: String (`'REAL_TIME'`, `'DELAYED'`, `'STALE'`, `'UNAVAILABLE'`).
     - `updated_at`: DateTime(UTC) tracking quote record recency.

2. **`streaming_subscriptions` Table**:
   - Tracks active instruments registered with the streaming worker:
     - `instrument_id`: Unique foreign key to `instruments.id`.
     - `symbol`, `exchange_code`, `instrument_token`.
     - `status`: String (`'ACTIVE'`, `'PAUSED'`, `'CANCELLED'`).
     - `subscribed_at`, `last_tick_at`: DateTime(UTC).

3. **`ohlcv_candles` Table Update**:
   - Added column `source_type` (`String(32)`, `nullable=False`, default `'HISTORICAL'`) to distinguish `HISTORICAL`, `DELAYED`, and `LIVE_AGGREGATED` observations.

---

## 4. Intraday Candle Aggregation & Exchange Calendar

### Asia/Kolkata Regular Session Handling
The aggregator enforces regular Indian cash equity trading hours:
- **Trading Days**: Monday through Friday (excluding weekend days).
- **Session Hours**: `09:15:00` to `15:30:00` IST (`Asia/Kolkata`).
- **Interval Bucket Alignment**:
  - `1m`: Truncated to the beginning of the minute.
  - `5m` & `15m`: Aligned relative to session open at `09:15:00` IST.

### Aggregation State Machine
```mermaid
stateDiagram-v2
    [*] --> InProgress: First tick in interval
    InProgress --> InProgress: Subsequent ticks (update High/Low/Close/Volume)
    InProgress --> Finalized: Interval advances (new bucket start)
    Finalized --> InProgress: New bar created for next bucket
    Finalized --> Finalized: Late tick arrives (adjusts High/Low safely)
```

- **Open Bars**: Maintained with `is_final=False` and `source_type="LIVE_AGGREGATED"`.
- **Closed Bars**: When a tick arrives in the next interval, the previous bar is committed with `is_final=True`.
- **Zero Synthetic Bars**: Missing intervals between trades are never backfilled with fake zero-volume bars.

---

## 5. Live Indicator Engine & Warm-Up Validation

The indicator engine (`backend/app/indicators/engine.py`) calculates supported technical indicators strictly from verified OHLCV and live tick data:

| Indicator | Mathematical Formulation | Warm-Up Requirement | Intraday / Daily |
| :--- | :--- | :--- | :--- |
| **SMA** | $\frac{1}{N} \sum_{i=0}^{N-1} C_{t-i}$ | $N$ bars (20, 50, 200) | Both |
| **EMA** | $C_t \cdot \alpha + \text{EMA}_{t-1} \cdot (1 - \alpha), \; \alpha = \frac{2}{N+1}$ | $N$ bars (12, 26, 50) | Both |
| **RSI** | $100 - \frac{100}{1 + RS}$, Wilder's smoothing | $\ge 15$ bars | Both |
| **MACD** | $\text{EMA}_{12} - \text{EMA}_{26}$, Signal = $\text{EMA}_9$, Hist = Line - Signal | $\ge 35$ bars | Both |
| **ATR** | Wilder's smoothing of $TR = \max(H-L, \|H-C_p\|, \|L-C_p\|)$ | $\ge 15$ bars | Both |
| **Relative Volume** | $\frac{V_t}{\text{mean}(V_{t-20} \dots V_{t-1})}$ | $\ge 21$ bars | Both |
| **VWAP** | $\frac{\sum (\text{Typical Price} \times V)}{\sum V}$, Typical Price = $\frac{H+L+C}{3}$ | $\ge 1$ intraday bar | Intraday Only |

### Warm-Up & Timeliness Metadata
Every response attaches:
- `warmup_status`: Boolean flags indicating whether each indicator has sufficient historical depth.
- `feed_status`: Explicit classification (`REAL_TIME` if tick latency $\le 120$s, `DELAYED` if delayed source, `STALE` if latency $> 120$s, `HISTORICAL` if EOD).
- `notes`: Explains incomplete warm-up or missing prerequisites without inventing heuristic substitute values.

---

## 6. Operational Controls & Subscription Caps

1. **Bounded Subscription Batches**:
   - The streaming manager enforces a hard ceiling of **50 concurrent instruments** (`MAX_ALLOWED_SUBSCRIPTIONS = 50`).
   - Subscription requests exceeding this quota reject overflow instruments with descriptive diagnostic messages.
2. **Role-Based Access Control (RBAC)**:
   - Subscription management (`/streaming/subscribe`, `/streaming/unsubscribe`, `/streaming/subscriptions`) requires `Analyst` or `Admin` privileges.
   - Quote and indicator viewing (`/streaming/quotes`, `/streaming/indicators`, `/streaming/status`, `/streaming/events`) requires `Viewer` privileges.
3. **Singleton Lifecycle Management**:
   - `MarketDataStreamingManager` prevents duplicate worker threads or orphaned WebSocket connections.
4. **Credential Confidentiality**:
   - `SAMCO_API_KEY`, `SAMCO_API_SECRET`, and active JWT session tokens are never logged or exposed in client responses.

---

## 7. Verification & Automated Test Results

### Pytest Backend Test Suite
Executed from repository root:
```powershell
cd D:\AI\Projects\ECHO; .\backend\.venv\Scripts\pytest -v
```
**Result**: **71 passed in 14.08s** (100% pass rate).

#### Dedicated Phase 3 Streaming Tests (`backend/tests/test_realtime_streaming.py`):
1. `test_websocket_message_parsing_samco_contract`: Verifies parsing of standard and short-key Samco WebSocket tick packets.
2. `test_malformed_and_invalid_ticks_rejection`: Confirms rejection of corrupt JSON, non-positive prices, and missing tokens.
3. `test_tick_deduplication_and_unknown_symbol`: Verifies exact duplicate ticks are skipped and unmapped symbols rejected.
4. `test_candle_interval_boundaries_and_session_calendar`: Verifies session open alignment (`09:15` IST) and interval truncation for `1m`, `5m`, and `15m`.
5. `test_candle_aggregation_and_late_ticks`: Verifies in-progress candle updates, finalization on interval advance, and safe handling of late ticks.
6. `test_deterministic_sma_and_ema`: Verifies mathematical correctness of moving average formulas against deterministic sequences.
7. `test_deterministic_rsi_wilder_smoothing`: Verifies Wilder's RSI smoothing reaches 100.0 on rising series and 0.0 on falling series.
8. `test_deterministic_macd_atr_rel_vol`: Verifies MACD, ATR, and Relative Volume calculations and warm-up requirements.
9. `test_intraday_vwap_calculation`: Verifies intraday Volume Weighted Average Price calculation against manual mathematical baseline.
10. `test_stale_data_detection_and_honest_feed_labels`: Verifies that ticks older than 120 seconds are classified as `STALE`.
11. `test_subscription_limit_cap_and_credential_safety`: Confirms that missing credentials safely set the state to `UNAVAILABLE` without network calls.
12. `test_streaming_api_endpoints`: Verifies `/status`, `/subscriptions`, `/subscribe`, and `/indicators` REST routes.

### Next.js Frontend Production Build
Executed from `apps/web`:
```powershell
cd D:\AI\Projects\ECHO\apps\web; npm run build
```
**Result**: Clean compilation with 0 TypeScript or linting errors across all 11 routes:
```
Route (app)                              Size     First Load JS
┌ ○ /                                    4.9 kB          102 kB
├ ○ /_not-found                          873 B          88.2 kB
├ ○ /analogue                            7 kB           94.3 kB
├ ○ /backtesting                         6.32 kB        93.6 kB
├ ○ /forecast                            6.19 kB        93.5 kB
├ ƒ /instruments/[id]                    4.65 kB         155 kB
├ ○ /markets                             2.92 kB         153 kB
├ ○ /settings                            5.02 kB        95.3 kB
├ ○ /signals                             3.43 kB        93.7 kB
└ ○ /universe                            5.15 kB        95.4 kB
+ First Load JS shared by all            87.3 kB
```

---

## 8. Actual Connection-Test Results & Readiness Diagnostic

A live connection probe was executed against the configured local environment:
```powershell
.\backend\.venv\Scripts\python.exe -c "from backend.app.streaming.manager import MarketDataStreamingManager; mgr = MarketDataStreamingManager.get_instance(); status = mgr.get_status(); print('State:', status.state.value); print('Credentials Configured:', status.credentials_configured); print('Diagnostic Message:', status.message)"
```

### Actual Output
```
State: UNAVAILABLE
Credentials Configured: False
Diagnostic Message: Samco credentials missing (SAMCO_API_KEY / SAMCO_API_SECRET not set in environment). Streaming service unavailable; no fake ticks will be generated.
```

### Operational Prerequisites to Activate Live Streaming
To transition from `UNAVAILABLE` to `CONNECTED`:
1. **Supply Credentials**: Add `SAMCO_API_KEY` and `SAMCO_API_SECRET` to `.env`.
2. **Whitelist Public IP**: Register the host's public IP address in the Samco Trade API dashboard (`tradeapi.samco.in/app/login`).
3. **Execute Bounded Subscription**: Issue a `POST /api/v1/streaming/subscribe` with a small batch of instruments (e.g. 5 instruments).

---

## 9. Operating Guide: Commands & API Usage

### Step 1: Run Database Migrations
Ensure PostgreSQL `echo_db` is migrated to revision `005_realtime_streaming`:
```powershell
cd D:\AI\Projects\ECHO\backend
.\.venv\Scripts\alembic upgrade head
```

### Step 2: Check Streaming Status via REST API
```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/streaming/status" -Method GET -Headers @{"X-ECHO-ROLE"="viewer"}
```

### Step 3: Subscribe to Bounded Instruments (e.g. Instrument ID 1)
```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/streaming/subscribe" `
  -Method POST `
  -ContentType "application/json" `
  -Headers @{"X-ECHO-ROLE"="analyst"} `
  -Body '{"instrument_ids": [1]}'
```

### Step 4: Inspect Live Technical Indicators
```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/streaming/indicators/1?timeframe=1d" `
  -Method GET `
  -Headers @{"X-ECHO-ROLE"="viewer"}
```

### Step 5: Start Local Development Servers
```powershell
# Backend (Terminal 1)
cd D:\AI\Projects\ECHO\backend
.\.venv\Scripts\uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload

# Frontend (Terminal 2)
cd D:\AI\Projects\ECHO\apps\web
npm run dev
```
Navigate to `http://127.0.0.1:3000/instruments/1` to view verified quotes, timeliness badges, and the Live Indicator Engine.
