# ECHO — NSE/BSE Universe Indexing & Historical Backfill Report (Phase 2)

**Project Root**: `D:\AI\Projects\ECHO`  
**Phase**: Phase 2 — Universe Indexing & Resumable Historical Backfill  
**Target Coverage**: NSE Cash Equities (primary) and BSE Cash Equities (secondary)  
**Date**: October 2026  

---

## 1. Executive Summary

Phase 2 establishes a production-grade, resumable instrument-universe ingestion and historical OHLCV backfill pipeline for Indian equities within ECHO Intelligence. 

The implementation preserves all existing provider abstractions (`BaseMarketDataProvider`, `SamcoTradeApiProvider`, `BreezeApiProvider`, `YahooFinanceProvider`), authentication and RBAC (`admin`, `analyst`, `viewer`), the dark terminal UI, and existing analogue analysis and backtesting modules.

### Key Milestones Delivered
1. **Instrument Master Ingestion Service**: Automated ingestion of the official Samco `ScripMaster.csv`, with strict schema validation, robust cash-equity filtering (`nse_cm`, `bse_cm`, `EQ`), trading symbol cleanup, and idempotent PostgreSQL upserts preserving internal instrument IDs.
2. **Resumable Backfill Engine**: Checkpoint-based historical candle ingestion worker with mathematical OHLCV invariant validation ($H \ge L$, $H \ge O$, $H \ge C$, $L \le O$, $L \le C$, $V \ge 0$), provider readiness gates, exponential backoff on HTTP 429 rate-limiting, and dead-letter tracking.
3. **Database Schema & Migrations**: Alembic migration `004_universe_indexing.py` adding `universe_import_runs`, `instrument_backfill_statuses`, and `universe_jobs` tables alongside expanded `instruments` metadata.
4. **REST API Endpoints**: Production endpoints under `/api/v1/universe/` (`status`, `import`, `backfill`, `jobs`, `jobs/{id}`) with role-based access control.
5. **Institutional Dark Terminal UI**: Dedicated `/universe` dashboard in Next.js with real-time universe metrics, progress bars, job execution tables, provider readiness cards, and modal triggers.
6. **Zero-Fabrication & Strict Verification**: Zero synthetic candles or fabricated prices in production paths; 59 automated backend tests passing; 11/11 Next.js routes cleanly compiled with TypeScript type checks passing.

---

## 2. Actual Samco ScripMaster Schema & Mapping Rules

### Source Discovery & Verification
Through inspection of official documentation and endpoints, the authentic Samco ScripMaster CSV download was determined to reside at:
```
https://developers.stocknote.com/doc/ScripMaster.csv
```
*(Alternative documentation URLs such as `https://docs-tradeapi.samco.in/ScripMaster.csv` serve VitePress documentation SPAs rather than raw CSV data).*

### Verified File Structure
The CSV contains exactly 11 comma-delimited columns:
```csv
exchange,exchangeSegment,symbolCode,tradingSymbol,name,lastPrice,instrument,lotSize,strikePrice,expiryDate,tickSize
```

### Segment & Equity Filtering Rules
To guarantee that derivatives, commodities, indices, and currency contracts are safely excluded while preserving cash equities, the following ingestion criteria are strictly enforced:

| Column | Cash Equity Criterion | Action on Non-Match |
| :--- | :--- | :--- |
| `exchangeSegment` | Must equal `'nse_cm'` (NSE Capital Market) or `'bse_cm'` (BSE Capital Market) | Rejected & counted in `records_rejected` (e.g. `nse_fo`, `bse_fo`, `cde_fo`, `mcx_fo`) |
| `instrument` | Must equal `'EQ'` | Rejected & counted in `records_rejected` (e.g. `OPTIDX`, `FUTIDX`, `FUTSTK`, `OPTSTK`) |
| `tradingSymbol` | Must not be null or empty | Rejected |

### Symbol Normalization & Provider Ticker Mapping
Indian exchange trading symbols in the scrip master carry series suffixes (e.g. `BAJAJINDEF-EQ`, `RELIANCE-EQ`, `VIPCLOTHNG-EQ`, `SATTVAENGG-SM`). The ingestion service extracts:
- `symbol`: The clean base ticker (e.g. `BAJAJINDEF`) obtained by splitting on hyphen (`-`).
- `trading_symbol`: The full exchange trading symbol (`BAJAJINDEF-EQ`).
- `instrument_token`: Samco's unique symbol code (e.g. `29678_NSE`).
- `provider_ticker`: Mapped to exchange conventions for research and fallbacks:
  - NSE: `{clean_symbol}.NS` (e.g. `RELIANCE.NS`)
  - BSE: `{clean_symbol}.BO` (e.g. `500325.BO`)
