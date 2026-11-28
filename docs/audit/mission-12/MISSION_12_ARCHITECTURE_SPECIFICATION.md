# ECHO INTELLIGENCE — MISSION 12 ARCHITECTURAL SPECIFICATION
## Institutional Signal Fusion, Multi-Layer Intelligence & Dual-Mode Operations

**Document Version:** 1.0.0  
**Status:** Approved & Verified Implementation  
**Target Environment:** Local Indian Production Engine (NSE/BSE)  
**Baseline Milestone:** Mission 11.2 (Commit `18bb373`)  
**Mission Milestone:** Mission 12 (Commit Pending)  
**Date:** November 2026  

---

## 1. Executive Architecture Overview

ECHO Intelligence (Evidence-driven Cross-market Historical Observation) is an institutional-grade equity intelligence, evidence synthesis, and probabilistic prediction platform engineered specifically for the Indian equity markets (NSE/BSE).

Mission 12 formalizes and expands ECHO's layered analytical architecture into a decoupled, reproducible pipeline operating across two primary interfaces:
- **Mode A (Autonomous Market Discovery):** Automated scanning across 10 specialized thematic and structural streams across the active Indian equity universe.
- **Mode B (Deep Stock Intelligence):** On-demand, 8-section institutional research dossier providing multi-timeframe volume profile analytics, accounting quality assessments, corporate governance audits, point-in-time disclosure tracking, cross-layer contradiction penalties, and multi-horizon calibrated probabilistic targets.

```mermaid
flowchart TD
    subgraph DataIngestion[Data Ingestion & Integrity Layer]
        Exchanges[NSE / BSE Cash Markets] --> DailyData[Daily Historical Candles]
        Exchanges --> LiveTick[Intraday Polling & Live Feed]
        DiscGov[BSE/NSE Corporate Disclosures] --> PitDisclosures[Point-in-Time Disclosures DB]
        FinancialFilings[Quarterly & Annual Financials] --> BalanceSheetEngine[Fundamental Models DB]
    end

    subgraph AnalyticalEngines[Multi-Layer Intelligence Engines]
        DailyData --> MTF[Multi-Timeframe Engine: W-FRI & Rolling 60d Volume Profile]
        FinancialFilings --> FundEngine[Piotroski F-Score & Altman Z / Z'' Solvency]
        DiscGov --> GovEngine[10 Category Disclosure Analyzer + SHA256 Hashing]
        DailyData --> AnalogueEngine[Dynamic Time Warping / Cosine Analogue Matcher]
        MarketMacro[India VIX & FII/DII Flows] --> MacroEngine[Macro Regime & Sector Rotation]
    end

    subgraph EvidenceAndContradiction[Evidence Synthesis & Contradiction Detection]
        MTF --> Synthesizer[Evidence Fusion Engine]
        FundEngine --> Synthesizer
        GovEngine --> Synthesizer
        AnalogueEngine --> Synthesizer
        MacroEngine --> Synthesizer
        Synthesizer --> ContradictionDetector[Cross-Layer Contradiction Engine]
        ContradictionDetector -->|Penalty Discount Factor 0.30 to 1.00| DiscountedConfidence[Confidence & Conviction Adjustment]
    end

    subgraph OutputModes[Operational Delivery Interfaces]
        DiscountedConfidence --> ModeA[Mode A: Autonomous Market Discovery]
        DiscountedConfidence --> ModeB[Mode B: Deep Stock Intelligence Dossier]
        DiscountedConfidence --> CalibratedForecaster[Multi-Horizon Probabilistic Target Engine]
    end

    subgraph ContinuousValidation[Continuous Learning & Holdout Validation]
        CalibratedForecaster --> ExperimentLedger[Experiment Ledger & Holdout Validation Engine]
        ExperimentLedger -->|Promotion Gate: Brier & Directional Improvement| ProductionModels[Promoted Production Models]
    end
```

---

## 2. Component Specifications

### 2.1 Operational Scope and Data Integrity Engine
- **Module:** `backend/app/core/config.py`, `backend/app/intelligence/mode_a_discovery.py`, `backend/app/scanner/service.py`
- **Specification:**
  - `OPERATIONAL_EXCHANGES = ["NSE", "BSE"]`
  - `GLOBAL_MARKET_ENABLED = False`
  - Strict isolation of global equities (`SPY`, `QQQ`, `AAPL`, `MSFT`, `TSLA`, `GOOGL`, `AMZN`, `NVDA`) from discovery scanning, active prediction queues, and backtesting runs.
  - Multi-tier synthetic quarantine isolating `TESTSTREAM` (Instrument ID 107) from analytical pipelines via `is_synthetic == True` and `instrument_id == 107` guards.
  - Coverage engine enforces minimum 60 daily candles for statistical indicator validity.

### 2.2 Multi-Timeframe and Rolling Volume Profile Engine
- **Module:** `backend/app/indicators/multi_timeframe.py`
- **Weekly Resampling Specification:**
  - Resamples daily bars strictly to calendar-week ending Friday (`W-FRI`).
  - Computes weekly moving averages (SMA 10, SMA 20, SMA 40), exponential moving averages (EMA 10, EMA 20), RSI-14, MACD, and ATR-14.
  - Strict point-in-time calculation: in-progress weeks are labeled `is_closed=False` and excluded from completed weekly indicators.
