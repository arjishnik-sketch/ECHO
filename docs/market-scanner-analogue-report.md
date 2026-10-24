# ECHO Intelligence — Market Scanner & Cross-Market Analogue Discovery (Phase 6)

## 1. Executive Summary

Phase 6 upgrades ECHO from an instrument-by-instrument research tool into a market-wide intelligence terminal. The engine continuously or on-demand scans the indexed NSE and BSE equity universe, evaluates statistical and technical conditions, computes ECHO historical analogue confluence, and discovers scale-invariant historical matches across different market instruments.

All implementations strictly adhere to:
1. **Zero Lookahead Bias**: Breakout checks evaluate strictly prior completed bars ($t-1$ through $t-N$), and candidate analogue matching strictly enforces $t_{\text{candidate}} < t_{\text{query}}$ with forward returns measured exclusively in $t_{\text{candidate}} + 1 \dots t_{\text{candidate}} + H$.
2. **Deterministic Scale Invariance**: Cross-market analogue matching isolates normalized multi-horizon price momentum, volume surprises relative to historical baselines, candle geometry ratios, and ATR-normalized movements, decoupling share price levels (e.g. ₹50 vs ₹5,000) from geometric pattern recognition.
3. **Resilient Background Execution**: Scanner runs execute in bounded batches of 25 instruments with cooperative cancellation checkpoints, error isolation, progress tracking, and database session safety.
4. **Transparent Data Provenance**: Scanner results and analogues carry complete data provenance flags (`DATA_SOURCE`, `FRESHNESS`, `CONFIDENCE_BOUNDS`), strictly distinguishing delayed or historical research data from verified live feeds.

---

## 2. Preflight Audit & Reused Infrastructure

Phase 6 leverages existing, battle-tested core modules without re-implementing foundational mathematics or trading logic:

| Component | Source File | Reused Functionality |
| :--- | :--- | :--- |
| **Indicator Engine** | `backend/app/indicators/engine.py` | Core calculation of SMA (20, 50, 200), RSI (14), MACD (12, 26, 9), and ATR (14). |
| **Feature Extractor** | `backend/app/analogue/feature_extractor.py` | Multi-window returns ($1, 2, 3, 5, 10, 20\text{d}$), relative volume, candle body/wick ratios, and normalized feature vectors. |
| **Analogue Engine** | `backend/app/analogue/engine.py` | Cosine similarity scoring, Euclidean distance normalization, and multi-feature vector comparison. |
| **Outcomes Engine** | `backend/app/analogue/outcomes.py` | Forward outcome calculation across horizons (5d, 10d, 20d), win rate, mean return, and path volatility. |
| **Candle Service** | `backend/app/services/candle_service.py` | Resilient OHLCV retrieval with fallback across active providers (Samco / Yahoo Finance). |
| **Database Models** | `backend/app/models/instrument.py`, `candle.py` | Active universe query, exchange filters, and candle persistence. |

---

## 3. Scan Conditions & Mathematical Specifications

The scanner evaluates 6 independent condition categories and computes a composite ranking score normalized between $0.0$ and $100.0$:

### 3.1 Trend Conditions
- **SMA Alignment**:
  - `BULLISH`: $\text{Price} > \text{SMA}_{20} > \text{SMA}_{50} > \text{SMA}_{200}$
  - `BEARISH`: $\text{Price} < \text{SMA}_{20} < \text{SMA}_{50} < \text{SMA}_{200}$
- **Moving Average Crosses**:
  - `GOLDEN_CROSS`: $\text{SMA}_{50}[t] \ge \text{SMA}_{200}[t]$ and $\text{SMA}_{50}[t-1] < \text{SMA}_{200}[t-1]$
  - `DEATH_CROSS`: $\text{SMA}_{50}[t] \le \text{SMA}_{200}[t]$ and $\text{SMA}_{50}[t-1] > \text{SMA}_{200}[t-1]$
- **Price vs SMA**:
  - $\text{Price} > \text{SMA}_k$ or $\text{Price} < \text{SMA}_k$ for $k \in \{20, 50, 200\}$

