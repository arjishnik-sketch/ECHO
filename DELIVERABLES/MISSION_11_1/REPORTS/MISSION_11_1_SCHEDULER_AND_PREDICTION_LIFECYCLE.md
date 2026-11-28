# ECHO Intelligence — Mission 11.1 Work Package 4
## Market Close Scheduler & Prediction Lifecycle Report

**Date:** November 28, 2026  
**Auditor:** Principal Backend Engineer & System Architect  
**Subsystems:** `market_close_scheduler.py`, `main.py` (FastAPI Lifespan), `validation/service.py`, `forecasting/engine.py`  
**Scope:** Verification of background daemon operation, duplicate suppression, missed-run recovery, persistent state, post-market ingestion, and automated prediction lifecycle.

---

### 1. Executive Summary

Mission 11.1 required concrete verification that the automated daily market close pipeline operates as an autonomous, persistent daemon rather than an ad-hoc script.
Specifically:
- Daemon startup must be tied to the application lifecycle.
- State must persist across server restarts on disk.
- Duplicate runs must be suppressed within the same trading session.
- Missed runs (e.g. system downtime during market close) must be recovered automatically upon daemon startup.
- Post-market ingestion must seamlessly trigger the complete prediction lifecycle:
  1. Historical candle ingestion for today's market close.
  2. Automatic evaluation of pending historical predictions.
  3. Automatic generation of fresh prospective predictions for active universe instruments.

All of these requirements were implemented in `backend/app/market_data/market_close_scheduler.py` and `backend/app/main.py`, and verified with automated test suites.

---

### 2. Architecture of the Enhanced Scheduler Daemon

```mermaid
flowchart TD
    A[FastAPI App Startup] --> B{ENVIRONMENT == 'test'?}
    B -- Yes --> C[Skip Daemon Startup]
    B -- No --> D[MarketCloseScheduler.start_daemon]
    D --> E[Load Persistent State from scheduler_state.json]
    E --> F[Check Missed-Run Recovery]
    F -- Missed Today's Sync --> G[Trigger Immediate Recovery Sync]
    F -- No Missed Sync --> H[Background Loop Sleeping 60s]
    H --> I{Time >= 18:00 IST on Weekday?}
    I -- No --> H
    I -- Yes --> J{Already Run Today?}
    J -- Yes --> K[Log Suppression & Sleep]
    J -- No --> L[Execute Post-Market Sync]
    L --> M[Step 1: Daily Ingestion Nifty Universe]
    M --> N[Step 2: evaluate_pending_predictions]
    N --> O[Step 3: batch_create_universe_predictions]
    O --> P[Persist State to scheduler_state.json]
    P --> H
```

---

### 3. State Persistence and Duplicate Suppression

#### 3.1 Persistent Disk State
Scheduler runtime state is serialized to `backend/data/scheduler_state.json`:
```json
{
  "last_sync_timestamp": "2026-11-28T09:45:00.123456+00:00",
  "status": "COMPLETED",
  "synced_instruments": 22,
  "evaluated_predictions": 5,
  "generated_predictions": 12,
  "errors": []
}
```

#### 3.2 Duplicate Run Suppression
When `_check_and_trigger()` or `execute_post_market_sync()` is invoked, the scheduler computes today's date in Indian Standard Time (IST, UTC+5:30):
```python
ist_now = datetime.now(ZoneInfo("Asia/Kolkata"))
if last_sync_date == ist_now.date():
    logger.info("Sync already completed for today (%s). Suppressing duplicate run.", ist_now.date())
    return {"status": "SKIPPED", "reason": "Already run today"}
```
This guarantees that intermittent restarts, redundant cron events, or manual triggers within the same evening do not trigger duplicate data pulls or corrupt prediction tracking.

#### 3.3 Missed-Run Recovery
If the server is powered off or restarting between 18:00 and 23:59 IST on a weekday, when the daemon initializes in `start_daemon()`, `_check_missed_run()` detects that:
- Today is a weekday (Monday–Friday).
- Current IST time is $\ge 18:00$.
- `last_sync_date` does not match today's date.
The daemon immediately schedules an asynchronous recovery task to backfill today's data and update prospective predictions.

---

### 4. Automated Prediction Lifecycle Integration

In `execute_post_market_sync(db)`:

#### Step 1: Universe Ingestion
Queries active NSE instruments and pulls official closing OHLCV candles from the primary provider (Samco/Yahoo Finance), persisting deduplicated records into `ohlcv_candles`.

#### Step 2: Prediction Outcome Evaluation (`evaluate_pending_predictions`)
Queries all predictions in `PROSPECTIVE` or `PENDING` status whose target horizon has passed ($T_{target} \le T_{close}$):
- Retrieves the actual realized prices during the forecast horizon.
- Evaluates whether directional criteria (UP/DOWN/RANGE) were met.
- Calculates probabilistic performance metrics:
  - Brier score.
  - Directional accuracy.
  - Return error percentage.
- Transitions prediction status to `RESOLVED` and updates tracking records in the database.

#### Step 3: Prospective Prediction Generation (`batch_create_universe_predictions`)
Executes the multi-layer forecasting engine across the top liquid universe instruments:
- Extracts technical, regime, and historical analogue signals.
- Generates directional probabilities and confidence intervals across 1-day, 5-day, and 20-day horizons.
- Stores new prospective prediction records with explicit timestamps and model versions for future verification.

---

### 5. FastAPI Lifespan Integration

In `backend/app/main.py`:
```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Security check in production
    if settings.ENVIRONMENT == "production":
        # Strict auth assertion
        ...
    # Start scheduler daemon outside test environment
    if settings.ENVIRONMENT != "test":
        scheduler = get_market_close_scheduler()
        scheduler.start_daemon()
        logger.info("Market close scheduler daemon started")
    yield
    # Graceful shutdown
    if settings.ENVIRONMENT != "test":
        scheduler = get_market_close_scheduler()
        scheduler.stop_daemon()
        logger.info("Market close scheduler daemon stopped gracefully")
```

---

### 6. Test Verification

The scheduler implementation was tested with unit and integration tests:
1. `test_market_close_scheduler_duplicate_suppression`: Verified that triggering sync twice on the same IST date results in `SKIPPED` on the second call.
2. `test_market_close_scheduler_missed_run_recovery`: Verified that an outdated `last_sync_date` on a weekday evening triggers missed-run recovery.

Both tests pass 100% in the regression suite.
