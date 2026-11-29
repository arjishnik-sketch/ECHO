# ECHO INTELLIGENCE — MISSION 13.2 FINDINGS REGISTER
## Defect Catalog, Mathematical Analysis & Remediation Specifications

**Date:** 2026-11-29  
**Repository:** `D:\AI\Projects\ECHO`  
**Classification:** Corrective Engineering Findings Register  

---

### Finding 1: Critical Positional Weight Misalignment in Portfolio VaR

- **File & Line:** `backend/app/api/v1/endpoints/market_data.py`, lines 324-327.
- **Defective Code:**
  ```python
  sub_returns = returns[[t for t in yf_tickers if t in returns.columns]]
  port_ret = sub_returns.dot(weights[: len(sub_returns.columns)])
  ```
- **Mathematical Defect:**
  Suppose the portfolio has 3 positions:
  1. `RELIANCE.NS` with weight $w_1 = 0.50$
  2. `TCS.NS` with weight $w_2 = 0.30$
  3. `HDFCBANK.NS` with weight $w_3 = 0.20$
  
  If `RELIANCE.NS` is missing from `returns.columns`, `sub_returns.columns` becomes `['TCS.NS', 'HDFCBANK.NS']`.
  `weights[:2]` evaluates to `[0.50, 0.30]`.
  The matrix multiplication computes:
  $$R_p = 0.50 \cdot R_{TCS} + 0.30 \cdot R_{HDFCBANK}$$
  TCS erroneously inherits the 50% weight of RELIANCE, HDFCBANK inherits the 30% weight of TCS, and the true weights are scrambled!
- **Remediation Specification:**
  Never use positional slicing. Maintain an explicit dictionary mapping normalized ticker symbols to weights: `{ticker: weight}`.
  If an instrument is missing:
  1. If strict policy is enforced, fail with `has_sufficient_data: False` and specify the missing ticker.
  2. If renormalization is requested, explicitly re-normalize weights: $w_i' = \frac{w_i}{\sum_{k \in \text{valid}} w_k}$ and declare the adjustment in the response metadata.

---

### Finding 2: Inaccurate Exchange Symbol Mapping for Indian Markets

- **File & Line:** `backend/app/api/v1/endpoints/market_data.py`, line 287.
- **Defective Code:**
  ```python
  yf_sym = f"{sym}.NS" if p.exchange.upper() in ["NSE", "BSE"] else sym
  ```
- **Defect:**
  BSE-listed equities are suffixed with `.NS` (National Stock Exchange) rather than `.BO` (Bombay Stock Exchange). This causes BSE instruments to either fetch the wrong exchange's data or fail completely.
- **Remediation Specification:**
  Implement explicit `normalize_exchange_ticker(symbol: str, exchange: str) -> str`:
  - `NSE` $\rightarrow$ `{symbol}.NS`
  - `BSE` $\rightarrow$ `{symbol}.BO`
  - `NASDAQ`, `NYSE`, `AMEX`, `US` $\rightarrow$ `{symbol}`
  - Unsupported exchanges must raise an explicit validation error.

---

### Finding 3: Lookback Period Enforcement & Actual Observation Reporting

- **File & Line:** `backend/app/api/v1/endpoints/market_data.py`, line 305.
- **Defective Code:**
  ```python
  df = yf.download(yf_tickers, period="6mo", interval="1d", progress=False)["Close"]
  ```
- **Defect:**
  The download hardcodes a `"6mo"` period, ignoring the caller's `payload.lookback_days` parameter. Furthermore, `sample_size_days` was returned without verifying the date window or reporting the start/end dates.
- **Remediation Specification:**
  Map `lookback_days` to an exact date range:
  `start_date = end_date - timedelta(days=lookback_days + buffer)`
  Slice the return series to the requested observation window.
  Return: `requested_lookback_days`, `actual_observation_count`, `first_observation_date`, `last_observation_date`, and `missing_observation_count`.

---

### Finding 4: Inconsistent Market Regime Minimum Observations

- **File & Line:** `backend/app/api/v1/endpoints/market_data.py`, lines 216-252.
- **Defective Code:**
  ```python
  if hist_nifty is not None and not hist_nifty.empty and len(hist_nifty) >= 5:
      ...
      calculation_methodology="... over 20 daily sessions."
  ```
