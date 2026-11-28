# ECHO INTELLIGENCE — MISSION 10 REPORT
# ARCHITECTURE SPECIFICATION: UNIFIED INTELLIGENCE CORE

**Mission ID:** MISSION-10  
**Document:** Architecture Specification & System Design  
**Date:** November 28, 2026  
**Status:** IMPLEMENTED & OPERATIONAL  

---

## 1. System Context & Overview

The Unified Intelligence Architecture establishes the operational foundation for ECHO Intelligence. It decouples market data ingestion from intelligence generation, providing two distinct entry points for quantitative interaction:
- **Mode A (Autonomous Discovery):** Breadth-first market scanning across thousands of listed securities to isolate anomalous behavior and high-probability setups.
- **Mode B (Deep Intelligence):** Depth-first holistic dissection of individual securities across six analytical layers, resolving contradictions and computing path-dependent target probabilities.

Both modes are backed by shared quantitative engines situated in `backend/app/intelligence/`.

```mermaid
flowchart TD
    subgraph Data_Layer [Data & Market Storage]
        DB[(PostgreSQL Database)]
        CANDLES[Daily Candles / OHLCV]
        ANALOGUES[Historical Analogue Embeddings]
        MACRO[Macro Benchmarks & VIX]
    end

    subgraph Intelligence_Core [Unified Intelligence Core Package]
        NEWS[News Intelligence Engine\nPoint-in-Time Verified]
        FUND[Fundamental Health Engine\n0-100 Score & Red Flags]
        MACRO_ENG[Macro & Sector Engine\nIndia VIX & FII/DII Regimes]
        PROB[Probabilistic Engine\nBarrier First-Passage & Scenarios]
        FUSION[Cross-Layer Fusion Engine\nContradiction & EAS Scoring]
    end

    subgraph Operational_Modes [Primary Workflows]
        MODE_A[Mode A: Autonomous Discovery Engine\nCategorical Screening & EAS Ranking]
        MODE_B[Mode B: Deep Stock Intelligence Engine\n6-Layer Unified Investigation]
    end

    subgraph API_and_UI [Interface Layer]
        API_A["GET /api/v1/discovery"]
        API_B["GET /api/v1/deep-intelligence/{id}"]
        UI_A["Web Page: /discovery"]
        UI_B["Web Page: /instruments/{id}"]
    end

    DB --> CANDLES
    CANDLES --> Intelligence_Core
    ANALOGUES --> Intelligence_Core
    MACRO --> MACRO_ENG

    NEWS --> FUSION
    FUND --> FUSION
    MACRO_ENG --> FUSION
    PROB --> FUSION

    FUSION --> MODE_A
    FUSION --> MODE_B
    PROB --> MODE_B

    MODE_A --> API_A
    MODE_B --> API_B
    API_A --> UI_A
    API_B --> UI_B
```

---

## 2. Core Package Architecture (`backend/app/intelligence/`)

The intelligence package is designed with high cohesion and loose coupling:

### 2.1 Schemas & Data Contracts (`schemas.py`)
Defines strict Pydantic models for all intelligence inputs and outputs:
- `DirectionalStance`: Enum representing `strongly_bullish`, `bullish`, `neutral`, `bearish`, `strongly_bearish`.
- `TimeHorizon`: Enum representing `1d`, `3d`, `5d`, `10d`, `20d`, `60d`.
- `PriceTargetProbability`: Represents a single target with `target_price`, `pct_change`, `p_close`, `p_touch`, `lower_bound_95`, `upper_bound_95`, `expected_holding_days_to_touch`.
- `MultiHorizonTargetProbabilities`: Envelopes 10%, 20%, 50%, 80%, 90% percentiles alongside upside/downside price targets.
- `ScenarioOutcome`: Models Bull, Base, Bear, and Tail-Risk scenarios with assigned probabilities, expected returns, and catalyst triggers.
- `ModeADiscoveryOpportunity`: Complete profile for a screened stock, including technical triggers, layer scores, EAS score, and ranking category.
- `ModeBDeepIntelligenceReport`: Complete institutional-grade dossier for a single instrument.

### 2.2 Probabilistic Forecasting Engine (`probabilistic_engine.py`)
Computes mathematically rigorous probabilities for price targets across all standard investment horizons ($H \in \{1d, 3d, 5d, 10d, 20d, 60d\}$):
- Closed-form normal cumulative distribution function implemented via Python standard library `math.erf`:
  $$\Phi(x) = \frac{1}{2}\left[1 + \text{erf}\left(\frac{x}{\sqrt{2}}\right)\right]$$
- Drift-adjusted terminal close probability ($P_{\text{close}}$) under geometric Brownian motion assumptions:
  $$d_2 = \frac{\ln(S_0 / K) + (\mu - 0.5\sigma^2)T}{\sigma \sqrt{T}}$$
  $$P(S_T \ge K) = \Phi(d_2)$$
- First-passage continuous barrier touch probability ($P_{\text{touch}}$) using the reflection principle with drift:
  $$P(\exists t \in [0, T] : S_t \ge K) = \Phi\left(\frac{-\ln(K/S_0) + \mu T}{\sigma\sqrt{T}}\right) + \left(\frac{K}{S_0}\right)^{2\mu/\sigma^2} \Phi\left(\frac{-\ln(K/S_0) - \mu T}{\sigma\sqrt{T}}\right)$$
- Guarantees $P_{\text{touch}} \ge P_{\text{close}}$ for all target strikes $K$ and horizons $T$.

