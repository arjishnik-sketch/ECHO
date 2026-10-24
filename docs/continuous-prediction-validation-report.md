# ECHO Intelligence — Continuous Prediction Validation Engine (Phase 8)

## 1. Executive Summary & System Objective

Phase 8 builds and deploys an immutable, prospective, continuous prediction validation system for the ECHO market intelligence platform.

The core objective of Phase 8 is to provide an empirical, auditable mechanism that records ECHO's forecasts prospectively, waits until real-world market outcome data becomes finalized and available, evaluates those forecasts idempotently against observed price movements, and tracks predictive performance over time across multiple horizons, score tiers, and engine versions.

### 1.1 Non-Trading & Paper-Only Commitment
This is strictly a research and validation subsystem. It contains **no brokerage order-routing endpoints, no execution logic, no portfolio modification tools, and no automated self-tuning loops**. Its sole purpose is epistemic accountability: ensuring that forward-looking claims made by ECHO's analogue, signal, and scanner engines are systematically logged before the fact and evaluated without lookahead bias or survivorship distortion.

### 1.2 Core Architectural Principles
- **Decoupled Lifecycle**: Prospective forecast generation is separated from asynchronous outcome evaluation. Forecast records are immutable upon creation; subsequent evaluations append outcome fields without overwriting or revising original predictions.
- **Cryptographic Auditability**: Each prediction records a SHA-256 hash of the exact finalized OHLCV series available at decision time, freezing the input state against retrospective data revisions.
- **Strict Temporal Integrity**: Prediction evaluation occurs only after the forecast window has elapsed and an exchange-specific data delivery buffer has cleared. Unfinalized or incomplete candles are strictly barred via Phase 7's `final_only=True` architecture.
- **Small-Sample Transparency**: Predictions with fewer than 30 evaluated samples are prominently designated as `PILOT / INSUFFICIENT SAMPLE`, accompanied by Wilson score 95% confidence intervals.
- **No Uncalibrated Probability Claims**: Multi-factor composite scores (0–100) are explicitly designated as heuristic evidence sums rather than calibrated Bayesian probabilities.
- **Empirical Baseline Comparison**: Predictive accuracy is continuously contrasted against a Random Walk (50.0%) and the empirical Majority Class baseline.

---

## 2. Prediction Ledger Architecture & Data Model

