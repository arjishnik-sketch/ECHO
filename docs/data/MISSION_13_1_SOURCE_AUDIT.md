# ECHO INTELLIGENCE — MISSION 13.1 SOURCE AUDIT
## Comprehensive Source-Level Financial Data Provenance & Integrity Inspection

**Audit Date:** 2026-11-29  
**Repository:** `D:\AI\Projects\ECHO`  
**Baseline Commit:** `53bdc335d83867c619ff2d89cd129f37df8001d1`  
**Branch:** `main`  
**Classification:** Critical Corrective Engineering — Production Financial Data Traceability

---

### Executive Directive

The governing standard of ECHO Intelligence is:
> **NO FABRICATED FINANCIAL DATA. NO SILENT FALLBACKS. NO FALSE LIVE STATUS.**
> If a market-data source is unavailable, ECHO must communicate that fact honestly. A blank or unavailable value is preferable to a fabricated market value.

This audit inspects every component and page in `apps/web` and associated backend endpoints that display financial information, evaluates their data provenance, identifies fabricated/hardcoded patterns, and specifies exact engineering corrections.

---

### Component-by-Component Traceability Matrix

| # | Component / Page | Displayed Value | Actual Source | Hardcoded? | Calculated? | API Retrieved? | API Connected? | Timestamps Accurate? | Suitable for Display? | Required Engineering Correction |
|---|------------------|-----------------|---------------|------------|-------------|----------------|----------------|----------------------|-----------------------|---------------------------------|
| 1 | `MarketTickerRibbon.tsx` | NIFTY 50 (24,148.20, +0.42%), SENSEX (79,486.32, +0.38%), BANK NIFTY (52,180.50, -0.15%), NIFTY IT (42,890.10, +1.12%), RELIANCE (1,268.40, +0.85%), TCS (4,140.20, -0.30%), HDFCBANK (1,742.60, +0.22%) | Initial React state in component lines 20-27 | **YES** | No | Partially (attaches instrumentId from DB, but never updates prices) | No | No (No timestamps displayed) | **NO (Fabricated initial quotes)** | Replace initial hardcoded state with `loading`/`unavailable`. Implement backend `/api/v1/market-data/indices` or fetch real quotes via `YahooFinanceProvider` (`^NSEI`, `^BSESN`, `^NSEBANK`, `^CNXIT`, etc.). If quote fetch fails, display `Unavailable` with clear status badge. |
| 2 | `WatchlistPanel.tsx` | Symbol price (`₹(id * 123.45 % 3000 + 100).toFixed(2)`), percentage change (`+{(id * 0.37 % 3.5).toFixed(2)}%`) | Formula derived from `inst.id` (lines 126, 129) | **YES (Algorithmic fabrication)** | Yes (modulo arithmetic on primary key) | No (Instruments list is fetched, but quotes are fabricated) | No | No | **NO (Synthetic market quotes)** | Remove ID-based arithmetic completely. Fetch real quote snapshots for watchlist items via batch quote endpoint or `/instruments/{id}/quote`. If quote is pending or unavailable, display `Unavailable` / `No valid quote`. |
| 3 | `MarketRegimeWidget.tsx` | Market Regime: "LOW VOLATILITY / EXPANSION", ATR: "1.42%", India VIX: "13.84", Status: "CONNECTED" | Static JSX lines 18-19, 51-52 | **YES** | No | No | No | No | **NO (Static market regime assertions)** | Connect to backend calculation endpoint or derive realized volatility from historical NIFTY observations (e.g. 20-day annualized realized volatility). Fetch actual India VIX (`^INDIAVIX`) or display `Unavailable` with documented calculation methodology. |
| 4 | `DataSourceMonitor.tsx` | Provider statuses ("ACTIVE_PRIMARY", "CONNECTED_BACKUP"), latencies, lastRetrieval ("2026-11-29T04:46:51Z (HTTP 200 OK)", "15,538 downloads"), rate limits | Static constant `DEFAULT_SOURCES` (lines 20-81) | **YES** | No | No | No | No (Static timestamp strings) | **NO (Fabricated telemetry)** | Replace static constants with dynamic telemetry fetched from `/api/v1/providers/telemetry` or `/api/v1/providers/qualification`. Measure actual client-to-backend and backend-to-provider ping latency. Display live timestamps or `Not checked`. |
| 5 | `SignalStreamPanel.tsx` | Intelligence signals (direction, symbol, timeframe, target price, rationale, evidence count) | `/api/v1/signals` via `fetchSignals()` | No | Yes (synthesized by deterministic & probabilistic engine) | **YES** | **YES** | Yes (generation timestamp with `formatTimeAgo`) | **YES** | Retain API integration. Ensure empty state honestly displays "No active signals synthesized in current window" rather than fake fallback. |
| 6 | `ScannerHighlights.tsx` | Scanner breakouts (symbol, exchange, close price, analogue matches, expected return) | `/api/v1/scanner/results` via `fetchScannerResults({ pageSize: 6 })` | No | Yes (scanner ranking algorithm on historical database) | **YES** | **YES** | Yes (associated with ScannerRun) | **YES** | Retain API integration. Ensure empty state honestly displays "No active scanner alerts currently triggered". Zero invented scanner entries. |
| 7 | `TradingChart.tsx` | OHLCV candlesticks, volume histogram, SMA 20/SMA 50 overlays, crosshair readout | Passed via `candles` prop from parent component | No | Yes (SMA calculated dynamically from candle closes) | **YES** | **YES** | Yes (Candle timestamps normalized to UTC) | **YES** | Retain TradingView Lightweight Charts implementation. Confirm lines 449-454 cleanly display "No candle data available" without generating random walk fallbacks. |
| 8 | `apps/web/app/portfolio/page.tsx` | Portfolio positions (RELIANCE 400 shares @ 1210, TCS 120 @ 4050, HDFCBANK 250 @ 1680, INFY 200 @ 1820), VaR 95%: `₹(totalValue * 0.0165)` | Static state `positions` (lines 37-86); VaR fixed multiplier `0.0165` (line 190) | **YES** | Yes (P&L and beta calculated from static table; VaR is fixed multiplier) | No | No | No | **NO (Assumed portfolio presented as real with arbitrary VaR)** | 1. Add prominent `HYPOTHETICAL DEMONSTRATION` badge and disclaimer confirming positions are illustrative sandbox data. 2. Replace arbitrary `0.0165` multiplier with actual Historical VaR (95% 1-day) calculated from empirical daily return observations over a documented lookback window (e.g. 250 days), or display `Insufficient data to calculate VaR`. |
| 9 | `apps/web/app/markets/page.tsx` | Market sessions (NSE, BSE, NASDAQ, NYSE), registered instruments list, interactive chart | `/api/v1/markets`, `/api/v1/instruments`, `/api/v1/instruments/{id}/candles` | No | No | **YES** | **YES** | Yes (UTC timestamps and session hours) | **YES** | Retain API integration. Verify error handling when market is closed or provider returns empty candle series. |
| 10 | `apps/web/app/instruments/[id]/page.tsx` | Latest verified price, day high/low, volume, candles, live indicators (RSI, MACD, ATR), signals, research envelopes | `/api/v1/instruments/{id}/quote`, `/candles`, `/signals`, `/indicators`, `/analysis` | No | Yes (indicators computed by backend quantitative pipeline) | **YES** | **YES** | Yes (exchange source timestamp vs receive timestamp) | **YES** | Real data integration confirmed. Line 225 uses `liveQuote.price` or last candle close or `---`. Feed timeliness badges indicate `DELAYED` or `HISTORICAL`. |
| 11 | `apps/web/app/predictions/page.tsx` | Prospective prediction ledger, validation accuracy, directional correctness, Brier score, calibration | `/api/v1/predictions`, `/predictions/metrics`, `/predictions/health` | No | Yes (evaluated against forward realized settlement candles) | **YES** | **YES** | Yes (target resolution timestamp vs evaluation timestamp) | **YES** | Full institutional metrics taxonomy in place (Probability vs Confidence vs Accuracy vs Expected Return). Real data integration confirmed. |

