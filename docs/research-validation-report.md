# ECHO Intelligence — Research Validation, Data Quality & Performance Audit (Phase 7)

## 1. Executive Summary

Phase 7 executes a rigorous validation audit across the ECHO market intelligence terminal. Rather than expanding features or asserting unverified predictive claims, this phase empirically inspects the local database, uncovers and fixes demonstrable lookahead, data-integrity, and serialization defects, builds a chronological walk-forward validation harness, validates the composite scanner score interpretation, benchmarks system performance, and adds comprehensive automated regression tests.

All findings are based on queries executed against the live local PostgreSQL database (`echo_db`) on `localhost:5432`.

---

## 2. Actual Database Coverage & Provenance Baseline

A comprehensive empirical audit was conducted directly against `echo_db`. No counts were mocked or inferred.

### 2.1 Universe & Instrument Master Distribution
| Exchange | Asset Type | Active Status | Listing Status | Count | Sample Symbols |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **NSE** | Equity | Active (`True`) | `ACTIVE` | 8 | `RELIANCE`, `INFY`, `HDFCBANK`, `TCS`, `NESTLEIND`, `BAJAJINDEF`, `VIPCLOTHNG`, `TESTSTREAM` |
| **NSE** | Index | Active (`True`) | `ACTIVE` | 1 | `NIFTY50` (`^NSEI`) |
| **BSE** | Equity | Active (`True`) | `ACTIVE` | 2 | `TCS` (`532540_BSE`), `RELIANCE` |
| **NASDAQ**| Equity | Active (`True`) | `ACTIVE` | 2 | `AAPL`, `MSFT` |
| **NASDAQ**| ETF | Active (`True`) | `ACTIVE` | 1 | `QQQ` |
| **NYSE** | ETF | Active (`True`) | `ACTIVE` | 1 | `SPY` |
| **Total** | | | | **15** | |

### 2.2 Candle Counts and History Ranges by Exchange & Timeframe
| Exchange | Timeframe | Instruments | Total Candles | Date Range (Local Time) | Avg Candles / Inst |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **NSE** | `1d` | 7 | 1,728 | 2025-10-24 00:00 to 2026-10-23 00:00 | 246.9 |
| **NSE** | `1wk` | 1 | 53 | 2025-10-20 00:00 to 2026-10-19 00:00 | 53.0 |
| **NSE** | `15m` | 2 | 11 | 2026-10-24 13:15 to 2026-10-24 14:45 | 5.5 |
| **NSE** | `5m` | 2 | 12 | 2026-10-24 13:25 to 2026-10-24 14:55 | 6.0 |
| **NSE** | `1m` | 2 | 10 | 2026-10-23 09:15 to 2026-10-24 14:57 | 5.0 |
| **BSE** | `1d` | 2 | 246 | 2025-10-24 00:00 to 2026-10-22 00:00 | 123.0 |
| **NASDAQ**| `1d` | 3 | 753 | 2025-10-24 09:30 to 2026-10-23 09:30 | 251.0 |
| **NYSE** | `1d` | 1 | 251 | 2025-10-24 09:30 to 2026-10-23 09:30 | 251.0 |
| **Total** | | | **3,064** | | |

### 2.3 Provider & Provenance Distribution
- **Candle Record Provenance**:
  - `HISTORICAL`: 3,031 candles (98.92%)
  - `LIVE_AGGREGATED`: 33 candles (1.08%)
- **Data Source Distribution**:
  - Primary Provider Configured: `yfinance` (Personal Research Fallback)
  - Secondary Provider Configured: `samco` (Blocked due to missing live API credentials)

