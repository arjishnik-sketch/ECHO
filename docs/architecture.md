# ECHO Intelligence — Architecture Overview

**ECHO** (Evidence-driven Cross-market Historical Observation) is a private, team-oriented market intelligence, historical analogue retrieval, and backtesting platform covering Indian (**NSE**, **BSE**) and Global (**NASDAQ**, **NYSE**) equities.

The core differentiator is **Historical Analogue Retrieval & Walk-Forward Validation**: rather than relying on black-box neural forecasters or synthetic price predictions, ECHO vectorizes market setups using scale-invariant features, queries a high-dimensional index of historical price action, isolates historically similar market conditions, derives empirical outcome distributions, generates explainable rule-based signals, and verifies strategies via walk-forward backtesting.

---

## 1. System Topology

```
+-----------------------------------------------------------------------------------+
|                              ECHO Frontend (Next.js 14)                            |
|  - Dark-First Institutional Terminal Aesthetic                                    |
|  - TradingView Lightweight Charts (Candlesticks + Volume Histograms)               |
|  - Views: Overview | Markets | Instrument Deep Dive | Analogue Explorer           |
|           Forecast | Signals | Backtest Studio | Settings & RBAC                  |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          | HTTP / REST (X-API-Key / Bearer Token)
                                          v
+-----------------------------------------------------------------------------------+
|                           FastAPI Backend & Security Gate                         |
|  - App Router: /api/v1/{health, ready, markets, instruments, analogue, signals,   |
|                         backtesting}                                              |
|  - RBAC Engine: admin, analyst, viewer roles with audit logging                   |
|  - Pydantic v2 Type-Safe Contracts & Validation Envelopes                         |
|  - Custom Exception Hierarchy (EchoException, ResourceNotFound, ProviderUnavail) |
+-------------------+-----------------------------------------+---------------------+
                    |                                         |
     SQLAlchemy 2.0 |                                         | Data Provider ABC
                    v                                         v
+-----------------------------------+     +-----------------------------------------+
|     PostgreSQL 16 Persistence     |     |      Market Data Provider Factory        |
|  - data_sources                   |     |  - YahooFinanceProvider (Active)        |
|  - market_sessions                |     |    * Delayed 15m (Personal Research)    |
|  - instruments                    |     |    * NSE, BSE, NASDAQ, NYSE               |
|  - ohlcv_candles                  |     |    * Automated TLS fingerprint handling |
|    * (inst_id, timeframe, ts) UQ  |     |  - Pluggable Interface for Enterprise   |
|    * UTC Normalization            |     |    Feeds (Polygon, Tiingo, Direct Feed) |
|  - analogue_runs                  |     +-----------------------------------------+
|  - backtest_runs                  |
+-----------------------------------+
```

---

## 2. Core Engines & Mathematical Formulations

### A. Scale-Invariant Feature Engineering
Market features must be scale-invariant so that low-priced and high-priced instruments (e.g. ₹50 vs ₹3000, or $20 vs $500) can be compared directly without price-level distortion:
1. **Multi-Window Returns**: Percentage price changes over 1, 3, 5, 10, and 20 bars:
   $$R_k = \frac{P_t - P_{t-k}}{P_{t-k}}$$
2. **Relative Volume (RVOL)**:
   $$\text{RVOL} = \frac{V_t}{\text{SMA}(V, 20)}$$
3. **Volume Surprise (z-score)**: Standardized deviation of volume relative to rolling mean and standard deviation:
   $$Z_V = \frac{V_t - \mu_V}{\sigma_V}$$
4. **Candle Geometry Ratios**: Normalized body and upper/lower wick proportions:
   $$\text{Body Ratio} = \frac{|\text{Close} - \text{Open}|}{\text{High} - \text{Low} + \epsilon}$$
   $$\text{Upper Wick} = \frac{\text{High} - \max(\text{Open}, \text{Close})}{\text{High} - \text{Low} + \epsilon}$$
   $$\text{Lower Wick} = \frac{\min(\text{Open}, \text{Close}) - \text{Low}}{\text{High} - \text{Low} + \epsilon}$$
5. **ATR-Normalized Price Movement**:
   $$\Delta_{\text{ATR}} = \frac{P_t - P_{t-1}}{\text{ATR}_{14}}$$
6. **Moving Average Trend Concordance**:
   $$\text{Trend Distance}_{20} = \frac{\text{Close} - \text{SMA}_{20}}{\text{SMA}_{20}}$$
   $$\text{Trend Distance}_{50} = \frac{\text{Close} - \text{SMA}_{50}}{\text{SMA}_{50}}$$

---

### B. Historical Analogue Engine
1. **Weighted Euclidean Distance**:
   Given target feature vector $\mathbf{x}$ and candidate historical vector $\mathbf{y}$:
   $$D(\mathbf{x}, \mathbf{y}) = \sqrt{\sum_{i=1}^n w_i (x_i - y_i)^2}$$
2. **Monotonic Similarity Score**:
   Mapped to $[0, 1]$ interval:
   $$S(\mathbf{x}, \mathbf{y}) = \frac{1}{1 + D(\mathbf{x}, \mathbf{y})}$$