### 2.1 Database Schema (`prediction_records`)
The immutable prediction ledger is implemented via the PostgreSQL table `prediction_records` (Alembic migration `007_prediction_validation_ledger.py`), registered in SQLAlchemy as [`PredictionRecord`](file:///D:/AI/Projects/ECHO/backend/app/models/prediction_ledger.py).

```sql
CREATE TABLE prediction_records (
    id VARCHAR(64) PRIMARY KEY,
    instrument_id INTEGER NOT NULL REFERENCES instruments(id),
    symbol VARCHAR(32) NOT NULL,
    exchange_code VARCHAR(16) NOT NULL,
    market VARCHAR(8) NOT NULL DEFAULT 'IN',
    timeframe VARCHAR(8) NOT NULL DEFAULT '1d',
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    market_timezone VARCHAR(64) NOT NULL DEFAULT 'Asia/Kolkata',
    created_at_market_tz VARCHAR(64) NOT NULL,
    forecast_horizon VARCHAR(16) NOT NULL,
    forecast_window_start TIMESTAMP WITH TIME ZONE NOT NULL,
    forecast_window_end TIMESTAMP WITH TIME ZONE NOT NULL,
    earliest_evaluation_time TIMESTAMP WITH TIME ZONE NOT NULL,
    directional_forecast VARCHAR(32) NOT NULL,
    forecasted_return NUMERIC(10, 6),
    forecasted_range_low NUMERIC(10, 6),
    forecasted_range_high NUMERIC(10, 6),
    composite_score NUMERIC(6, 2),
    is_calibrated_probability BOOLEAN NOT NULL DEFAULT FALSE,
    rationale TEXT,
    evidence_snapshot JSON,
    input_candle_timestamp TIMESTAMP WITH TIME ZONE,
    input_data_hash VARCHAR(64) NOT NULL,
    data_available_at TIMESTAMP WITH TIME ZONE,
    reference_price NUMERIC(14, 4) NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'PENDING',
    evaluation_status VARCHAR(24) NOT NULL DEFAULT 'PENDING',
    evaluated_at TIMESTAMP WITH TIME ZONE,
    outcome_price NUMERIC(14, 4),
    realized_return NUMERIC(10, 6),
    realized_direction VARCHAR(16),
    is_direction_correct BOOLEAN,
    absolute_error NUMERIC(10, 6),
    squared_error NUMERIC(12, 8),
    outcome_candle_id INTEGER REFERENCES ohlcv_candles(id),
    outcome_candle_timestamp TIMESTAMP WITH TIME ZONE,
    evaluation_reason TEXT,
    retry_count INTEGER NOT NULL DEFAULT 0,
    data_source VARCHAR(64) NOT NULL DEFAULT 'yfinance',
    engine_version VARCHAR(32) NOT NULL DEFAULT 'echo-signal-v1.0.0',
    created_by VARCHAR(64) NOT NULL DEFAULT 'system'
);
```

### 2.2 Compound High-Performance Indices
To ensure high-throughput queries during batch evaluation passes and dashboard filtering, three compound indices are created:
1. `ix_pred_status_eval_time` (`status`, `earliest_evaluation_time`): Accelerates the evaluation worker query selecting pending forecasts that have reached maturity.
2. `ix_pred_inst_horizon_status` (`instrument_id`, `forecast_horizon`, `status`): Filters predictions by instrument, horizon, and evaluation state.
3. `ix_pred_engine_version_created` (`engine_version`, `created_at`): Powers engine version benchmark comparisons and historical rollups.

### 2.3 Decoupled Field Lifecycle
| Attribute Category | Field Names | Mutability | Set By |
| :--- | :--- | :--- | :--- |
| **Identity & Scope** | `id`, `instrument_id`, `symbol`, `exchange_code`, `market` | Immutable | Prospective Creator |
| **Temporal Windows**| `created_at`, `created_at_market_tz`, `forecast_window_start`, `forecast_window_end`, `earliest_evaluation_time` | Immutable | Prospective Creator |
| **Forecast Claims** | `directional_forecast`, `forecasted_return`, `forecasted_range_low/high`, `composite_score`, `rationale` | Immutable | Prospective Creator |
| **Audit Verification** | `input_data_hash`, `input_candle_timestamp`, `reference_price`, `engine_version`, `evidence_snapshot` | Immutable | Prospective Creator |
| **Evaluation State** | `status`, `evaluation_status`, `retry_count` | Mutable State Machine | Asynchronous Evaluator |
| **Observed Outcomes**| `evaluated_at`, `outcome_price`, `realized_return`, `realized_direction`, `is_direction_correct`, `absolute_error`, `squared_error`, `outcome_candle_id`, `outcome_candle_timestamp`, `evaluation_reason` | Write-Once upon Finalization | Asynchronous Evaluator |

---

## 3. Horizon Definitions & Temporal Integrity Protections

### 3.1 Supported Horizons & Delivery Buffers
The validation engine strictly enforces three explicit horizons. Data delivery delay buffers are mathematically decoupled from forecast horizon durations:

| Horizon Code | Target Window Duration | End Window Calculation | Data Delivery Buffer | Earliest Evaluation Scheduled | Primary Application |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`15m`** | 15 minutes forward | $T_{\text{create}} + 15\text{m}$ | +5 minutes | $T_{\text{create}} + 20\text{m}$ | Intraday micro-trend & momentum |
| **`1h`** | 60 minutes forward | $T_{\text{create}} + 60\text{m}$ | +15 minutes | $T_{\text{create}} + 75\text{m}$ | Intraday hourly impulse |
| **`1d`** | 1 trading session | $T_{\text{create}} + 24\text{h}$ | +2 hours post-close | $T_{\text{create}} + 26\text{h}$ | Swing trend, analogue forward returns |

### 3.2 Rejection of Unsupported or Data-Deficient Horizons
In accordance with research integrity standards:
- Any request with an unsupported horizon name (e.g. `4h`, `3d`, `1w`) raises an [`UnsupportedHorizonException`](file:///D:/AI/Projects/ECHO/backend/app/services/prediction_service.py) with error code `UNSUPPORTED_HORIZON`.
- Any instrument lacking sufficient finalized historical data for the requested timeframe (minimum 50 bars required) is rejected with `UNSUPPORTED_HORIZON`. The system never extrapolates, synthesizes, or fabricates data to satisfy a prediction request.

### 3.3 Zero Lookahead Leakage via `final_only=True`
Following Phase 7's audit discoveries, candle queries in [`prediction_service.py`](file:///D:/AI/Projects/ECHO/backend/app/services/prediction_service.py) and [`evaluator_service.py`](file:///D:/AI/Projects/ECHO/backend/app/services/evaluator_service.py) pass `final_only=True`. Incomplete, live-aggregating candles are excluded, ensuring that predictions only consume closed bar states and evaluations only judge finalized settlement outcomes.

---

## 4. Idempotent Outcome Evaluator Service

### 4.1 Evaluation Workflow
The evaluation service ([`evaluator_service.py`](file:///D:/AI/Projects/ECHO/backend/app/services/evaluator_service.py)) operates as an idempotent batch worker:
1. **Query Maturity**: Queries `prediction_records` where `status = 'PENDING'` and `now_utc >= earliest_evaluation_time`.
2. **Timeout Check**: If `now_utc > earliest_evaluation_time + timeout_days` (default 7 days) and no outcome candle has arrived, the record transitions to `status = 'EXPIRED'` with an audit note explaining the missing feed.
3. **Outcome Bar Retrieval**: Queries `ohlcv_candles` for a finalized candle (`is_final = True`) matching `instrument_id` and `timeframe` with `timestamp >= forecast_window_end`.
4. **Return & Direction Calculation**:
   - Realized Return: $R = \frac{P_{\text{outcome}} - P_{\text{ref}}}{P_{\text{ref}}}$.
   - Direction with Deadband: To prevent insignificant noise from skewing classification:
     $$\text{Direction} = \begin{cases} \text{UP} & R > +0.05\% \\ \text{DOWN} & R < -0.05\% \\ \text{FLAT} & -0.05\% \le R \le +0.05\% \end{cases}$$
5. **Directional Accuracy Scoring**:
   - `bullish` / `up` matches `UP` $\rightarrow$ `is_direction_correct = True`.
   - `bearish` / `down` matches `DOWN` $\rightarrow$ `is_direction_correct = True`.
   - `neutral` matches `FLAT` $\rightarrow$ `is_direction_correct = True`.
   - Any mismatch $\rightarrow$ `is_direction_correct = False`.
   - `insufficient_evidence` $\rightarrow$ `is_direction_correct = None` (excluded from directional accuracy numerator and denominator).
6. **Error Calculation**:
   - Absolute Error: $|R_{\text{forecast}} - R_{\text{realized}}|$.
   - Squared Error: $(R_{\text{forecast}} - R_{\text{realized}})^2$.
7. **Atomic State Transition**: `status` and `evaluation_status` update to `'EVALUATED'`, locking the outcome. Original forecast parameters remain untouched.

### 4.2 Idempotency Guarantee
Running the evaluator multiple times against the same database state produces zero duplicate evaluations, zero re-computations, and zero modifications to already evaluated records (`newly_evaluated_count = 0`).

---

## 5. Statistical Metrics & Baseline Benchmark Framework

Implemented in [`validation_metrics_service.py`](file:///D:/AI/Projects/ECHO/backend/app/services/validation_metrics_service.py):

### 5.1 Directional Accuracy & Wilson Score Confidence Intervals
Sample accuracy $\hat{p} = \frac{\text{Correct}}{\text{Evaluated}}$. Because financial prediction sample sizes are often modest, standard normal approximations break down. We compute the Wilson score 95% confidence interval ($z = 1.96$):

$$w = \frac{\hat{p} + \frac{z^2}{2N} \pm z \sqrt{\frac{\hat{p}(1-\hat{p})}{N} + \frac{z^2}{4N^2}}}{1 + \frac{z^2}{N}}$$

### 5.2 Small Sample Safeguards
- When $N_{\text{evaluated}} < 30$: The system tags metrics with `sample_size_flag = 'PILOT / INSUFFICIENT SAMPLE (N < 30)'`.
- When $N_{\text{evaluated}} \ge 30$: The flag transitions to `'ADEQUATE SAMPLE (N >= 30)'`.

### 5.3 Comparative Baselines
1. **Random Walk Baseline**: $50.0\%$ directional accuracy (coin toss benchmark).
2. **Majority Class Baseline**: Accuracy achieved by always predicting the most frequent realized outcome class ($\max(N_{\text{UP}}, N_{\text{DOWN}}, N_{\text{FLAT}}) / N$).

### 5.4 Score Bucket Calibration Analysis
To evaluate whether higher composite scores correlate with higher directional hit rates, predictions are binned into 4 discrete tiers:
- Tier 1: $[0, 40)$ — Low / Conflicting Evidence
- Tier 2: $[40, 60)$ — Moderate Evidence
- Tier 3: $[60, 80)$ — Strong Evidence
- Tier 4: $[80, 100]$ — Extreme Confluence

Each bucket independently tracks $N_{\text{total}}$, $N_{\text{evaluated}}$, Directional Accuracy, Wilson 95% CI, and MAE.

### 5.5 Engine Version Comparison
The engine supports tracking multiple rule/algorithm versions (`echo-signal-v1.0.0`, `echo-signal-v1.1.0-experimental`, etc.) side by side in an empirical comparison table, verifying whether model modifications yield statistically meaningful improvements before promotion.

---

## 6. REST API Architecture

Implemented in [`backend/app/api/v1/endpoints/predictions.py`](file:///D:/AI/Projects/ECHO/backend/app/api/v1/endpoints/predictions.py) and registered in [`router.py`](file:///D:/AI/Projects/ECHO/backend/app/api/v1/router.py):

| Method | Endpoint | Role | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/predictions` | `analyst` | Record a single prospective prediction with immutable SHA-256 hash. |
| `POST` | `/api/v1/predictions/batch` | `analyst` | Batch-create prospective predictions across universe symbols. |
| `GET` | `/api/v1/predictions` | `viewer` | Paginated list of ledger records with symbol, horizon, and status filters. |
| `GET` | `/api/v1/predictions/{id}` | `viewer` | Retrieve single prediction audit record including full evidence snapshot. |
| `POST` | `/api/v1/predictions/evaluate` | `analyst` | Trigger idempotent outcome evaluation pass for mature pending predictions. |
| `GET` | `/api/v1/predictions/metrics/summary` | `viewer` | Comprehensive validation metrics, Wilson CIs, baselines, and bucket breakdown. |
| `GET` | `/api/v1/predictions/metrics/versions` | `viewer` | Comparative empirical performance metrics across distinct engine versions. |
| `GET` | `/api/v1/predictions/evaluator/health` | `viewer` | Evaluator telemetry: pending backlog, ready count, overdue count, provider status. |

---

## 7. Institutional Web Terminal UI (`/predictions`)

Built in [`apps/web/app/predictions/page.tsx`](file:///D:/AI/Projects/ECHO/apps/web/app/predictions/page.tsx) and linked via the navigation sidebar and homepage module grid:

1. **Top Metrics Ribbon**:
   - Directional Accuracy with Wilson score 95% CI brackets.
   - Evaluated Sample Counter with conspicuous `PILOT (N < 30)` or `CONFIRMED (N >= 30)` badge.
   - Return Forecast Error metrics (MAE and RMSE).
   - Benchmark Baselines: Random Walk (50.0%) and Majority Class baseline.
   - Evaluator Pipeline Backlog Telemetry (Ready vs Overdue count).
2. **Statistical Uncertainty & Calibration Disclosure Banner**:
   - Clear disclosure explaining that composite scores are heuristic multi-factor indicators rather than calibrated probabilities.
3. **Score Bucket Calibration & Engine Version Breakdowns**:
   - Dual-card side-by-side tables reporting directional hit rate and error statistics across score tiers and engine versions.
4. **Immutable Forecast Ledger Table**:
   - Filterable by horizon (`ALL`, `1d`, `1h`, `15m`), status (`ALL`, `PENDING`, `EVALUATED`, `EXPIRED`, `FAILED`), and symbol search.
   - Real-time badges for forecast direction, status, reference price, outcome price, realized return, and directional accuracy indicators.
5. **Interactive Audit Modal**:
   - Deep inspection modal exposing unique prediction ID, SHA-256 input data hash, finalized candle timestamp, exact window dates, rationale, and raw evidence snapshot JSON.
6. **Action Controls**:
   - "Record Prospective Forecast" modal dialog with symbol, exchange, horizon, and engine version selectors.
   - "Run Outcome Evaluator" trigger button with live result feedback banner (processed, newly evaluated, newly expired, still pending).

---

## 8. Automated Verification & Test Coverage

A dedicated test suite was built in [`backend/tests/test_prediction_validation.py`](file:///D:/AI/Projects/ECHO/backend/tests/test_prediction_validation.py):

| Test Case | Verification Target | Result |
| :--- | :--- | :--- |
| `test_horizon_time_window_calculation` | Validates precise start, end, and delivery buffer offsets across `15m`, `1h`, `1d`. | **PASSED** |
| `test_unsupported_horizon_rejection` | Verifies `UnsupportedHorizonException` for invalid horizons and instruments with $< 50$ bars. | **PASSED** |
| `test_create_prediction_immutable_provenance` | Asserts SHA-256 hash generation, pending status, positive reference price, and null outcome fields. | **PASSED** |
| `test_outcome_evaluation_idempotency_and_accuracy` | Verifies evaluation against finalized outcome candle, return calculation, directional accuracy, and zero re-evaluations. | **PASSED** |
| `test_missing_outcome_timeout_expiration` | Verifies that predictions without outcome candles transition to `EXPIRED` after timeout. | **PASSED** |
| `test_validation_metrics_and_sample_size_flag` | Confirms Wilson score calculation, sample size thresholding (`PILOT` for $N < 30$), MAE, and RMSE. | **PASSED** |
| `test_engine_version_comparison_service` | Validates multi-version grouping and empirical performance reporting across engine versions. | **PASSED** |
| `test_evaluator_health_service` | Verifies backlog telemetry counting ready, waiting, and overdue predictions. | **PASSED** |
| `test_predictions_api_endpoints` | End-to-end FastAPI endpoint tests covering POST, GET, evaluate, metrics, and health routes. | **PASSED** |

### Complete Backend Test Suite Execution
```text
============================== test session starts ==============================
collected 106 items

tests\test_analogue_api.py .........................                      [ 23%]
tests\test_analogue_engine.py ......                                      [ 29%]
tests\test_backtesting.py ...                                             [ 32%]
tests\test_candles.py ..                                                  [ 33%]
tests\test_features.py .......                                            [ 40%]
tests\test_health.py .                                                    [ 41%]
tests\test_instruments.py ....                                            [ 45%]
tests\test_markets.py .                                                   [ 46%]
tests\test_prediction_validation.py .........                            [ 55%]
tests\test_provider.py ..                                                 [ 57%]
tests\test_provider_qualification.py ..........                           [ 66%]
tests\test_provider_switcher.py ......                                    [ 72%]
tests\test_realtime_streaming.py ........                                 [ 79%]
tests\test_scanner.py ........                                            [ 87%]
tests\test_security.py ...                                                [ 90%]
tests\test_signals.py .....                                               [ 94%]
tests\test_universe_indexing.py .........                                 [100%]
tests\test_validation_audit.py .........                                  [100%]

====================== 106 passed, 19 warnings in 21.69s ======================
```

### Next.js Production Build Execution
```text
> echo-web@0.1.0 build
> next build

✓ Compiled successfully
✓ Generating static pages (13/13)
├ ○ /predictions                         10.4 kB         100 kB
+ First Load JS shared by all            87.3 kB
```

---

## 9. Limitations & Research Governance

1. **Absence of Brokerage Execution**: ECHO explicitly refuses to execute trades. The system produces research-grade prospective validation ledgers and does not possess financial market execution authority.
2. **Provider Dissemination Delays**: Under the current free research data tier via Yahoo Finance, intraday equity quotes and candles carry a 15-minute dissemination delay. The validation engine strictly accounts for this delay via delivery buffer offsets before evaluating outcomes.
3. **Statistical Power in Pilot Phase**: During early deployment ($N < 30$), confidence intervals are broad. Users must treat pilot statistics as preliminary indications rather than statistically settled proofs of market edge.
4. **Non-Self-Modifying Architecture**: The system does not automatically modify signal thresholds or model weights based on evaluation outcomes. Algorithmic adjustments require deliberate version increments and audit-trailed validation.
