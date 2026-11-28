# ECHO INTELLIGENCE — MISSION 10 REPORT
# DEEP STOCK INTELLIGENCE AUDIT (MODE B)

**Mission ID:** MISSION-10  
**Domain:** Multi-Layered Stock Analysis & Cross-Layer Synthesis  
**Date:** November 28, 2026  
**Status:** VALIDATED & OPERATIONAL  

---

## 1. Overview of Mode B Architecture

Mode B provides an exhaustive, institutional-grade investigation of an individual equity instrument. Rather than relying solely on chart patterns or trailing multiples, Mode B queries six specialized intelligence subsystems and merges their evidence into an explainable, probabilistic dossier.

```mermaid
graph TD
    INST[Selected Instrument] --> L1[Layer 1: Technical & Volatility]
    INST --> L2[Layer 2: Point-in-Time News & Filings]
    INST --> L3[Layer 3: Fundamental Health & Governance]
    INST --> L4[Layer 4: Sector Relative Strength]
    INST --> L5[Layer 5: Macro & Market Regime]
    INST --> L6[Layer 6: Historical Analogues]

    L1 --> FUSION[Cross-Layer Fusion Engine]
    L2 --> FUSION
    L3 --> FUSION
    L4 --> FUSION
    L5 --> FUSION
    L6 --> FUSION

    FUSION --> CONTRADICTION[Contradiction Detection & Penalties]
    CONTRADICTION --> VERDICT[Consensus Bias & Conviction Dial]
    VERDICT --> INVALIDATION[Deterministic Invalidation Criteria]
    VERDICT --> PROB[Multi-Horizon Probability Targets]
    VERDICT --> SCENARIOS[4 Scenarios: Bull, Base, Bear, Tail-Risk]
```

---

## 2. Subsystem Layer Specifications

### Layer 1: Technical & Volatility Intelligence
- **Indicators:** 20, 50, and 200-day Simple and Exponential Moving Averages; 14-period RSI; MACD (12, 26, 9) signal and histogram; 20-period Bollinger Bands; 14-period ATR (Average True Range).
- **Setup Classifications:** Breakout above resistance, pullback to moving average support, range compression squeeze, oversold mean reversion, volume-confirmed expansion.

### Layer 2: Deep News & Point-in-Time Intelligence
- **Integrity Rule:** Zero look-ahead bias. The query accepts an optional `as_of: datetime`. Any news event with `published_at > as_of` is strictly excluded.
- **Extraction:** Sentiment score $[-1.0, +1.0]$, sentiment confidence, and extracted high-impact catalysts (earnings surprise, management guidance, regulatory approval, legal dispute).

### Layer 3: Fundamental Health & Governance Intelligence
- **Scoring Dimensions:**
  - Capital Efficiency: Return on Capital Employed (ROCE) and Return on Equity (ROE).
  - Balance Sheet Leverage: Debt-to-Equity and Interest Coverage Ratio.
  - Cash Generation: Free Cash Flow to Net Profit conversion.
  - Valuation: Trailing P/E and P/B percentiles relative to 5-year history.
- **Governance Red Flags:** Checks for promoter pledge $> 25\%$, frequent auditor turnover, large related-party transactions, and qualified audit opinions.

### Layer 4: Sector Relative Strength Intelligence
- Computes 20-day and 60-day relative price return of the instrument's sector index vs. the benchmark Nifty 50.
- Categorizes sector as `Leading`, `Weakening`, `Lagging`, or `Improving`.
- Measures stock's internal leadership within its sector (top quartile vs bottom quartile).

### Layer 5: Macro & Market Regime Intelligence
- **India VIX Regime:** Classifies overall volatility environment into Low (<13), Normal (13–18), Elevated (18–24), or Extreme (>24).
- **Institutional Capital Flows:** Evaluates rolling 20-day net flow posture of Foreign Institutional Investors (FII) and Domestic Institutional Investors (DII).
- **Currency & Commodities:** Monitors INR/USD stability, 10-year G-Sec yields, and Brent crude oil pricing.