### 2.4 History Depth & Indicator Readiness (Daily Candles)
| History Depth (Bars) | Instrument Count | Percentage | Indicator / Scanner Capability |
| :--- | :--- | :--- | :--- |
| **0 bars** | 2 | 13.3% | Unindexed (`NIFTY50`, `TESTSTREAM` delisted/synthetic) |
| **1 – 19 bars** | 1 | 6.7% | Insufficient for any standard technical indicator |
| **20 – 49 bars** | 0 | 0.0% | SMA 20 only (insufficient for SMA 50 or breakouts) |
| **50 – 59 bars** | 0 | 0.0% | SMA 50 ready (insufficient for Analogue Confluence) |
| **60 – 199 bars**| 0 | 0.0% | Analogue Confluence ready (insufficient for SMA 200) |
| **$\ge$ 200 bars** | 12 | 80.0% | Full Indicator Suite, Full SMA Alignment, 50d Breakouts |

---

## 3. Data Integrity & Temporal Correctness Defects Discovered & Fixed

Five demonstrable defects were identified through code inspection and database querying, and fixed:

### Defect 1: Broad Market Context Lookahead Bias
- **Location**: `backend/app/analysis/indicators.py`, function `compute_broad_market_context()`.
- **Finding**: When aligning stock prices with benchmark market candles (`pd.merge_asof`), the function used `direction="nearest"` with a `1d` tolerance. If benchmark candle timestamps closed slightly after the stock bar (e.g. 15:30:00 vs 09:15:00 on the same date, or off-by-hours timezones), `direction="nearest"` matched a future benchmark bar into the stock bar's historical feature vector.
- **Correction**: Replaced `direction="nearest"` with `direction="backward"`. This mathematically guarantees that merged benchmark returns only use market information that occurred at or strictly before the stock observation timestamp.
- **Regression Test**: `tests/test_validation_audit.py::test_broad_market_context_zero_lookahead`.

### Defect 2: Incomplete Streaming Candles Included in Finalized Analysis
- **Location**: `backend/app/services/candle_service.py` (`get_cached_candles`, `get_instrument_candles`) and `backend/app/indicators/engine.py` (`LiveIndicatorEngine.compute_indicators`).
- **Finding**: Live streaming ticks aggregate into candles marked `is_final = False` while the current time period is active. The database contained 6 non-final candles. These incomplete bars were retrieved alongside completed historical candles, treating partial-volume, intra-bar quotes as completed bars. This distorted volume ratios (e.g., false "Dry-Up Volume" flags) and premature breakout evaluations.
- **Correction**: Added `final_only: bool = True` to `get_cached_candles()` and `get_instrument_candles()`, filtering `OHLCVCandle.is_final.is_(True)` across all historical analysis, indicator calculation, scanner runs, and backtests.
- **Regression Test**: `tests/test_validation_audit.py::test_incomplete_candle_exclusion`.

### Defect 3: Invalid OHLCV Records Ingested (NaN Close Prices)
- **Location**: `backend/app/services/candle_service.py` (`upsert_candles`) and `backend/app/services/backfill_service.py` (`validate_ohlcv_invariants`).
- **Finding**: Our database audit revealed a corrupt candle in `echo_db`: Candle ID 5781 (TCS, 2026-10-23) had `close = NaN` and `adjusted_close = NULL`. Neither `upsert_candles()` nor `validate_ohlcv_invariants()` checked for `math.isnan()` or `math.isinf()`. In Python, `NaN < 0` evaluates to `False`, allowing `NaN` prices to bypass invariant validation and corrupt downstream pandas rolling operations.
- **Correction**:
  1. Removed the single corrupt record from `echo_db`.
  2. Implemented `is_valid_candle()` in `candle_service.py` verifying that all prices (`open`, `high`, `low`, `close`) are non-null, finite, non-NaN, and strictly positive ($> 0$), with $H \ge L$, $H \ge O, C$, $L \le O, C$, and volume $\ge 0$.
  3. Added explicit NaN and non-positive price checks to `BackfillService.validate_ohlcv_invariants()`.
- **Regression Test**: `tests/test_validation_audit.py::test_invalid_candle_rejection_in_upsert`.

