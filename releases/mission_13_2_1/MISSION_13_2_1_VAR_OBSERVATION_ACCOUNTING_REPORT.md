# ECHO INTELLIGENCE — MISSION 13.2.1 VAR OBSERVATION ACCOUNTING REPORT

**Mission Classification:** P0 Acceptance Remediation  
**Endpoint Scrutinized:** `POST /api/v1/market-data/portfolio-var`  
**Backend Handler:** `backend/app/api/v1/endpoints/market_data.py::calculate_portfolio_var`  
**Test Suite:** `backend/tests/test_portfolio_var_deterministic.py` (23 tests passed)

---

## 1. Accounting Discrepancy & Root Cause Analysis

In previous versions:
1. `actual_observation_count` was computed only *after* dropping rows containing NaNs. Rows dropped due to missing quotes (e.g. market holidays or desynchronized asset calendars) disappeared silently.
2. Calendar lookback enforced `datetime.now(timezone.utc)`, which made deterministic testing against fixed historical benchmark fixtures impossible.
3. Users and quantitative callers could not specify exact trading-session lookbacks (`lookback_trading_sessions`), having to rely solely on calendar day windows.

## 2. Remediated Accounting Logic

### 2.1 Pre-Drop Observation Accounting
Before performing `.dropna()` on the aligned price dataframe:
- `missing_count`: Count of aligned rows where at least one asset had a missing or non-finite price.
- `missing_observation_count`: Returned in the API response.
- `actual_observation_count`: Number of complete daily return vectors used in empirical simulation.
- `total_aligned_sessions`: $N_{\text{aligned}} = N_{\text{returns}} + N_{\text{missing}}$.

### 2.2 Exact Calendar & Trading Session Boundary Enforcement
- **Calendar Lookback:** If `lookback_calendar_days` is provided, the window starts at $(T_{\text{latest}} - \Delta_{\text{days}})$ and ends at $T_{\text{latest}}$. The dates are returned in `calendar_start_date` and `calendar_end_date`.
- **Trading Session Lookback:** If `lookback_trading_sessions` is provided, the tail $K$ trading sessions of the aligned return series are sliced directly ($K \ge 20$).

### 2.3 Mathematical Invariance
- Empirical quantile calculation:
  $$VaR_{\alpha} = -Q_{\alpha}(R_p)$$
  Where $R_p = \sum_i w_i R_{i,t}$, with weights normalized such that $\sum w_i = 1.0$.
- Monotonicity: Higher portfolio volatility or longer holding horizon produces strictly higher VaR.
- Symmetry: Equal opposing weights in identical assets yield zero portfolio variance.

---

## 3. Deterministic Verification

All 23 deterministic tests in `test_portfolio_var_deterministic.py` passed:
- Boundary enforcement verified for 30, 60, and 90 calendar days.
- Exact slice length verified for `lookback_trading_sessions: 25`.
- Pre-drop missing observation accounting verified when assets have differing exchange holidays.