3. **Temporal Leakage Safeguard**:
   Every candidate historical window ending at $t_{\text{cand}}$ must satisfy:
   $$t_{\text{cand}} < t_{\text{query}}$$
   All features are calculated strictly using bars $\le t_{\text{cand}}$. Forward outcomes are extracted strictly from bars $t_{\text{cand}} + 1 \dots t_{\text{cand}} + H$.
4. **Greedy De-Overlapping Filter**:
   To prevent auto-correlated duplicate matching where successive bars match the same historical setup, any candidate occurring within $W_{\text{deoverlap}}$ bars of an already accepted higher-similarity candidate is excluded.
5. **Wilson Score 95% Confidence Interval**:
   Given $k$ positive forward outcomes out of $n$ independent matches:
   $$\hat{p} = \frac{k}{n}$$
   $$p_{\pm} = \frac{\hat{p} + \frac{z^2}{2n} \pm z \sqrt{\frac{\hat{p}(1 - \hat{p})}{n} + \frac{z^2}{4n^2}}}{1 + \frac{z^2}{n}}$$
   where $z = 1.96$ for a 95% two-sided confidence interval.

---

### C. Deterministic Signal Engine (`v1.0.0`)
A versioned, rule-based signal generator synthesizing five structural pillars:
1. **Trend Structure**: Position relative to SMA(20) and SMA(50), plus SMA slope.
2. **Momentum**: 5-bar and 10-bar returns.
3. **Relative Volume**: Volume expansion relative to historical baseline.
4. **Volatility Regime**: ATR expansion vs rolling volatility bounds.
5. **Analogue Outcome Distribution**: Empirical win rate from de-overlapped historical analogues.

**Evidence Conflict Resolution**:
- If trend is bullish but analogue empirical win rate $< 40\%$, or momentum is negative, the engine enforces `NEUTRAL`.
- If data history is $< 50$ bars or candles are stale, the engine outputs `INSUFFICIENT_EVIDENCE`.
- Heuristic scores are never displayed as calibrated probabilities.

---

### D. Walk-Forward Backtesting Engine
The backtesting simulator executes rigorous walk-forward simulations:
1. **Execution Timing**:
   - Signal generated at bar $t$ Close.
   - Entry simulated at bar $t+1$ Open.
   - Entry price adjusted by slippage: $P_{\text{entry}} = \text{Open}_{t+1} \times (1 + \text{slippage\_bps} \times 10^{-4})$ for long positions.
   - Exit simulated at bar $t+1+H$ Open adjusted for exit slippage.
   - Two-way broker commission fee deducted per round trip.
2. **Risk & Performance Metrics**:
   - **CAGR**: Compound Annual Growth Rate based on calendar trade span.
   - **Sharpe Ratio**: Annualized excess return over risk-free rate divided by annualized return volatility:
     $$\text{Sharpe} = \sqrt{252} \times \frac{\mu_r - r_f}{\sigma_r}$$
   - **Sortino Ratio**: Annualized return divided by downside deviation:
     $$\text{Sortino} = \sqrt{252} \times \frac{\mu_r - r_f}{\sigma_{\text{downside}}}$$
   - **Maximum Drawdown (MaxDD)**: Peak-to-trough decline across equity curve.
   - **Profit Factor**: Gross Profits / Gross Losses.
   - **Alpha**: Excess return relative to Buy-and-Hold benchmark over identical period.

---

## 3. Team Security & RBAC Hierarchy

| Role | Key Config | Permissions | Scope |
| :--- | :--- | :--- | :--- |
| `admin` | `ECHO_ADMIN_KEY` | Backtesting execution, DB migrations, system diagnostics, configuration | Full Access |
| `analyst` | `ECHO_ANALYST_KEY` | Analogue queries, forecast generation, signal synthesis, feature vectors | Research & Analysis |
| `viewer` | `ECHO_VIEWER_KEY` | Real market candles, instrument universe, exchange operating sessions | Read-Only Telemetry |

Authentication is passed via `X-API-Key: <key>` or `Authorization: Bearer <key>`. In local development mode (`ENVIRONMENT=development`), unauthenticated local requests gracefully resolve to `analyst` with explicit audit logging.

---

## 4. Market Coverage & Permitted Usage

- **NSE (National Stock Exchange of India)**: `09:15 - 15:30 IST` (`Asia/Kolkata`)
- **BSE (Bombay Stock Exchange)**: `09:15 - 15:30 IST` (`Asia/Kolkata`)
- **NASDAQ (National Association of Securities Dealers Automated Quotations)**: `09:30 - 16:00 EST` (`America/New_York`)
- **NYSE (New York Stock Exchange)**: `09:30 - 16:00 EST` (`America/New_York`)

**Permitted Usage Notice**:
Market data is provided via Yahoo Finance API bindings for personal analytical research and prototyping only. Quotes and intraday candles carry a mandatory 15-minute dissemination delay. Historical end-of-day candles are finalized post-settlement. ECHO never fabricates market prices.