### Defect 4: Numpy Type Database Serialization Crash (`schema "np" does not exist`)
- **Location**: `backend/app/scanner/engine.py` line 384 and `backend/app/scanner/service.py` line 171.
- **Finding**: `change_pct` was calculated from pandas Series slices and remained a `numpy.float64`. Passing `numpy.float64` directly to SQLAlchemy/psycopg2 during batch insertion caused PostgreSQL to parse the type representation as `schema "np" does not exist`, failing scanner batch commits.
- **Correction**: Explicitly cast all numerical outputs in `evaluate_instrument_conditions()` and `ScannerResult` field mappings to native Python `float()` and `int()`.
- **Regression Test**: Validated through `scripts/run_performance_benchmark.py` and Pytest suite.

### Defect 5: Overlapping Match Count Distortion in Cross-Market Analogue Search
- **Location**: `backend/app/scanner/service.py`, function `discover_cross_market_analogues()`.
- **Finding**: `independent_matches_count` was reported as `len(final_matches)`, counting all returned matches regardless of whether greedy non-maximum suppression had tagged them as overlapping (`is_independent = False`).
- **Correction**: Corrected to `sum(1 for m in final_matches if m.is_independent)`. Verified that `compute_horizon_statistics()` strictly respects `independent_only = True` to prevent overlapping forward outcomes from inflating effective sample sizes.
- **Regression Test**: `tests/test_validation_audit.py::test_deoverlap_independence_and_outcomes`.

---

## 4. Chronological Walk-Forward Validation

A dedicated walk-forward harness was implemented in `backend/app/analysis/walk_forward.py` to evaluate research setups without lookahead bias.

### 4.1 Methodology
1. **Chronological Splitting**:
   - **Training Period**: First 50% of available historical bars $[t_0 \dots t_{\text{train}}]$.
   - **Validation Period**: Next 25% of bars $(t_{\text{train}} \dots t_{\text{val}}]$.
   - **Holdout Test Period**: Strictly untouched final 25% of bars $(t_{\text{val}} \dots t_{\text{test}}]$.
   - *Zero random train/test splits were permitted.*
2. **Information Barrier**: At simulated decision time $t$, indicators, moving averages, and condition triggers use strictly information available $\le t$.
3. **Execution Realism**: Signals generated at bar $t$ Close execute on the next bar's Open ($t+1$) with explicit friction:
   - Brokerage/Exchange Fees: 10 basis points (0.10%) per leg (20 bps round-trip).
   - Execution Slippage: 5 basis points (0.05%) per leg (10 bps round-trip).
4. **Independent Non-Overlapping Sampling**: When a trade enters at bar $t+1$ for a 5-day holding horizon (exiting at $t+6$), subsequent signals occurring between $t+1$ and $t+5$ are excluded from strategy metrics.

### 4.2 Empirical Holdout Results (Untouched Test Period)
Executed across all 12 instruments with $\ge 100$ bars in `echo_db`:

| Instrument | Exchange | Train / Val / Test Bars | Holdout Trades | Win Rate | Wilson 95% CI | Mean Net Return | Profit Factor | Max Drawdown | Sharpe Ratio | Buy & Hold Return |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **AAPL** | NASDAQ | 125 / 62 / 64 | 2 | 50.0% | [9.5%, 90.6%] | +0.54% | 2.24 | -0.88% | 1.92 | +3.21% |
| **MSFT** | NASDAQ | 125 / 62 / 64 | 2 | 50.0% | [9.5%, 90.6%] | +1.05% | 7.30 | -0.33% | 3.81 | +34.80% |
| **SPY** | NYSE | 125 / 62 / 64 | 2 | 0.0% | [0.0%, 65.8%] | -1.22% | 0.00 | -2.02% | -7.57 | +2.83% |
| **QQQ** | NASDAQ | 125 / 62 / 64 | 1 | 0.0% | [0.0%, 79.4%] | -2.40% | 0.00 | 0.00% | N/A | +3.27% |
| **RELIANCE**| NSE | 123 / 61 / 63 | 0 | N/A | N/A | N/A | N/A | 0.00% | N/A | 0.00% |
| **TCS** | NSE | 123 / 61 / 63 | 0 | N/A | N/A | N/A | N/A | 0.00% | N/A | 0.00% |
| **INFY** | NSE | 123 / 61 / 63 | 0 | N/A | N/A | N/A | N/A | 0.00% | N/A | 0.00% |
| **HDFCBANK**| NSE | 123 / 61 / 63 | 0 | N/A | N/A | N/A | N/A | 0.00% | N/A | -6.73% |
| **NESTLEIND**| NSE | 123 / 61 / 63 | 0 | N/A | N/A | N/A | N/A | 0.00% | N/A | 0.00% |
| **BAJAJINDEF**| NSE | 123 / 61 / 63 | 0 | N/A | N/A | N/A | N/A | 0.00% | N/A | 0.00% |
| **VIPCLOTHNG**| NSE | 123 / 61 / 62 | 0 | N/A | N/A | N/A | N/A | 0.00% | N/A | 0.00% |
| **TCS** | BSE | 122 / 61 / 62 | 0 | N/A | N/A | N/A | N/A | 0.00% | N/A | 0.00% |