---

### Summary of Audit Findings & Remediation Plan

1. **Defect A — Hardcoded Index Quotes (`MarketTickerRibbon.tsx`):**
   - Initial state populated with static numbers: NIFTY 24,148.20, SENSEX 79,486.32, etc.
   - *Fix:* Create backend endpoint `/api/v1/market-data/index-quotes` providing real quotes from active provider (Yahoo Finance `/^NSEI`, `^BSESN`, etc.). If provider unavailable or network down, display `Unavailable` or `No quote`.

2. **Defect B — Algorithmic Price Fabrication (`WatchlistPanel.tsx`):**
   - Derived price using formula `(inst.id * 123.45 % 3000 + 100)` and change `+{(inst.id * 0.37 % 3.5)}%`.
   - *Fix:* Delete formula completely. Fetch genuine quotes for watchlist items. Display `Unavailable` / `No quote` when quotes are not loaded.

3. **Defect C — Static Volatility & India VIX (`MarketRegimeWidget.tsx`):**
   - Hardcoded `ATR: 1.42% • India VIX: 13.84` and `LOW VOLATILITY / EXPANSION`.
   - *Fix:* Connect to real market regime endpoint `/api/v1/market-data/regime` calculating 20-day historical realized volatility and querying live India VIX. If unavailable, state `Unavailable (Historical Lookback Required)` with explicit formula documentation.

4. **Defect D — Fabricated Provider Telemetry (`DataSourceMonitor.tsx`):**
   - Static strings for latency, last retrieval timestamp, and connection status.
   - *Fix:* Hook into live backend endpoint `/api/v1/providers/telemetry` returning genuine reachability, authenticated state, round-trip latency (ms), and actual timestamp of last query.

5. **Defect E — Hypothetical Portfolio & Arbitrary VaR (`portfolio/page.tsx`):**
   - Fixed holdings presented without explicit hypothetical tag; VaR calculated via fixed formula `totalValue * 0.0165`.
   - *Fix:* Add explicit `HYPOTHETICAL DEMONSTRATION WORKSPACE` banner. Implement defensible Historical VaR calculation from daily return series or display `Insufficient data to calculate VaR`.

6. **Automated Audit Enforcement:**
   - Author `backend/scripts/audit_frontend_financial_data.py` to scan `apps/web` AST and regex for hardcoded financial constants, modulo id calculations, and static timestamps, failing CI if any unapproved fabricated data source exists.
