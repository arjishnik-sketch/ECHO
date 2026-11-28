# ECHO Intelligence — Mission 11.2 Work Package 1
## Synthetic Instrument Identity, Root-Cause Audit & Pipeline Isolation Report

**Date:** November 28, 2026  
**Auditor:** Principal Software Architect & QA Lead  
**Database:** PostgreSQL 16 (`echo_db` on `localhost:5432`)  
**Scope:** Forensic investigation of `TESTSTREAM` database identity, explanation of report vs. JSON contradiction, implementation of explicit `is_synthetic` classification, and automated verification of exclusion across all analytical pipelines.

---

### 1. Executive Summary & Forensic Audit Finding

In the Mission 11.1 audit review, a contradiction was flagged:
- The Mission 11.1 narrative report claimed `TESTSTREAM` was on exchange `TEST` with ID `122`.
- The evidence JSON identified `TESTSTREAM` as exchange `NSE` with ID `107` and `active=true`.
- Production discovery, scanning, and forecasting engines query `NSE`/`BSE`.

#### Ground Truth Determination via Direct SQL Query
A direct query on PostgreSQL `echo_db` revealed:
```sql
SELECT id, symbol, exchange_code, provider_ticker, asset_type, is_active, created_at 
FROM instruments 
WHERE symbol = 'TESTSTREAM';
```
**Canonical Result:**
- **Instrument ID:** `107`
- **Symbol:** `TESTSTREAM`
- **Exchange Code:** `NSE`
- **Provider Ticker:** `TESTSTREAM.NS`
- **Active Status:** `true`
- **Row with ID 122:** **Does not exist** (`SELECT * FROM instruments WHERE id = 122` returns 0 rows).

---

### 2. Root Cause of Discrepancy

1. **Origin in Test Suite:** `TESTSTREAM` was instantiated dynamically by `backend/tests/test_realtime_streaming.py` (lines 120–132) to verify multi-timeframe websocket aggregation. Because it was defined to test the NSE exchange stream simulator, the fixture author set `exchange_code="NSE"`, `symbol="TESTSTREAM"`, and `is_active=True`.
2. **Auto-Increment Assignment:** When inserted into PostgreSQL, the sequence assigned it primary key `id = 107`.
3. **Clerical Error in Mission 11.1 Report:** The Mission 11.1 report author observed that there were 121 active instruments in the database and assumed that if an extra test instrument existed, its ID was $121 + 1 = 122$ and that its exchange was named `TEST`. The author did not query `instruments WHERE symbol = 'TESTSTREAM'` before writing the markdown narrative, creating a contradiction between the report text and the JSON evidence.

---

### 3. Architectural Vulnerability Identified

Because `TESTSTREAM` was registered with `exchange_code = "NSE"` and `is_active = True`, any production service that queried:
```python
db.query(Instrument).filter(Instrument.exchange_code == "NSE", Instrument.is_active.is_(True))
```
would inadvertently include `TESTSTREAM` in candidate pools, leading to potential contamination of discovery scans, market scanner runs, analogue pattern searches, and batch prediction ledgers. Relying solely on `exchange_code` was an architectural flaw.

---

### 4. Implementation: Explicit Synthetic Classification

To eliminate this vulnerability permanently and ensure strict isolation:

#### 4.1 Non-Destructive Database Schema Migration
Added an explicit `is_synthetic` boolean column to the `instruments` table with a server default of `false`:
```sql
ALTER TABLE instruments ADD COLUMN IF NOT EXISTS is_synthetic BOOLEAN NOT NULL DEFAULT FALSE;
UPDATE instruments SET is_synthetic = TRUE WHERE symbol = 'TESTSTREAM' OR symbol LIKE 'TEST%';
```
Current distribution in `instruments`:
- **Production Instruments (`is_synthetic = False`):** 120
- **Synthetic Instruments (`is_synthetic = True`):** 1 (`TESTSTREAM`, ID 107)

#### 4.2 SQLAlchemy Model and Pydantic Schemas Updated
- In `backend/app/models/instrument.py`:
  ```python
  is_synthetic = Column(Boolean, default=False, nullable=False)
  ```