### Layer 6: Historical Analogue Retrieval
- Embeds the recent 60-day price-volume trajectory into normalized vector space.
- Searches historical database for the top $K$ most structurally similar market regimes.
- Extracts empirical forward outcome trajectories (1d, 5d, 20d, 60d) and computes empirical win rates.

---

## 3. Cross-Layer Fusion & Contradiction Resolution

The Fusion Engine reconciles disparate evidence across all six layers.

### 3.1 Weight Distribution
- Technical & Volatility: **30%**
- Fundamentals & Governance: **20%**
- Deep News & Catalysts: **15%**
- Sector Relative Strength: **15%**
- Macro & Market Regime: **10%**
- Historical Analogues: **10%**

### 3.2 Contradiction Detection Algorithm
When analytical layers disagree, blind averaging produces false confidence. The Fusion Engine identifies and penalizes contradictory signals:
- *Contradiction Example 1:* Technical posture is `strongly_bullish` with breakout momentum, but Fundamental Health is `< 40` with excessive debt. Flag: "Bullish price breakout unsupported by deteriorating balance sheet quality."
- *Contradiction Example 2:* News sentiment is positive (+0.70), but Sector relative strength is `Lagging` (-4.5% vs Nifty). Flag: "Positive company news offset by heavy sector-wide selling pressure."
- *Contradiction Example 3:* Technical indicators signal an oversold bounce, but India VIX is `> 24.0` (Extreme Volatility). Flag: "Mean reversion setup carries elevated macro tail risk."

For each detected contradiction:
$$\text{Penalized Conviction} = \text{Raw Conviction} \times (1 - 0.15 \times N_{\text{contradictions}})$$

### 3.3 Actionable Invalidation Criteria
The report formulates specific, falsifiable price and structural conditions that invalidate the analytical bias:
- *Example (RELIANCE):* "Daily close below 20-day moving average ₹1,265 invalidates short-term bullish momentum."
- *Example (INFY):* "Break of support at ₹1,810 on volume > 1.5x average triggers immediate risk exit."

---

## 4. Scenario Planning Matrix

Mode B models four distinct forward scenarios:

| Scenario | Definition | Assigned Probability | Catalyst Trigger | Expected Return |
|---|---|---|---|---|
| **Bull Case** | Confluent trend expansion | 25% – 40% | Earnings beat, institutional accumulation, sector breakout | +5.0% to +15.0% |
| **Base Case** | Orderly continuation / drift | 40% – 55% | Normal business execution, index alignment | +1.5% to +4.5% |
| **Bear Case** | Mean-reverting pullback | 15% – 25% | Profit taking, sector rotation, resistance rejection | -3.0% to -8.0% |
| **Tail-Risk Case** | Macro shock or gap-down | 5% – 10% | Geopolitical event, VIX spike, regulatory sanction | -10.0% to -20.0% |

The sum of all four scenario probabilities is constrained to $1.0$ (100%).

---

## 5. UI Integration

Mode B is rendered in the Next.js frontend at `/instruments/[id]` via the `DeepIntelligenceView` component:
- **Consensus Bias Dial:** Visual indicator with composite conviction score and contradiction count.
- **Touch vs. Close Matrix:** Real-time table displaying target prices, percentage gains, $P_{\text{close}}$, $P_{\text{touch}}$, and 95% confidence intervals.
- **Target Calculator:** Dynamic input box allowing the user to enter any custom price target and instantly calculate its $P_{\text{touch}}$ and $P_{\text{close}}$ across all horizons.
- **Scenario Cards:** Visual breakdown of Bull, Base, Bear, and Tail-Risk scenarios with probability gauges and expected moves.
- **Subsystem Tabs:** Tabbed breakdown allowing users to inspect Technical, News, Fundamental, Sector, Macro, and Analogue layers individually.
