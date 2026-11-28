# ECHO INTELLIGENCE — MISSION 11 REPORT
# AUTOMATED MARKET-CLOSE SCHEDULER AUDIT

**Mission ID:** MISSION-11  
**Document:** Post-Market Ingestion & Evaluation Automation Daemon  
**Date:** November 28, 2026  
**Status:** IMPLEMENTED & OPERATIONAL  

---

## 1. Operational Rationale

In Indian financial markets (NSE & BSE), the equity cash market trading session concludes at 15:30 IST. Post-market settlement, official closing price adjustments, and bhavcopy dissemination typically finalize between 17:00 and 17:45 IST.

To ensure that ECHO maintains fresh, finalized daily candles without manual operator intervention, the platform requires an autonomous post-market scheduler that:
1. Triggers every business day at **18:00 IST (12:30 UTC)**.
2. Ingests finalized daily candles for all active universe instruments.
3. Idempotently updates PostgreSQL.
4. Prepares new daily state for Mode A Discovery scanning and prospective prediction evaluation.

---

## 2. Technical Architecture of `MarketCloseScheduler`

```mermaid
sequenceDiagram
    autonumber
    participant D as Scheduler Daemon (Thread)
    participant CLK as System Clock (IST/UTC)
    participant S as HistoricalIngestionService
    participant DB as PostgreSQL Database
    participant REST as FastAPI Endpoints

    Note over D: Background daemon started via start_daemon()
    loop Every 30 seconds
        D->>CLK: Query current UTC time and convert to IST (UTC + 5:30)
        alt Weekday (Mon-Fri) AND Hour == 18 AND Minute == 00 AND Not Ran Today
            D->>S: execute_post_market_sync()
            S->>DB: Fetch active instruments
            loop Each active instrument
                S->>DB: Ingest and upsert last 5 days of candles
            end
            S-->>D: Return sync summary metrics
            D->>D: Record last_sync_timestamp and result
        end
    end

    Note over REST: Operator triggers on-demand sync
    REST->>D: POST /api/v1/market-data/sync-close
    D->>S: execute_post_market_sync()
    S-->>REST: Return immediate execution status
```

---

## 3. Implementation Details (`backend/app/market_data/market_close_scheduler.py`)

### 3.1 Time Zone Normalization
Indian Standard Time (IST) is strictly calculated by adding a 5 hour 30 minute offset to UTC:
```python
now_utc = datetime.now(timezone.utc)
ist_offset = timedelta(hours=5, minutes=30)
now_ist = now_utc + ist_offset
```
This avoids platform-specific operating system timezone discrepancies across Windows, Linux, and Docker containers.

### 3.2 Duplicate Run Suppression
To prevent accidental re-triggering during the target 18:00 IST minute window, the daemon verifies:
```python
already_ran_today = (
    self.last_sync_timestamp is not None and
    (now_utc - self.last_sync_timestamp).total_seconds() < 120
)
```

### 3.3 Daemon Thread Management
The scheduler runs on a non-blocking Python background daemon thread (`threading.Thread(target=self._scheduler_loop, daemon=True)`), ensuring that the main FastAPI application lifecycle remains responsive.

---

## 4. REST Management Endpoints

| Method | Endpoint | Role | Description |
|---|---|---|---|
| `POST` | `/api/v1/market-data/universe/sync` | `operator` | Triggers master synchronization of NIFTY 100 universe instruments. |
| `POST` | `/api/v1/market-data/sync-close` | `operator` | Triggers on-demand post-market synchronization across all active instruments. |
| `GET` | `/api/v1/market-data/hygiene` | `viewer` | Audits database candle counts, time span, and verifies zero corruption. |
| `GET` | `/api/v1/market-data/scheduler/status` | `viewer` | Reports daemon running state, target IST time, and last sync result. |

---

## 5. Verification & Test Coverage

Automated tests in `backend/tests/test_mission11_market_data.py`:
- `test_market_close_scheduler_state`: Tests scheduler start/stop controls, attribute persistence, and loop state.
- `test_market_data_api_endpoints`: Verifies HTTP 200 responses for `/api/v1/market-data/hygiene` and `/api/v1/market-data/scheduler/status`.