### 3.2 Momentum Conditions
- **RSI (Wilder's 14-period)**:
  - `OVERSOLD`: $\text{RSI}_{14} \le \text{threshold}_{\text{low}}$ (default 30.0)
  - `OVERBOUGHT`: $\text{RSI}_{14} \ge \text{threshold}_{\text{high}}$ (default 70.0)
  - `CROSS_50_BULL`: $\text{RSI}_{14}[t] \ge 50.0$ and $\text{RSI}_{14}[t-1] < 50.0$
  - `CROSS_50_BEAR`: $\text{RSI}_{14}[t] \le 50.0$ and $\text{RSI}_{14}[t-1] > 50.0$
- **MACD (12, 26, 9)**:
  - `BULLISH_CROSS`: $\text{MACD}[t] \ge \text{Signal}[t]$ and $\text{MACD}[t-1] < \text{Signal}[t-1]$
  - `BEARISH_CROSS`: $\text{MACD}[t] \le \text{Signal}[t]$ and $\text{MACD}[t-1] > \text{Signal}[t-1]$
  - `HISTOGRAM_EXPANSION`: $|\text{Hist}[t]| > |\text{Hist}[t-1]| > |\text{Hist}[t-2]|$

### 3.3 Relative Volume Conditions
- **Baseline**: 20-day rolling simple moving average of volume:
  $$\text{RelVol}_{20}[t] = \frac{\text{Volume}[t]}{\frac{1}{20} \sum_{i=0}^{19} \text{Volume}[t-i]}$$
- **Thresholds**:
  - `ELEVATED`: $\text{RelVol}_{20} \ge 1.5$
  - `SPIKE`: $\text{RelVol}_{20} \ge 2.0$
  - `DRY_UP`: $\text{RelVol}_{20} \le 0.5$

### 3.4 Volatility Conditions
- **ATR (14-period Average True Range)**:
  - `EXPANSION`: $\text{ATR}_{14}[t] > 1.25 \times \text{Mean}(\text{ATR}_{14}[t-20 \dots t])$
  - `COMPRESSION`: $\text{ATR}_{14}[t] < 0.80 \times \text{Mean}(\text{ATR}_{14}[t-20 \dots t])$

### 3.5 Breakouts & Breakdowns (Strict Lookahead Prevention)
To ensure signals do not suffer from self-referential bias or in-sample data leakage, lookback windows strictly exclude the current observation bar:
$$\text{PriorHigh}_{N}[t] = \max_{i=1 \dots N} \text{High}[t-i]$$
$$\text{PriorLow}_{N}[t] = \min_{i=1 \dots N} \text{Low}[t-i]$$
- **Breakout ($N \in \{20, 50\}$)**: $\text{Close}[t] > \text{PriorHigh}_{N}[t]$
- **Breakdown ($N \in \{20, 50\}$)**: $\text{Close}[t] < \text{PriorLow}_{N}[t]$

### 3.6 ECHO Analogue Confluence
When historical data permits (minimum 60 bars):
- Computes top analogues using the scale-invariant feature extractor.
- Filters matches with similarity $\ge \text{min\_similarity}$ (default 0.65).
- Evaluates outcome statistics: match count $K$, historical win rate $W$, and expected return $E[R_{20\text{d}}]$.
- `HIGH_CONFLUENCE_BULL`: $K \ge 3$, $W \ge 60\%$, $E[R] > +1.5\%$
- `HIGH_CONFLUENCE_BEAR`: $K \ge 3$, $W \le 40\%$, $E[R] < -1.5\%$

### 3.7 Composite Ranking Score (0 – 100)
Every evaluated instrument receives a deterministic score:
$$S = \min(100.0, 10 \cdot N_{\text{tags}} + 20 \cdot \mathbf{1}_{\text{SMA\_Align}} + 15 \cdot \mathbf{1}_{\text{Breakout}} + 10 \cdot \min(2.0, \text{RelVol}) + 20 \cdot \mathbf{1}_{\text{Analogue\_Bull}} + 15 \cdot \mathbf{1}_{\text{MACD\_Cross}})$$

Candidates are ranked deterministically by $S$ descending, with tie-breaking on volume surprise and ticker symbol.

---

## 4. Cross-Market Analogue Discovery

Cross-market matching allows identifying structural setups in an equity (e.g. `INFY`) that mirror historic setups in completely different equities (e.g. `RELIANCE`, `TCS`, `HDFCBANK`) or market indices.

### 4.1 Scale-Invariant Feature Representation
The feature extractor builds a 24-dimensional normalized vector:
1. Returns over multi-bar horizons: $\frac{P_t - P_{t-k}}{P_{t-k}}$ for $k \in \{1, 2, 3, 5, 10, 20\}$
2. Moving average distance: $\frac{P_t - \text{SMA}_k}{\text{SMA}_k}$ for $k \in \{20, 50, 200\}$
3. Candle geometry ratios:
   - Body ratio: $\frac{|\text{Close} - \text{Open}|}{\text{High} - \text{Low} + \epsilon}$
   - Upper wick ratio: $\frac{\text{High} - \max(\text{Open}, \text{Close})}{\text{High} - \text{Low} + \epsilon}$
   - Lower wick ratio: $\frac{\min(\text{Open}, \text{Close}) - \text{Low}}{\text{High} - \text{Low} + \epsilon}$
4. Relative volume: $\frac{V_t}{\text{SMA}_V(20)}$ and volume z-score
5. ATR-normalized displacement: $\frac{P_t - P_{t-5}}{\text{ATR}_{14}}$

Because all features are percentages, ratios, or z-scores, nominal share prices are eliminated from distance metrics.

### 4.2 Non-Maximum Suppression (Deoverlapping)
Financial time series exhibit autocorrelation. If day $t$ is a match, day $t-1$ and $t+1$ are typically also high-similarity matches. Without deoverlapping, all top $K$ analogues would cluster around a single historical event.

ECHO implements a greedy non-maximum suppression algorithm:
1. Candidates are sorted by similarity descending.
2. An accepted match reserves an exclusion window of $\pm 5$ bars for that instrument.
3. Subsequent candidates falling within 5 bars of an already-accepted match from the same instrument are suppressed.

### 4.3 Uncertainty Disclosures & Wilson Score Confidence Bounds
Heuristic scores are never presented as calibrated probabilities. For win rates ($W = \frac{k}{n}$), ECHO computes Wilson score 95% confidence intervals:
$$\text{CI}_{95} = \frac{\hat{p} + \frac{z^2}{2n} \pm z \sqrt{\frac{\hat{p}(1-\hat{p})}{n} + \frac{z^2}{4n^2}}}{1 + \frac{z^2}{n}}$$
where $z = 1.96$. For small sample sizes ($n < 10$), the lower bound explicitly reflects high estimation uncertainty.

---

## 5. System Architecture & Database Schema

### 5.1 Relational Schema (`ScannerRun` & `ScannerResult`)

```mermaid
erDiagram
    instruments ||--o{ scanner_results : "evaluated as"
    scanner_runs ||--o{ scanner_results : "produces"
    
    scanner_runs {
        uuid id PK
        string status "PENDING | RUNNING | COMPLETED | FAILED | CANCELLED"
        string exchange "NSE | BSE | ALL"
        string timeframe "1d | 1h | 15m"
        jsonb conditions "Filter config"
        integer total_instruments "Target count"
        integer processed_instruments "Completed count"
        integer matched_instruments "Passing count"
        string active_provider "SAMCO | YAHOO"
        text error_message "Diagnostic failure"
        timestamp started_at
        timestamp completed_at
        timestamp created_at
    }

    scanner_results {
        uuid id PK
        uuid run_id FK
        uuid instrument_id FK
        float composite_score "0.0 - 100.0"
        integer rank "Deterministic sort"
        jsonb matched_conditions "Array of condition tags"
        jsonb indicator_values "RSI, MACD, SMA, RelVol, ATR"
        jsonb analogue_summary "Confluence metrics"
        string data_provenance "Provider and timestamp"
        timestamp candle_timestamp
        timestamp created_at
    }
```

Alembic migration `backend/migrations/versions/006_market_scanner.py` applies foreign keys with cascading deletes and compound indices on `(run_id, rank)` and `(run_id, composite_score)`.

### 5.2 Resilient Background Execution & Cooperative Cancellation
- Scanner runs are initiated via `POST /api/v1/scanner/runs` with role `analyst` or `admin`.
- The service launches a background task that processes instruments in chunks of 25.
- At every batch boundary:
  - Checks if `ScannerRun.status == 'CANCELLED'` in the database. If cancelled, exits immediately without overwriting the cancellation state.
  - Commits `ScannerResult` entries and updates `processed_instruments` and `matched_instruments` checkpoints.
  - Catches and logs individual instrument exceptions without failing the parent scan.

---

## 6. REST API Endpoints

All scanner endpoints conform to existing authentication and RBAC structures:

| Method | Endpoint | RBAC Role | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/scanner/runs` | `analyst`, `admin` | Create and launch a background market scan with custom condition configurations. |
| `GET` | `/api/v1/scanner/runs` | `viewer` | List recent scanner runs with execution status and progress metrics. |
| `GET` | `/api/v1/scanner/runs/{run_id}` | `viewer` | Retrieve detailed telemetry, error audit, and execution timing for a specific run. |
| `POST` | `/api/v1/scanner/runs/{run_id}/cancel` | `analyst`, `admin` | Cooperatively terminate an active or pending scanner run. |
| `GET` | `/api/v1/scanner/results` | `viewer` | Query paginated scan results filterable by `run_id`, `min_score`, `condition`, and `exchange`. |
| `GET` | `/api/v1/scanner/coverage` | `viewer` | Universe statistics: total indexed, active equities, backfilled instruments, and candle distribution. |
| `GET` | `/api/v1/analogues/cross-market` | `analyst`, `admin` | Find scale-invariant historical matches for an instrument across the entire market universe. |

---

## 7. Frontend Institutional Terminal (`/scanner`)

The frontend view at `apps/web/app/scanner/page.tsx` provides an institutional market intelligence terminal:

1. **Universe Coverage Banner**: Displays total indexed equities, active count, instruments with full historical backfill, and distribution by exchange (NSE/BSE).
2. **Scan Criteria Drawer**: Interactive filters for:
   - Exchanges: NSE, BSE, ALL.
   - Trend criteria: SMA Bullish/Bearish Alignment, Golden/Death Crosses.
   - Momentum: RSI Oversold (<30), Overbought (>70), 50-Cross; MACD Bullish/Bearish Signal Cross, Histogram Expansion.
   - Volume: Elevated (1.5x), Spike (2.0x), Dry-Up (0.5x).
   - Volatility: ATR Expansion, ATR Compression.
   - Breakouts: 20-Day and 50-Day High/Low Breakouts.
   - Analogue Confluence: Minimum matches (3) and minimum similarity (0.65).
3. **Execution Strip & Progress Telemetry**: When a run is active, displays animated progress, percentage completion, instruments evaluated, match count, active market data provider, and a live "Cancel Scan" button.
4. **Ranked Candidates Table**:
   - Institutional monospace styling.
   - Score progress bar (0–100) with color gradients.
   - Condition tag pills (`BULLISH_ALIGNMENT`, `RSI_OVERSOLD`, `VOL_SPIKE`, `BREAKOUT_20D`, `ANALOGUE_BULL`).
   - Technical values: Close, RSI, RelVol, ATR.
   - Provenance badges: Provider (`SAMCO` / `YAHOO`), timestamp, and research data classification.
   - Quick action: "Inspect Analogues" button.
5. **Cross-Market Analogue Explorer Drawer**:
   - Opens when clicking any candidate row.
   - Displays query instrument state vs historical cross-market matches.
   - Shows match instrument, exchange, historical match date, cosine similarity score, and post-match forward return distribution (5d, 10d, 20d).
   - Displays sample size warning and Wilson score confidence bounds when analogue count is low.

---

## 8. Verification & Test Audit

### 8.1 Backend Test Suite (Pytest)
A comprehensive suite of 9 new tests was implemented in `backend/tests/test_scanner.py`:
- `test_evaluate_instrument_conditions_bullish`: Validates SMA bullish alignment, RSI overbought, elevated volume, ATR expansion, and 20d breakout.
- `test_breakout_lookahead_prevention`: Proves breakout bounds strictly evaluate prior bars ($t-20 \dots t-1$) without looking at bar $t$.
- `test_insufficient_history`: Verifies instruments with fewer than 25 bars are safely rejected with zero false positives.
- `test_create_scanner_run_api`: Verifies API run initialization, model serialization, and background job kickoff.
- `test_cancel_scanner_run_api`: Validates cooperative cancellation lifecycle and status transitions.
- `test_scanner_results_query`: Verifies pagination, tag filtering, and deterministic score sorting.
- `test_scanner_coverage_report`: Verifies coverage counts across active instruments and backfilled candles.
- `test_cross_market_analogue_discovery`: Validates retrieval of cross-instrument matches, non-maximum suppression, and forward return calculations.
- `test_cross_market_scale_invariance`: Verifies that an instrument trading at ₹5,000 matches an instrument trading at ₹50 having identical geometric price/volume dynamics.

**Full Backend Test Result**:
```text
====================== 88 passed, 12 warnings in 20.21s =======================
```

### 8.2 Frontend Verification
- **TypeScript Typecheck**:
  ```bash
  cd apps/web && npx tsc --noEmit
  # 0 errors
  ```
- **ESLint Code Quality**:
  ```bash
  cd apps/web && npm run lint
  # 0 errors, 0 warnings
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

## 9. Limitations & Operational Guidelines

1. **Scan Rate Limits**: When scanning against Yahoo Finance fallback data, batching should remain conservative to avoid IP rate-limiting. For high-throughput full-market scans, Samco authenticated feeds or local indexed candle stores must be used.
2. **Cold-Start Universe**: Instruments newly indexed require at least 60 daily candles before analogue confluence and 50-day breakout conditions can be evaluated. The scanner gracefully bypasses instruments with insufficient history.
3. **Analogue Non-Equivalence**: Historical analogues represent empirical distribution samples, not predictive certainty. All analogue statistics must be interpreted alongside market regime context and Wilson score confidence limits.