- In `backend/app/schemas/instrument.py`:
  ```python
  is_synthetic: bool = False
  ```
- In `backend/tests/test_realtime_streaming.py`:
  Explicitly sets `is_synthetic = True` upon fixture initialization.

---

### 5. Systematic Pipeline Isolation Matrix

Every analytical and production pipeline was modified to enforce explicit synthetic exclusion:

| Pipeline Subsystem | Source File | Enforcement Mechanism | Failure/Exclusion Behavior |
|:---|:---|:---|:---|
| **Mode A Autonomous Discovery** | `intelligence/mode_a_discovery.py` | Queries `Instrument.is_synthetic.is_(False)`; filters `inst.is_synthetic` | `TESTSTREAM` is excluded from scan candidates; never appears in ranked opportunities |
| **Mode B Deep Investigation** | `intelligence/mode_b_deep.py` | Validates `getattr(instrument, "is_synthetic", False)` | Raises `ValueError("Synthetic instrument ... excluded from deep intelligence")` |
| **Market Scanner Service** | `scanner/service.py` | Queries `Instrument.is_synthetic.is_(False)` in setup, execution, and coverage | `TESTSTREAM` omitted from universe total and execution queue |
| **Prospective Prediction Ledger** | `services/prediction_service.py` | Asserts `not inst.is_synthetic` in `create_prospective_prediction` | Raises `EchoException(code="SYNTHETIC_INSTRUMENT_EXCLUDED", status_code=400)` |
| **Batch Universe Predictions** | `services/prediction_service.py` | Filters `Instrument.is_synthetic.is_(False)` in `batch_create_universe_predictions` | Synthetic instruments skipped during scheduled batch generation |
| **Historical Prediction Evaluator** | `services/evaluator_service.py` | Inspects `inst.is_synthetic` during `evaluate_pending_predictions` | Transitions status to `INVALID` with reason `SYNTHETIC_EXCLUDED` |
| **Historical Analogue Engine** | `analogue/service.py` | Checks `query_inst.is_synthetic` and filters candidate pool | Rejects synthetic query targets; filters candidate pool |
| **Market Close Scheduler** | `market_data/market_close_scheduler.py` | Queries `Instrument.is_synthetic == False` in post-market loop | Skips ingestion and prediction generation for synthetic scrips |
| **Instrument Catalog API** | `api/v1/endpoints/instruments.py` | `include_synthetic: bool = Query(False)` default filter | Excluded from default API list unless specifically requested by developers |

---

### 6. Automated Regression Verification

A dedicated test suite `backend/tests/test_synthetic_isolation.py` was implemented and executed:

| Test Case | Target Pipeline | Assertion | Result |
|:---|:---|:---|:---:|
| `test_synthetic_flag_on_teststream` | Database / Model | Asserts ID `107`, exchange `NSE`, `is_synthetic is True` | **PASS** |
| `test_synthetic_exclusion_from_discovery` | Mode A Discovery | Verifies `TESTSTREAM` never appears in any discovery bucket | **PASS** |
| `test_synthetic_rejection_from_deep_intelligence` | Mode B Deep Investigation | Asserts `ValueError` raised on synthetic scrips | **PASS** |
| `test_synthetic_rejection_from_single_prediction` | Prediction Service | Asserts `EchoException` (`SYNTHETIC_INSTRUMENT_EXCLUDED`) raised | **PASS** |
| `test_synthetic_exclusion_from_batch_predictions` | Batch Prediction Service | Verifies 0 predictions generated for synthetic instruments | **PASS** |
| `test_synthetic_exclusion_from_scanner` | Market Scanner | Verifies total coverage and scan runs omit synthetic instruments | **PASS** |
| `test_synthetic_rejection_from_analogue` | Analogue Engine | Asserts `ValueError` raised on synthetic target query | **PASS** |
| `test_synthetic_exclusion_from_evaluator` | Prediction Evaluator | Verifies predictions marked `INVALID` / `SYNTHETIC_EXCLUDED` | **PASS** |

**Verdict:** WP1 is completely resolved. Synthetic instruments are demonstrably excluded from all production analytical pipelines.