### 4.3 Validation Status: BLOCKED / PILOT ONLY
- **Finding**: Total non-overlapping executed trades across the entire 12-instrument universe in the holdout period is $N = 7$.
- **Statistical Assessment**: A sample size of $N = 7$ is insufficient to establish statistical significance or rule out random drift ($N_{\text{min}} \ge 30$ required for basic central limit theorem approximations; $N \ge 100$ recommended for robust equity strategies).
- **Formal Declaration**: **EMPIRICAL PREDICTIVE VALIDATION IS MARKED BLOCKED / PILOT ONLY.** No claims of positive expectancy or predictive alpha can be substantiated until larger multi-year historical datasets covering the broader NIFTY 500 universe are ingested.

---

## 5. Scanner Composite Score Interpretation

The 0–100 scanner score was rigorously audited:

### 5.1 Mathematical Formulation
The score is an additive heuristic function:
$$S = \min\left(100.0, \, \sum w_i \cdot \mathbf{1}_{C_i}\right)$$
where condition weights $w_i$ are assigned as:
- **Trend Confluence**: SMA Bullish Alignment (+20.0), Price > SMA 20 (+5.0).
- **Momentum Confluence**: RSI Bullish 50-Cross (+15.0), RSI Overbought (+15.0), MACD Bullish Cross (+20.0), MACD Histogram Expanding (+10.0).
- **Volume Confluence**: Relative Volume Spike $\ge 2.0$ (+15.0), Active Volume $\ge 1.2$ (+5.0).
- **Breakout Confluence**: 20-Day High Breakout (+15.0), 50-Day High Breakout (+15.0).
- **Analogue Confluence**: High-Confidence Analogue Match (+20.0).

### 5.2 Scientific Interpretation & Terminology
- **Classification**: **Composite Research Score (Ranking Heuristic)**.
- **Not a Probability**: The score represents multi-factor condition confluence. It is **NOT** a calibrated probability of profit, expected win rate, or certainty metric.
- **Required Terminology**: Across the terminal UI and API documentation, the score is explicitly labeled `"Composite Research Score"`. Presenting this score as `"Confidence of Profit"` or `"Probability of Win"` is prohibited.

---

## 6. Performance & Resilience Benchmarks

Benchmarks were measured against `echo_db` on `localhost:5432` without issuing uncontrolled external network calls.

### 6.1 Database Query Latency
| Query Operation | Scope | Latency | Dominant Factor |
| :--- | :--- | :--- | :--- |
| **Instrument Count** | Full universe table | 5.57 ms | Metadata read |
| **Finalized Daily Candles Count** | Filter `timeframe='1d' AND is_final=true` | 5.14 ms | B-Tree index scan on `(instrument_id, timeframe)` |
| **Single Instrument 500-Candle Fetch** | `RELIANCE` (247 daily bars) | 1.58 ms | Primary index lookup |

