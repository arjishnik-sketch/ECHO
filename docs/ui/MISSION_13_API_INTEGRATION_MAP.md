# ECHO INTELLIGENCE — MISSION 13
# BACKEND API & DATA SERVICES INTEGRATION MAP

**Document ID:** `UI-13-MAP-003`  
**Classification:** API Service Mapping, Provider Routing & Endpoint Specification  
**Application:** ECHO Intelligence Institutional Trading Workstation  
**Status:** MAPPED & VERIFIED AGAINST BACKEND

---

## 1. Overview & Provider Routing Architecture

The ECHO Intelligence frontend communicates with the FastAPI backend via structured REST endpoints located under `/api/v1`. The workstation dynamically respects the active data provider selected in `ProviderContext`:
- **Samco Trade API (`samco`):** Authoritative provider for Indian NSE & BSE cash equities and indices.
- **Yahoo Finance (`yfinance`):** Global equities (NASDAQ, NYSE), historical fallbacks, and multi-market indices.

---

## 2. Comprehensive Endpoint & Screen Mapping

| Workstation Screen | Primary Functional Role | Backend API Endpoints | Client Function in `lib/api.ts` |
| :--- | :--- | :--- | :--- |
| **A. Terminal Workstation (`/`)** | Comprehensive Market Overview, Index Ribbon, Interactive Chart, Watchlist, Signals, Scanner Alerts | `GET /markets`<br>`GET /instruments`<br>`GET /instruments/{id}/candles`<br>`GET /signals`<br>`GET /streaming/quotes/{id}`<br>`GET /scanner/results` | `fetchMarkets()`<br>`fetchInstruments()`<br>`fetchCandles()`<br>`fetchSignals()`<br>`fetchLatestQuote()`<br>`fetchScannerResults()` |
| **B. Markets (`/markets`)** | Multi-Exchange Instrument Directory, Performance Grid, Provider Freshness | `GET /markets`<br>`GET /instruments`<br>`GET /streaming/providers/active`<br>`GET /streaming/status` | `fetchMarkets()`<br>`fetchInstruments()`<br>`fetchActiveProviderStatus()`<br>`fetchStreamingStatus()` |
| **C. Scanner (`/scanner`)** | High-Density Breakout, Volume Surge & Technical Momentum Scanner | `GET /scanner/coverage`<br>`GET /scanner/runs`<br>`POST /scanner/runs`<br>`GET /scanner/results` | `fetchScannerCoverage()`<br>`fetchScannerRuns()`<br>`createScannerRun()`<br>`fetchScannerResults()` |
| **D. Instrument Intelligence (`/instruments/[id]`)** | Deep Multi-Layer Stock Analysis (Technical, Analogue, News, Fundamentals, Predictions) | `GET /instruments/{id}`<br>`GET /instruments/{id}/candles`<br>`GET /instruments/{id}/signal`<br>`GET /instruments/{id}/features`<br>`GET /instruments/{id}/analogues`<br>`GET /instruments/{id}/envelopes`<br>`GET /intelligence/deep-analysis/{symbol}`<br>`GET /intelligence/news/{symbol}`<br>`GET /intelligence/fundamentals/{symbol}` | `fetchInstruments()`<br>`fetchCandles()`<br>`fetchInstrumentSignal()`<br>`fetchInstrumentAnalysis()`<br>`fetchInstrumentAnalogues()`<br>`fetchInstrumentResearchEnvelopes()`<br>`fetchDeepStockIntelligence()`<br>`fetchInstrumentNews()`<br>`fetchInstrumentFundamentals()` |
| **E. Prediction Lab (`/predictions`)** | Continuous Model Predictions, Probability vs Confidence, Target Projections | `GET /predictions`<br>`GET /predictions/{id}`<br>`POST /predictions/prospective`<br>`GET /predictions/evaluation/health`<br>`GET /predictions/models/comparisons` | `fetchPredictions()`<br>`fetchPredictionById()`<br>`createProspectivePrediction()`<br>`fetchEvaluatorHealth()`<br>`fetchEngineVersionComparisons()` |
| **F. Performance & Validation (`/backtesting`)** | Walk-Forward Validation, Brier Scores, Directional Accuracy, Strategy Backtests | `GET /backtesting/runs`<br>`POST /backtesting/execute`<br>`GET /backtesting/runs/{run_id}`<br>`GET /predictions/validation/metrics` | `fetchBacktestRuns()`<br>`executeBacktest()`<br>`fetchBacktestDetails()`<br>`fetchValidationMetrics()` |
| **G. Portfolio (`/portfolio`)** | Portfolio Intelligence, Position Exposure, Risk Scenarios, Honest Brokerage Stance | `GET /instruments`<br>`GET /streaming/quotes/{id}`<br>`GET /signals` | `fetchInstruments()`<br>`fetchLatestQuote()`<br>`fetchSignals()` |
| **H. Research & Analogues (`/analogue`)** | Quantitative Pattern Matching, DTW Similarity, Outcome Distributions | `GET /analogue/search`<br>`GET /analogue/regimes`<br>`GET /instruments/{id}/analogues` | `fetchInstrumentAnalogues()`<br>`fetchCrossMarketAnalogues()` |
| **Global Controls** | Live Health Monitor, Provider Switcher, Command Palette Search | `GET /health`<br>`GET /streaming/providers/qualified`<br>`POST /streaming/providers/select` | `fetchHealth()`<br>`fetchProviderQualification()`<br>`selectActiveProvider()` |

---

## 3. Truthful Data Invariants & Error Handling

1. **No Simulated Fallbacks:** If an API endpoint returns an error or empty set, the UI displays an explicit, transparent message (e.g. `"No candle records found for symbol on selected provider"`). Random walk generator fallbacks are strictly prohibited in production code.
2. **Provider Attribution:** Every instrument and candle payload displays its originating source (`NSE/Samco`, `BSE/Samco`, or `Yahoo Finance`).
3. **Graceful Degraded Mode:** If PostgreSQL is unreachable or market data feeds are stale, top-bar badges reflect `PG: DOWN` and `Feed: STALE` without crashing the application.