### 2.3 Point-in-Time News Engine (`news_engine.py`)
Processes financial announcements, quarterly corporate filings, regulatory disclosures, and macroeconomic developments:
- Every query accepts an optional `as_of: Optional[datetime]`.
- All news items with `published_at > as_of` are purged prior to score computation.
- Computes aggregate sentiment scores in $[-1.0, +1.0]$, confidence ratings, and extracts identified catalysts.

### 2.4 Fundamental Health Engine (`fundamental_engine.py`)
Evaluates structural balance sheet quality and governance indicators:
- Calculates a 0–100 Fundamental Health Score across profitability (ROCE, ROE), leverage (Debt-to-Equity), valuation relative to sector, and cash flow generation.
- Flags governance red flags: excessive promoter pledge (>25%), frequent auditor resignations, related-party transaction surges, and negative operating cash flow with positive net profit.

### 2.5 Macro & Sector Engine (`macro_sector_engine.py`)
Tracks market-wide contextual regimes:
- **India VIX Classification:**
  - `< 13.0`: Low Volatility / Complacency (favorable for continuation trends).
  - `13.0 – 18.0`: Normal Volatility (standard execution regime).
  - `18.0 – 24.0`: Elevated Volatility (wider stop requirements, reduced position sizes).
  - `> 24.0`: Extreme Volatility / Market Stress (downside tail risk elevated).
- **Institutional Flows:** Evaluates 20-day rolling FII (Foreign Institutional Investors) and DII (Domestic Institutional Investors) net buying/selling postures.
- **Sector Rotation:** Computes 20-day relative strength vs Nifty 50 benchmark to determine leading vs lagging sectors.

### 2.6 Cross-Layer Fusion Engine (`fusion_engine.py`)
Synthesizes signals from all individual subsystems:
- Computes weighted directional consensus across Technical (30%), News (15%), Fundamentals (20%), Sector (15%), Macro (10%), and Analogues (10%).
- Identifies critical analytical contradictions (e.g. bullish technical breakout accompanied by high promoter pledge and deteriorating fundamentals).
- Applies explicit contradiction penalties to the composite conviction score to prevent overconfidence in conflicted environments.
- Formulates definitive invalidation criteria (e.g., "Daily close below 20-DMA ₹2,420 invalidates bullish setup").

---

## 3. Mode A: Autonomous Market Discovery Engine (`mode_a_discovery.py`)

Mode A functions as an automated research analyst continuously surveying the market:
1. **Universe Filtering:** Screens active equities on NSE and BSE with sufficient candle depth ($N \ge 50$).
2. **Setup Detection:**
   - **Unusual Volume:** Volume $\ge 2.0\times$ 20-day rolling average.
   - **Price Compression / Squeeze:** 20-day Bollinger Band width in lowest 15th percentile of historical range.
   - **Breakouts:** Price breaking 20-day or 50-day rolling highs.
   - **Momentum:** Strong positive 20-day ROC with RSI in the 55–70 acceleration zone.
3. **Expected Attractiveness Score (EAS):**
   $$\text{EAS} = \text{base\_score} \times \left(1 - \frac{\text{contradiction\_penalty}}{100}\right) \times \text{macro\_multiplier}$$
   Scaled to $[0, 100]$.
4. **Categorical Buckets:**
   - `top_ranked`: Top opportunities ordered by EAS score.
   - `bullish_candidates`: Confirmed bullish setups across technicals and sector relative strength.
   - `bearish_candidates`: Confirmed breakdowns and high leverage risks.
   - `emerging_momentum`: Volume-backed momentum surges.
   - `unusual_volume`: High-conviction institutional accumulation or distribution footprints.
   - `sector_opportunities`: Leading stocks in leading sectors.
   - `high_risk_candidates`: High return potential with high volatility or fundamental red flags.

---

## 4. Mode B: Deep Stock Intelligence Engine (`mode_b_deep.py`)

Mode B provides institutional deep-dive capability for any specific instrument:
1. Gathers complete daily candle history and calculates technical indicators (RSI, MACD, Bollinger Bands, ATR, Moving Averages).
2. Executes strict point-in-time news queries and sentiment analysis.
3. Evaluates fundamental health and identifies balance sheet risks.
4. Assesses macro regime and sector relative performance.
5. Queries historical analogue engine to retrieve nearest historical matches and empirical forward trajectories.
6. Runs multi-horizon probabilistic target modeling ($P_{\text{touch}}$ vs $P_{\text{close}}$) across horizons $1d, 3d, 5d, 10d, 20d, 60d$.
7. Synthesizes a unified dossier with explicit scenario trees and clear invalidation criteria.

---

## 5. API Endpoints Specification

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/v1/discovery` | Returns market discovery dashboard with ranked opportunities and category buckets. |
| `GET` | `/api/v1/deep-intelligence/{instrument_id}` | Returns comprehensive multi-layer deep intelligence report. |
| `GET` | `/api/v1/deep-intelligence/{instrument_id}/probabilities` | Returns target probability matrix for custom strike targets. |
| `GET` | `/api/v1/deep-intelligence/{instrument_id}/news` | Returns point-in-time news items and catalysts. |
| `GET` | `/api/v1/deep-intelligence/{instrument_id}/fundamentals` | Returns fundamental health score and balance sheet breakdown. |

---

## 6. Frontend Integration

Built on Next.js 14 and Tailwind CSS:
- `/discovery`: Interactive dashboard featuring market regime banner, summary metrics, category selection tabs, and ranked opportunity cards linking directly to Mode B analysis.
- `/instruments/[id]`: Integrates `DeepIntelligenceView`, showing consensus bias, conviction dial, multi-horizon probability table, interactive target calculator ("What is probability price touches ₹X?"), 4 scenario cards, and multi-subsystem tabs.
- Global navigation updated in `Sidebar.tsx`.