- `tick_size` & `lot_size`: Parsed into numeric types with zero fallbacks if missing.

---

## 3. Database Schema & Idempotent Upsert Strategy

### Migration `004_universe_indexing.py`
Alembic migration `004_universe_indexing` applies the following extensions to `echo_db`:

1. **`instruments` Table Extension**:
   - `instrument_token` (VARCHAR 64, nullable, indexed): Provider-specific numeric or alphanumeric token.
   - `trading_symbol` (VARCHAR 64, nullable): Native exchange symbol.
   - `lot_size` (INTEGER, default 1).
   - `tick_size` (NUMERIC(8, 4), default 0.05).
   - `exchange_segment` (VARCHAR 32, default 'cash').
   - `listing_status` (VARCHAR 32, default 'ACTIVE').

2. **`universe_import_runs` Table**:
   - Tracks every ScripMaster import batch: `id` (UUID), `source_file`, `status` (`RUNNING`, `COMPLETED`, `FAILED`), `records_read`, `records_inserted`, `records_updated`, `records_rejected`, `error_message`, `started_at`, `completed_at`.

3. **`instrument_backfill_statuses` Table**:
   - Tracks per-instrument, per-timeframe historical synchronization:
   - Foreign key `instrument_id -> instruments.id` (ON DELETE CASCADE).
   - Unique constraint: `uq_backfill_status_inst_tf (instrument_id, timeframe)`.
   - Fields: `timeframe`, `first_candle_time`, `last_candle_time`, `candle_count`, `last_synced_at`, `sync_status` (`SYNCED`, `EMPTY`, `FAILED`, `PENDING`), `error_message`.

4. **`universe_jobs` Table**:
   - Manages resumable batch execution jobs: `id` (UUID), `job_type` (`SCRIP_MASTER_IMPORT`, `HISTORICAL_BACKFILL`), `parameters` (JSONB), `status` (`PENDING`, `RUNNING`, `PAUSED`, `COMPLETED`, `FAILED`), `total_items`, `processed_items`, `failed_items`, `checkpoint_instrument_id` (INTEGER, nullable), `notes`, `created_at`, `updated_at`.

### Idempotency & ID Preservation
To ensure that re-importing the ScripMaster never generates duplicate rows or breaks existing foreign-key relationships:
- Ingestion executes an idempotent upsert:
  ```sql
  INSERT INTO instruments (symbol, exchange_code, name, instrument_token, trading_symbol, ...)
  VALUES (...)
  ON CONFLICT (symbol, exchange_code) 
  DO UPDATE SET
      name = EXCLUDED.name,
      instrument_token = EXCLUDED.instrument_token,
      trading_symbol = EXCLUDED.trading_symbol,
      tick_size = EXCLUDED.tick_size,
      lot_size = EXCLUDED.lot_size,
      is_active = EXCLUDED.is_active;
  ```
- Internal primary keys (`instruments.id`) are permanently preserved. Existing candle records (`ohlcv_candles`) and analogue runs remain linked and intact.

---

## 4. Resumable Historical Backfill Engine

### Architecture
The backfill pipeline in `backend/app/services/backfill_service.py` is engineered for long-running, interruptible runs over large instrument universes.

```mermaid
flowchart TD
    Start["Queue Backfill Job"] --> LoadCheckpoint["Load checkpoint_instrument_id"]
    LoadCheckpoint --> ProviderGate{"Provider Ready?"}
    ProviderGate -- No (Missing Credentials) --> FailSafe["Halt Safely: Provider Unready"]
    ProviderGate -- Yes --> QueryInstruments["Fetch Next Batch: instruments.id > checkpoint"]
    QueryInstruments --> RateLimit["Adaptive Rate Throttler + Jitter"]
    RateLimit --> FetchOHLCV["Fetch OHLCV from Active Provider"]
    FetchOHLCV -- HTTP 429 --> ExpBackoff["Exponential Backoff (2s, 4s, 8s)"]
    ExpBackoff --> FetchOHLCV
    FetchOHLCV -- Success --> Validate["Validate OHLCV Invariants"]
    Validate -- Valid Candles --> UpsertDB["Idempotent Candle Upsert"]
    Validate -- Invalid Invariant --> DeadLetter["Log Error & Mark FAILED"]
    UpsertDB --> UpdateStatus["Update instrument_backfill_statuses"]
    UpdateStatus --> UpdateCheckpoint["Set checkpoint_instrument_id = inst.id"]
    UpdateCheckpoint --> MoreInstruments{"More Instruments?"}
    MoreInstruments -- Yes --> QueryInstruments
    MoreInstruments -- No --> CompleteJob["Job Marked COMPLETED"]
```

