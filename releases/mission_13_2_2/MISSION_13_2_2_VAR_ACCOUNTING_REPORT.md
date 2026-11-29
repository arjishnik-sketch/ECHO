# MISSION 13.2.2 — PORTFOLIO VAR QUANTITATIVE ACCOUNTING REPORT

**Target Endpoint:** `POST /api/v1/market-data/portfolio-var`  
**Source File:** `backend/app/api/v1/endpoints/market_data.py`  
**Test Suite:** `backend/tests/test_portfolio_var_deterministic.py` (26 tests, 100% passing)  

---

## 1. Accounting Vulnerabilities Remediated

In previous implementations:
1. `missing_obs_count` was accumulated across the entire raw DataFrame index rather than the user-requested window `[cutoff_date, latest_date]`. Consequently, if a stock was not listed 3 years ago, historical exchange holidays or unaligned trading dates far in the past leaked into the calculation window penalty.
2. Prices that were non-finite (`+inf`, `-inf`, `NaN`) or non-positive (`<= 0`) were not strictly intercepted during window observation counting, potentially causing unhandled mathematical errors or distorted return vectors.

## 2. Remediated Algorithm Specification

The calculation window is strictly scoped prior to any statistical calculation:

```python
# 1. Establish calendar window boundaries
latest_date_str = sorted_dates[-1]
latest_dt = datetime.strptime(latest_date_str, "%Y-%m-%d").date()
cutoff_dt = latest_dt - timedelta(days=lookback_calendar_days)
cutoff_date = cutoff_dt.strftime("%Y-%m-%d")

# 2. Slice DataFrame strictly to requested calendar window
window_df = raw_portfolio_df[(raw_portfolio_df.index >= cutoff_date) & (raw_portfolio_df.index <= latest_date_str)]

# 3. Identify missing sessions strictly within window
# A session is deemed missing if any asset has NaN, <= 0, or non-finite price
missing_dates = []
for dt_idx, row in window_df.iterrows():
    is_missing = False
    for sym in portfolio.symbols:
        val = row.get(sym)
        if pd.isna(val) or not math.isfinite(val) or val <= 0:
            is_missing = True
            break
    if is_missing:
        missing_dates.append(dt_idx)

missing_obs_count = len(missing_dates)

# 4. Clean aligned returns computed only on valid observations
clean_window_df = window_df.drop(index=missing_dates)
returns_df = clean_window_df.pct_change().dropna()
```

## 3. Mathematical Verification

The deterministic test suite verifies:
- **Observation Leakage Prevention:** Missing observations situated 1 day *prior* to `cutoff_date` are strictly excluded from `missing_obs_count`.
- **Observation Inclusion:** Missing observations situated exactly *at* `cutoff_date` or *inside* the window are correctly counted.
- **Multiple Asset Collapse:** If 3 assets are missing on the same calendar session, `missing_obs_count` increases by exactly 1 session, preserving session-level accounting truthfulness.
- **Non-Finite Interception:** Values of `+inf`, `-inf`, and `NaN` are intercepted, counted as missing sessions, and excluded from return calculation.
- **Deterministic VaR & CVaR:** Parametric (Gaussian), Historical, and Monte Carlo (10,000 simulations seeded) match exact mathematical bounds.
