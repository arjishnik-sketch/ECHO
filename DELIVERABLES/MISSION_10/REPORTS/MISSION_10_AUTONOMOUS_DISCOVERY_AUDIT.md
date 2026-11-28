# ECHO INTELLIGENCE — MISSION 10 REPORT
# AUTONOMOUS MARKET DISCOVERY AUDIT (MODE A)

**Mission ID:** MISSION-10  
**Domain:** Autonomous Equity Screening, EAS Ranking & Opportunity Categorization  
**Date:** November 28, 2026  
**Status:** VALIDATED & OPERATIONAL  

---

## 1. Objective and Requirements

Mode A transforms ECHO from a passive lookup tool into an active, autonomous research engine. It sweeps the Indian listed universe (NSE and BSE) to identify emerging technical, fundamental, and quantitative patterns without requiring manual user search inputs.

The scanning engine must:
1. Handle diverse liquidity and exchange profiles (NSE, BSE, or Combined).
2. Compute multi-factor setups across volume anomalies, momentum acceleration, Bollinger Band compression, and price breakouts.
3. Rank every qualifying instrument using an objective Expected Attractiveness Score (EAS, 0–100).
4. Organize candidates into categorized dashboards for instant tactical decision-making.

---

## 2. Quantitative Setup Detection Rules

For each instrument with at least 50 valid daily candles, the engine evaluates:

### 2.1 Unusual Volume Accumulation / Distribution
- Evaluates the ratio of the latest candle's volume ($V_0$) to the 20-day simple moving average volume ($\bar{V}_{20}$):
  $$\text{Volume Surge Ratio} = \frac{V_0}{\bar{V}_{20}}$$
- Triggers if $\text{Ratio} \ge 2.0$. Indicates institutional participation, accumulation, or distribution.

### 2.2 Volatility Compression (Bollinger Band Squeeze)
- Computes the 20-day Bollinger Band Width:
  $$\text{Bandwidth} = \frac{\text{Upper Band} - \text{Lower Band}}{\text{20-Day SMA}}$$
- Triggers if Bandwidth is in the lowest 15th percentile of its 60-day historical range. Indicates imminent volatility expansion.

### 2.3 Price Breakouts & Trend Acceleration
- Checks if the current close price exceeds the 20-day or 50-day rolling high:
  $$\text{Breakout}_{20} = S_0 > \max_{1 \le t \le 20} S_t$$
  $$\text{Breakout}_{50} = S_0 > \max_{1 \le t \le 50} S_t$$
- Checks if the 20-day Exponential Moving Average is above the 50-day EMA ($\text{EMA}_{20} > \text{EMA}_{50}$) with positive slope.

### 2.4 Relative Momentum Acceleration
- Evaluates 14-period RSI and 20-day Rate of Change ($\text{ROC}_{20}$):
  - Bullish Momentum: $\text{RSI} \in [55, 75]$ and $\text{ROC}_{20} > +5\%$.
  - Bearish Breakdown: $\text{RSI} < 40$ and $\text{ROC}_{20} < -5\%$.

---

## 3. Expected Attractiveness Score (EAS) Formulation

The Expected Attractiveness Score (EAS) provides a standardized 0–100 ranking metric:

$$\text{EAS} = \min\left(100.0, \max\left(0.0, \text{Base} \times M_{\text{macro}} \times \left(1 - \frac{\text{Penalty}_{\text{contradiction}}}{100}\right)\right)\right)$$

Where:
- **Base Score ($0 - 100$):** Weighted sum of technical setup strength (40%), volume confirmation (25%), fundamental health (20%), and analogue support (15%).
- **Macro Multiplier ($M_{\text{macro}}$):**
  - VIX Normal ($13 - 18$): $1.00$
  - VIX Low ($< 13$): $1.05$ (trend continuation favorable)
  - VIX Elevated ($18 - 24$): $0.90$ (risk-off dampening)
  - VIX Extreme ($> 24$): $0.75$ (high uncertainty penalty)
- **Contradiction Penalty:** 15 points per active contradiction between technical and fundamental/macro signals.

---

## 4. Categorical Dashboards

Mode A buckets discovered opportunities into seven dedicated categories:

| Category Bucket | Inclusion Criteria | Primary Tactical Use Case |
|---|---|---|
| `top_ranked` | Top 15 opportunities sorted by highest EAS score | Highest conviction overall setups across the market |
| `bullish_candidates` | Bullish direction + EAS $\ge 60$ + positive sector trend | Long swing and trend continuation candidates |
| `bearish_candidates` | Bearish direction + breakdown signal + high leverage | Short candidates or portfolio hedge identification |
| `emerging_momentum` | RSI $\in [55, 70]$ + 20-day breakout + volume expansion | Early-stage momentum momentum trades |
| `unusual_volume` | Volume surge ratio $\ge 2.0\times$ 20-day average | Institutional buying or selling detection |
| `sector_opportunities` | Stock in leading sector + relative strength $> 1.0$ | Sector rotation and leadership plays |
| `high_risk_candidates` | High potential return but high ATR or fundamental flags | High-beta tactical opportunities with tight risk limits |

---

## 5. Web Interface (`/discovery`)

The Mode A user interface delivers:
1. **Exchange Filter Controls:** Switch instantly between `NSE`, `BSE`, or `ALL`.
2. **Macro Context Banner:** Real-time India VIX level, regime classification, and advance/decline breadth.
3. **Category Tabs:** Seamless switching between all seven categorical buckets with badge counts.
4. **Ranked Cards:** Displays Symbol, Company Name, Exchange, Reference Price, EAS Score Gauge, Catalyst tags, and Direct Link to Mode B Deep Stock Intelligence.