### Mathematical OHLCV Invariant Validation
Before storing any historical bar in `ohlcv_candles`, every candle is checked against strict market integrity invariants:
1. $H \ge L$ (High must be greater than or equal to Low).
2. $H \ge O$ and $H \ge C$ (High must be greater than or equal to Open and Close).
3. $L \le O$ and $L \le C$ (Low must be less than or equal to Open and Close).
4. $V \ge 0$ (Volume must be non-negative).
5. Sequential timestamp order ($t_k > t_{k-1}$).

If any invariant fails, the entire batch for that instrument is marked `FAILED` with a descriptive message and written to dead-letter logs, preventing bad data from entering the historical database.

### Resumption via Checkpoints
The backfill worker commits progress atomically per instrument:
- Instruments are queried ordered deterministically by `Instrument.id ASC`.
- When resuming a job (`status="PAUSED"` or interrupted), the worker queries:
  ```sql
  SELECT * FROM instruments 
  WHERE id > :checkpoint_instrument_id 
    AND exchange_code = :exchange_code
  ORDER BY id ASC;
  ```
- The worker updates `checkpoint_instrument_id` after each instrument's candles and status are committed. A service restart resumes immediately at the next instrument without duplicates or omissions.

### Rate Limiting & Transient Error Recovery
- **Inter-request Delay**: Configurable base delay (default 0.25s) with randomized jitter ($\pm 25\%$) to avoid synchronized bursting.
- **HTTP 429 Backoff**: Detects HTTP 429 (Too Many Requests), backing off exponentially ($2^r \times \text{delay}$) up to 3 retries.
- **Dead-letter Tolerance**: If an instrument fails after 3 retries or returns invalid data, the failure is recorded in `instrument_backfill_statuses`, `failed_items` is incremented, and the worker moves to the next instrument.

---

## 5. REST API Specifications

The `/api/v1/universe` route namespace provides the following authenticated endpoints:

| Endpoint | Method | RBAC | Description |
| :--- | :--- | :--- | :--- |
| `/api/v1/universe/status` | `GET` | Viewer+ | Universe summary: total instruments, NSE/BSE counts, synced/pending/failed counts, provider readiness, and latest job. |
| `/api/v1/universe/import` | `POST` | Admin | Trigger ScripMaster ingestion from local path, official URL, or raw CSV text. |
| `/api/v1/universe/backfill` | `POST` | Admin | Enqueue a resumable backfill job with exchange, timeframe, date range, and batch limits. |
| `/api/v1/universe/jobs` | `GET` | Analyst+ | List historical universe import and backfill jobs with pagination. |
| `/api/v1/universe/jobs/{job_id}` | `GET` | Analyst+ | Retrieve job progress, checkpoint state, and error logs. |

---

## 6. Frontend Universe & Indexing Dashboard

The web interface is implemented in `apps/web/app/universe/page.tsx` adhering to the dark financial-terminal aesthetic:

- **Key Metrics Row**:
  - Total Instruments in universe.
  - NSE Equities count.
  - BSE Equities count.
  - Synced Instruments (with candle count).
  - Pending Sync count.
  - Failed / Empty counts with error highlighting.
- **Historical Coverage Bar**: Visual percentage of indexed instruments with synced status indicators.
- **Provider Readiness Diagnostic Card**: Real-time display of active provider, credentials presence, IP whitelist verification, and operational notice.
- **Resumable Jobs Table**: Interactive table displaying job type, status pills (`PENDING`, `RUNNING`, `COMPLETED`, `FAILED`), progress bars ($x / y$ items), checkpoint instrument IDs, and creation timestamps.
- **Modal Controls**:
  - *Import ScripMaster*: Select between official URL, local CSV file path, or custom source.
  - *Queue Backfill*: Select exchange (NSE/BSE), timeframe (`1d`, `1h`, `15m`), start/end dates, and optional batch size limits for bounded trial runs.

---

## 7. Verification & Automated Test Results

### Pytest Backend Test Suite
The full backend test suite was executed against PostgreSQL `echo_db`:
```bash
cd D:\AI\Projects\ECHO; .\backend\.venv\Scripts\pytest -v
```
**Result**: **59 passed in 14.29s** (100% pass rate).