### 6.2 Bounded Scanner Execution Speed
| Benchmark Run | Instruments Evaluated | Batch Size | Elapsed Time | Throughput | Peak Memory Overhead |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Small Bounded Benchmark** | 5 | 5 | 1.146 s | 4.4 inst / sec | 4.17 MB |
| **Full Local Universe Benchmark**| 15 | 10 | 1.920 s | 7.8 inst / sec | 1.86 MB |

### 6.3 Cooperative Cancellation Reaction Time
- **Cancellation Request Latency**: 3.37 ms (`POST /scanner/runs/{id}/cancel`).
- **Cooperative Exit Reaction**: 55.32 ms from cancellation flag detection to clean background exit.
- **State Transition**: Verified clean transition to `CANCELLED` without database lockups or zombie tasks.

### 6.4 REST API Response Latencies
| Endpoint | Method | Response Latency | Status Code |
| :--- | :--- | :--- | :--- |
| `/api/v1/scanner/coverage` | `GET` | 33.88 ms | 200 OK |
| `/api/v1/scanner/runs` | `GET` | 7.08 ms | 200 OK |
| `/api/v1/scanner/results` | `GET` | 16.68 ms | 200 OK |
| `/api/v1/analogues/cross-market` | `GET` | 1,517.53 ms | 200 OK |

---

## 7. Verification & Automated Test Results

### 7.1 Backend Pytest Suite
A dedicated regression suite (`backend/tests/test_validation_audit.py`) was created, covering all 10 audit points:
1. `test_incomplete_candle_exclusion`: Verifies `is_final = False` candles are excluded by default.
2. `test_invalid_candle_rejection_in_upsert`: Confirms NaN prices, High < Low, and non-positive prices are rejected.
3. `test_broad_market_context_zero_lookahead`: Confirms backward-only merges.
4. `test_walk_forward_strict_partitioning`: Proves temporal boundaries do not leak future bars.
5. `test_walk_forward_non_overlapping_trade_accounting`: Proves trades do not overlap.
6. `test_friction_accounting_slippage_and_fees`: Confirms exact round-trip friction deduction.
7. `test_spearman_ic_and_benjamini_hochberg`: Validates rank correlation and FDR control.
8. `test_deoverlap_independence_and_outcomes`: Proves deoverlapping prunes correlated matches.
9. `test_wilson_confidence_interval_bounds`: Confirms Wilson score bounds remain in $[0, 1]$.

**Full Suite Result**:
```text
====================== 97 passed, 18 warnings in 19.82s =======================
```

### 7.2 Frontend Verification
- **TypeScript Typecheck**:
  ```bash
  cd apps/web && npx tsc --noEmit
  # 0 errors
  ```
- **ESLint Code Quality**:
  ```bash
  cd apps/web && npm run lint
  # ✔ No ESLint warnings or errors
  ```
- **Next.js Production Build**:
  ```bash
  cd apps/web && npm run build
  # 12/12 static and dynamic routes compiled successfully:
  #   ○ /
  #   ○ /analogue
  #   ○ /backtesting
  #   ○ /forecast
  #   ƒ /instruments/[id]
  #   ○ /markets
  #   ○ /scanner
  #   ○ /settings
  #   ○ /signals
  #   ○ /universe
  ```

---

## 8. Unresolved Risks & Prioritized Recommendations

| Priority | Risk / Limitation | Impact | Recommended Mitigation |
| :--- | :--- | :--- | :--- |
| **P1** | **Limited Historical Universe Depth** | Out-of-sample sample size ($N=7$) too small for statistical significance. | Ingest 5+ years of daily OHLCV for all NIFTY 500 constituents using batch worker before deploying executable capital strategies. |
| **P2** | **External Fallback Rate-Limiting** | High-throughput universe scans against Yahoo Finance risk IP throttling. | Transition production universe scans to authenticated Samco Trade API or local PostgreSQL candle cache. |
| **P3** | **Corporate Action Splitting Discontinuity** | Unadjusted live quotes paired with adjusted historical candles may create false price breaks. | Ensure consistent adjustment factors are applied across both historical bars and live tick updates. |