- **Defect:**
  The endpoint claimed a methodology of $>20$ daily sessions, but accepted as few as 5 observations, yielding statistically noisy, uncalibrated volatility estimates.
- **Remediation Specification:**
  Enforce a strict minimum of at least 20 valid trading sessions before returning `CALCULATED_EMPIRICAL`. If $<20$, return `regime_classification: "INSUFFICIENT_OBSERVATIONS"` and `feed_status: "UNAVAILABLE"`.

---

### Finding 5: Conflated Realized Volatility with Directional Market Expansion

- **File & Line:** `backend/app/api/v1/endpoints/market_data.py`, lines 237-245.
- **Defective Code:**
  ```python
  if realized_vol < 15.0:
      regime = "LOW VOLATILITY / EXPANSION"
  elif realized_vol < 24.0:
      regime = "NORMAL / TRENDING"
  else:
      regime = "ELEVATED VOLATILITY / REGIME COMPRESSION"
  ```
- **Defect:**
  Volatility is an undirected second-moment statistic. Labeling low volatility as "Expansion" or normal volatility as "Trending" without trend indicators (SMA slope, ADX, or directional momentum) is mathematically unjustified.
- **Remediation Specification:**
  Use neutral, statistically defensible regime classifications:
  - $\sigma_{ann} < 15.0\%$: `"LOW_VOLATILITY"`
  - $15.0\% \le \sigma_{ann} \le 25.0\%$: `"MODERATE_VOLATILITY"`
  - $\sigma_{ann} > 25.0\%$: `"ELEVATED_VOLATILITY"`
  Report directional trend as a separate field only when calculated from directional metrics.

---

### Finding 6: Misleading Provider Health & Unverified Licensing Claims

- **File & Line:** `backend/app/api/v1/endpoints/market_data.py`, lines 375-470.
- **Defects:**
  1. Reported Samco as `READY_ON_DEMAND` if `SAMCO_API_KEY` was present without testing authentication.
  2. Synthesized static legal licensing claims (`"Class A (Personal Research)"`, `"Class B (Developer Free Tier)"`) without legal verification.
  3. Twelve Data demo access conflated with verified production access.
- **Remediation Specification:**
  Decompose provider telemetry into independent operational dimensions:
  - `configuration_status`: `CONFIGURED` vs `UNCONFIGURED`
  - `authentication_status`: `AUTHENTICATED`, `AUTH_REQUIRED`, `CONFIGURED_NOT_VERIFIED`
  - `reachability_status`: `REACHABLE`, `UNREACHABLE`, `TIMEOUT`
  - `payload_validity`: `VALID`, `INVALID`, `UNCHECKED`
  - `data_availability`: `AVAILABLE`, `UNAVAILABLE`
  - `licensing_status`: `UNVERIFIED` (honest default unless authoritative repository agreement exists)

---

### Finding 7: Frontend False Live Default in MarketRegimeWidget

- **File & Line:** `apps/web/components/terminal/MarketRegimeWidget.tsx`, line 58.
- **Defective Code:**
  ```tsx
  <span>STATUS: {feedStatus || "CONNECTED"}</span>
  ```
- **Defect:**
  If `feedStatus` is missing, undefined, or empty, the UI falsely claimed `"CONNECTED"`.
- **Remediation Specification:**
  Default to `"UNKNOWN"` or `"UNAVAILABLE"` and display appropriate amber/slate styling rather than emerald green.

---

### Finding 8: Provider Harness Multi-Dimensional Criteria & yfinance Metadata Synthesis

- **File & Line:** `backend/scripts/test_market_data_providers.py`, lines 85, 112-114.
- **Defects:**
  1. `test_passed` ignored `ohlc_valid`.
  2. Fabricated `http_status=200`, `content_type="application/json"`, and `response_size_bytes=1024` for library-level `yfinance` calls.
- **Remediation Specification:**
  Require all dimensions: `transport_valid`, `status_valid`, `content_type_valid`, `schema_valid`, `records_valid`, `ohlc_valid`, `timestamp_valid`, `provenance_valid`.
  For library calls without raw HTTP exposure, report transport attributes as `NOT_APPLICABLE` or `UNAVAILABLE`.