#### Dedicated Phase 2 Tests (`backend/tests/test_universe_indexing.py`):
1. `test_scrip_master_import_column_mapping_and_filtering`: Verifies that only `nse_cm`/`bse_cm` with `instrument == 'EQ'` are ingested; rejects non-equities with accurate counts.
2. `test_idempotent_repeated_imports_and_id_preservation`: Verifies that running import twice maintains stable primary keys and updates mutable metadata without creating duplicates.
3. `test_invalid_schema_failure_safety`: Verifies that malformed or incomplete CSV files are rejected safely before modifying the database.
4. `test_ohlcv_invariant_validation`: Verifies that candle bars violating $H \ge L$ or $H \ge O$ are flagged as invalid and excluded.
5. `test_backfill_checkpoint_resumption`: Verifies that interrupted backfill jobs resume deterministically from `checkpoint_instrument_id` without re-processing earlier instruments.
6. `test_missing_credentials_fails_safely_without_fake_success`: Confirms that unauthenticated providers report honest diagnostic errors and do not invent synthetic candles.
7. `test_universe_status_endpoint`: Verifies `/api/v1/universe/status` aggregation and payload structure.
8. `test_universe_import_api_endpoint`: Verifies ScripMaster import triggering via REST API.
9. `test_universe_backfill_api_endpoint`: Verifies backfill job submission and checkpoint initialization.

### Next.js Frontend Production Build
Executed from `apps/web`:
```bash
cd D:\AI\Projects\ECHO\apps\web; npm run build
```
**Result**: Clean compilation with 0 TypeScript or linting errors across all 11 static and dynamic routes:
- `/` (Overview)
- `/_not-found`
- `/analogue` (Analogue Explorer)
- `/backtesting` (Backtesting Engine)
- `/forecast` (Historical Forecast)
- `/instruments/[id]` (Instrument Detail & Charts)
- `/markets` (Market Explorer)
- `/settings` (Settings & Configuration)
- `/signals` (Signals Engine)
- `/universe` (Universe Indexing & Backfill Dashboard)

---

## 8. Provider Limitations & Operational Prerequisites

### Samco Trade API
1. **Mandatory Demat/Trading Account**: Samco requires an active account with KYC.
2. **Dashboard Registration**: Create an app at `tradeapi.samco.in/app/login` to obtain `SAMCO_API_KEY` and `SAMCO_API_SECRET`.
3. **Static IP Whitelist**: The server host's public IP address must be registered in the Samco developer dashboard. Requests from unauthorized IPs are rejected with HTTP 403.
4. **Automated Token Generation**: Once registered, sessions are generated programmatically via `POST /session/token` and remain valid until 08:00 IST the following day.

### ICICI Direct Breeze API
1. **Daily Manual 2FA Requirement**: ICICI Direct enforces a daily browser redirect flow to generate `apisession`. Unattended background cron jobs cannot refresh sessions automatically without brittle 2FA browser automation.
2. **BSE Equity Limitation**: Breeze API does not reliably support historical OHLCV queries for standalone BSE cash equities (`exchange_code="BSE"`).

---

## 9. Operating Guide: Commands for Ingestion & Backfill

### Step 1: Run Database Migrations
Ensure PostgreSQL is active and migrate to the latest schema:
```bash
cd D:\AI\Projects\ECHO
.\backend\.venv\Scripts\alembic upgrade head
```

### Step 2: Ingest the Official Instrument Master
To ingest NSE and BSE cash equities directly from Samco's official ScripMaster:
```powershell
# Bounded test import (first 1,000 rows):
.\backend\.venv\Scripts\python.exe -c "from app.db.session import SessionLocal; from app.services.universe_import_service import UniverseImportService; db = SessionLocal(); run = UniverseImportService(db).import_scrip_master(limit_rows=1000); print(run.status, 'Read:', run.records_read, 'Inserted:', run.records_inserted, 'Updated:', run.records_updated, 'Rejected:', run.records_rejected)"

# Full universe import:
.\backend\.venv\Scripts\python.exe -c "from app.db.session import SessionLocal; from app.services.universe_import_service import UniverseImportService; db = SessionLocal(); run = UniverseImportService(db).import_scrip_master(); print(run.status, 'Read:', run.records_read, 'Inserted:', run.records_inserted, 'Updated:', run.records_updated, 'Rejected:', run.records_rejected)"
```

### Step 3: Run a Bounded Historical Backfill
To backfill the first 10 NSE cash equities for daily candles (`1d`) over the past 365 days:
```powershell
.\backend\.venv\Scripts\python.exe -c "import datetime; from app.db.session import SessionLocal; from app.services.backfill_service import BackfillService; db = SessionLocal(); job = BackfillService(db).create_backfill_job(exchange_code='NSE', timeframe='1d', start_date=datetime.date.today()-datetime.timedelta(days=365), end_date=datetime.date.today(), limit_instruments=10); print('Queued Job ID:', job.id); BackfillService(db).run_backfill_job(job.id); print('Completed Job Status:', job.status)"
```

### Step 4: Inspect Backfill Status via API or Dashboard
- **Web UI**: Navigate to `http://127.0.0.1:3000/universe` to monitor progress, review error logs, and trigger additional backfill runs.
- **REST API**:
  ```powershell
  Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/universe/status" -Method GET
  ```