- **Rolling Volume Profile Specification:**
  - Standard rolling lookback: 60 trading days.
  - Dynamically computes Point of Control (POC), Value Area High (VAH), and Value Area Low (VAL) covering exactly 70% of total profile volume.
  - Identifies High Volume Nodes (HVNs) for structural support/resistance and Low Volume Nodes (LVNs) representing liquidity rejection pockets.
  - Evaluates institutional price acceptance states: `ABOVE_VALUE_AREA`, `INSIDE_VALUE_AREA`, `BELOW_VALUE_AREA`, or `AT_POC`.

### 2.3 Fundamental Intelligence Engine (Piotroski & Altman Models)
- **Module:** `backend/app/intelligence/fundamental_models.py`, `backend/app/intelligence/fundamental_engine.py`
- **Piotroski F-Score (9 Discrete Signals):**
  - Profitability: Positive ROA, positive CFO, improving ROA YoY, CFO > Net Income (accrual check).
  - Leverage & Liquidity: Lower long-term debt-to-equity YoY, higher current ratio YoY, no share dilution YoY.
  - Operating Efficiency: Higher gross margin YoY, higher asset turnover YoY.
- **Altman Z / Z'' Model Specification:**
  - Standard Manufacturing: $Z = 1.2X_1 + 1.4X_2 + 3.3X_3 + 0.6X_4 + 0.999X_5$ (Safe $> 2.99$, Grey $[1.81, 2.99]$, Distress $< 1.81$).
  - Service / Emerging Markets: $Z'' = 6.56X_1 + 3.26X_2 + 6.72X_3 + 1.05X_4$ (Safe $> 2.60$, Grey $[1.10, 2.60]$, Distress $< 1.10$).
  - Regulated Banking Institutions: Explicitly evaluated as `NOT_APPLICABLE` in accordance with established financial accounting standards.

### 2.4 Corporate Disclosure & Governance Engine
- **Module:** `backend/app/intelligence/disclosure_engine.py`
- **Specification:**
  - Audits 10 distinct regulatory disclosure categories from NSE/BSE: Board meetings, financial results, dividend declarations, bonus/rights issues, promoter pledging, insider trading (SAST/PIT), credit rating revisions, regulatory inquiries, auditor resignations, and major contract wins.
  - Point-in-time guarantee: `published_at <= as_of_date`. Future events are strictly quarantined.
  - Cryptographic integrity: Every announcement payload is hashed via SHA-256 for audit immutability.
  - Semantic separation: Machine-extracted facts are rigorously separated from AI-generated sentiment and probability assessments.

### 2.5 Cross-Layer Contradiction Engine
- **Module:** `backend/app/intelligence/contradiction_engine.py`
- **Contradiction Rules:**
  1. `TECH_VS_FUND_DISTRESS`: Bullish breakout signal contradicted by Altman Distress zone ($Z < 1.10$) or weak Piotroski score ($\le 3$).
  2. `BULLISH_VS_PROMOTER_PLEDGE`: Technical momentum contradicted by $> 15\%$ promoter share encumbrance.
  3. `EARNINGS_QUALITY_RED_FLAG`: Net profit growth accompanied by negative operating cash flow ($CFO < PAT$).
  4. `MOMENTUM_VS_REGULATORY_INQUIRY`: Technical upside contradicted by active regulatory actions or auditor resignations.
  5. `PRICE_REJECTION_VAL`: Bullish bias contradicted by price trading below Value Area Low with heavy sell volume.
- **Penalty Calculation:**
  Multiplicative confidence discount factor:
  $$\text{Penalty Factor} = \max\left(0.30, \prod_{i} (1 - \text{severity}_i \times 0.25)\right)$$

### 2.6 Probabilistic Forecasting & Continuous Improvement Engine
- **Module:** `backend/app/intelligence/probabilistic_engine.py`, `backend/app/intelligence/experiment_ledger.py`
- **Forecast Horizons:** 6 standardized horizons ($1d, 3d, 5d, 10d, 20d, 60d$).
- **Quantile Distributions:** Parametric and empirical percentiles ($P_{10}, P_{25}, P_{50}, P_{75}, P_{90}$).
- **Calibration Metrics:** Continuous monitoring of Brier score, Multi-class Log Loss, Directional Accuracy, and RMSE vs Random-Walk Drift Baseline.
- **Experiment Ledger:**
  - Automated promotion gating: Challenger models must achieve $\ge 1.5\%$ lower Brier score and non-inferior directional accuracy over a 60-day out-of-sample holdout test to be promoted to production.

---

## 3. Operational Data Flow & Interfaces

### 3.1 RESTful Endpoint Registry
| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/v1/intelligence/mode-a/discover` | Autonomous scan across 10 streams with sorting and filters |
| `GET` | `/api/v1/intelligence/mode-b/deep/{symbol}` | 8-section deep research dossier with volume profile & financials |
| `GET` | `/api/v1/intelligence/multi-timeframe/{symbol}` | Weekly resampled indicators and 60d rolling volume profile |
| `GET` | `/api/v1/intelligence/fundamentals/{symbol}` | Piotroski F-score and Altman Z-score breakdown |
| `GET` | `/api/v1/intelligence/disclosures/{symbol}` | Point-in-time regulatory disclosures and governance flags |
| `POST` | `/api/v1/intelligence/experiments/evaluate` | Evaluates challenger forecast models against holdout sets |

---

## 4. Verification and Non-Regression Guarantees
1. All changes strictly preserve backward compatibility with Mission 10 and Mission 11 endpoints.
2. Synthetic test instrument isolation (`TESTSTREAM`) is enforced at the database query layer.
3. Every forecast target is probabilistically calibrated; no unscientific 98% accuracy claims are permitted.
4. Next.js 14 frontend compiles with 0 TypeScript diagnostics and 0 ESLint warnings.
