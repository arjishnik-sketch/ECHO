# ECHO Intelligence — Multi-Horizon Research Envelopes API & UI Integration

**Project**: ECHO (Evidence-driven Cross-market Historical Observation)  
**Feature**: Multi-Horizon Research Envelopes Integration (Phase 8.3)  
**Date**: October 26, 2026  
**Status**: Production-Ready / Research Integrated  
**Label**: `RESEARCH ONLY — HISTORICAL ANALOGUE DISTRIBUTION`  
**Endpoint**: `GET /api/v1/instruments/{instrument_id}/research-envelopes`  
**UI Components**: [`apps/web/components/ResearchEnvelopesCard.tsx`](file:///D:/AI/Projects/ECHO/apps/web/components/ResearchEnvelopesCard.tsx), [`apps/web/app/instruments/[id]/page.tsx`](file:///D:/AI/Projects/ECHO/apps/web/app/instruments/[id]/page.tsx), [`apps/web/app/analogue/page.tsx`](file:///D:/AI/Projects/ECHO/apps/web/app/analogue/page.tsx)  
**Test Suite**: [`backend/tests/test_research_envelopes.py`](file:///D:/AI/Projects/ECHO/backend/tests/test_research_envelopes.py) (All 119 backend tests pass)

---

## 1. Overview & Research Intent

Following the rigorous empirical validation in the Phase 8.3 Multi-Horizon Experiment ([`docs/multi-horizon-analogue-experiment-report.md`](file:///D:/AI/Projects/ECHO/docs/multi-horizon-analogue-experiment-report.md)), ECHO has integrated multi-horizon empirical return envelopes ($P_{10}$, $P_{50}$, $P_{90}$ at 5-day and 10-day holding horizons) directly into the research API and terminal UI.

### 1.1 Why Multi-Horizon Envelopes?
1. **Deprecation of 1-Day Point Forecasts**: 1-day point predictions were empirically proven to exhibit zero linear correlation ($r = +0.0014$, $\text{IC} = +0.0287$) with subsequent realized equity returns, dominated by microstructure bid-ask bounce and daily noise.
2. **Empirical Distribution Calibration**: Multi-day horizons allow macro trends and volume absorption to overcome short-term noise. On the 30% out-of-sample holdout set ($N = 270$ observations), the analogue $P_{10}$–$P_{90}$ empirical envelope achieved **79.03% coverage**, aligning with the nominal 80.0% expectation within cluster-robust 95% confidence intervals ([73.2%, 84.8%]).
3. **Width Efficiency**: The non-parametric analogue envelope operates with **17.4% to 21.3% narrower interval spread** than a naive rolling Gaussian volatility band ($\pm 1.282 \times \sigma_{20} \sqrt{h}$) while providing equivalent coverage.

---

## 2. API Specification

### Endpoint: `GET /api/v1/instruments/{instrument_id}/research-envelopes`

Derives empirical multi-horizon return envelopes ($P_{10}, P_{50}, P_{90}$) and implied reference price ranges from historical analogues.

#### Request Parameters:

| Parameter | Type | In | Default | Description |
| :--- | :---: | :---: | :---: | :--- |
| `instrument_id` | `int` | Path | *Required* | Unique internal instrument ID (e.g., 1 for RELIANCE, 2 for TCS). |
| `timeframe` | `string` | Query | `"1d"` | Candle timeframe (`"1d"`, `"1h"`, `"15m"`). |
| `as_of` | `string` | Query | `null` | Optional UTC ISO 8601 cut-off timestamp for historical backtesting. |
| `cross_instrument` | `bool` | Query | `true` | Whether to pool scale-invariant candidates across universe equities (recommended `true`). |
| `min_similarity` | `float`| Query | `0.55` | Minimum similarity threshold in $[0.0, 1.0]$. |
| `top_k` | `int` | Query | `15` | Slicing cap for top candidates after de-overlapping. |
| `deoverlap_window`| `int` | Query | `5` | Minimum separation in bars between independent candidates from the same stock. |
| `horizons` | `string` | Query | `"5,10"`| Comma-separated forward horizons in bars. |

#### Authorization & RBAC:
- Requires `viewer` role or above (`require_role("viewer")`). In development mode (`ECHO_AUTH_ENABLED=False`), local requests authenticate automatically with administrative context.

#### Response Contract (`MultiHorizonEnvelopesResponse`):

```json
{
  "instrument_id": 1,
  "symbol": "RELIANCE",
  "exchange_code": "NSE",
  "query_timestamp": "2026-10-22T00:00:00Z",
  "reference_close_price": 1190.00,
  "timeframe": "1d",
  "source_provenance": "FINALIZED_HISTORICAL_CANDLES",
  "cross_instrument": true,
  "similarity_threshold": 0.55,
  "research_label": "RESEARCH ONLY — HISTORICAL ANALOGUE DISTRIBUTION",
  "methodology_summary": "Empirical P10, P50, and P90 return percentiles derived from scale-invariant historical analogue matches. Non-parametric descriptive boundaries.",
  "disclaimer": "RESEARCH ONLY — HISTORICAL ANALOGUE DISTRIBUTION. Empirical percentiles are descriptive summaries of past analogues, not guaranteed price bounds, calibrated probabilities of profit, trade recommendations, stop-loss levels, or position-sizing instructions.",
  "envelopes": {
    "5d": {
      "horizon_bars": 5,
      "sample_size": 219,
      "p10": -0.051427,
      "p50": -0.005277,
      "p90": 0.044376,
      "mean_return": -0.004118,
      "interval_width": 0.095803,
      "implied_price_low": 1128.80,
      "implied_price_p50": 1183.72,
      "implied_price_high": 1242.81,
      "status": "VALID",
      "status_message": "Valid non-parametric empirical analogue distribution.",
      "uncertainty_metadata": {
        "empirical_holdout_coverage_rate": 0.7903,
        "nominal_expected_coverage": 0.80,
        "cluster_robust_95_ci": [0.7323, 0.8483],
        "width_efficiency_vs_vol_pct": -21.31,
        "positive_outcome_fraction": 0.4566,
        "positive_outcome_ci_95": [0.3921, 0.5228],
        "mean_return_ci_95": [-0.0091, 0.0008],
        "hansen_hodrick_overlap_adjusted": true
      }
    },
    "10d": {
      "horizon_bars": 10,
      "sample_size": 215,
      "p10": -0.077565,
      "p50": -0.011663,
      "p90": 0.058376,
      "mean_return": -0.012213,
      "interval_width": 0.135941,
      "implied_price_low": 1097.70,
      "implied_price_p50": 1176.12,
      "implied_price_high": 1259.47,
      "status": "VALID",
      "status_message": "Valid non-parametric empirical analogue distribution.",
      "uncertainty_metadata": {
        "empirical_holdout_coverage_rate": 0.7903,
        "nominal_expected_coverage": 0.80,
        "cluster_robust_95_ci": [0.7355, 0.8450],
        "width_efficiency_vs_vol_pct": -17.43,
        "positive_outcome_fraction": 0.4419,
        "positive_outcome_ci_95": [0.3773, 0.5085],
        "mean_return_ci_95": [-0.0195, -0.0049],
        "hansen_hodrick_overlap_adjusted": true
      }
    }
  }
}
```

---

## 3. Strict Safeguards & Data Integrity Invariants

1. **Zero Future Leakage**:
   - Query-time features are computed solely from bars with timestamp $\le T$.
   - Analogue candidate windows must end strictly before $T$ ($T_{\text{cand}} < T$).
   - A candidate's subsequent return $(P_{T_{\text{cand}}+h} - P_{T_{\text{cand}}}) / P_{T_{\text{cand}}}$ is included if and only if that return was fully finalized on or before $T$ ($T_{\text{cand}, i+h} \le T$). If an outcome was still pending as of $T$, it is excluded.
2. **Small-Sample Withholding**:
   - If fewer than 5 independent matches are found ($N < 5$), the status is flagged as `"INSUFFICIENT_SAMPLES"`.
   - All quantiles ($P_{10}, P_{50}, P_{90}$), widths, and implied prices are set strictly to `null`. ECHO **never fabricates quantiles** from small samples.
3. **Insufficient History Gate**:
   - Querying an instrument with $< 50$ bars of finalized candle history raises an `InsufficientHistoryException` (HTTP 422 Unprocessable Entity).
4. **De-overlapping Non-Maximum Suppression**:
   - Candidate matches within 5 bars of each other from the same instrument are clustered, keeping only the highest-similarity match to prevent double-counting.

---

## 4. UI Terminal Presentation

The feature is exposed through a compact, institutional-grade card: [`apps/web/components/ResearchEnvelopesCard.tsx`](file:///D:/AI/Projects/ECHO/apps/web/components/ResearchEnvelopesCard.tsx).

### Embedded Views:
1. **Instrument Detail Page**: [`apps/web/app/instruments/[id]/page.tsx`](file:///D:/AI/Projects/ECHO/apps/web/app/instruments/[id]/page.tsx#L448) — Displayed alongside deterministic signals and live indicators.
2. **Analogue Research Explorer**: [`apps/web/app/analogue/page.tsx`](file:///D:/AI/Projects/ECHO/apps/web/app/analogue/page.tsx#L290) — Displayed above the detailed analogue matches table.

### UI Features:
- **Mandatory Badge**: `RESEARCH ONLY — HISTORICAL ANALOGUE DISTRIBUTION`.
- **Horizon Switcher**: Dynamic pills to toggle between `5-DAY (5D)` and `10-DAY (10D)`.
- **Key Metrics Grid**: Downside ($P_{10}$), Median ($P_{50}$), Upside ($P_{90}$), and Envelope Spread ($P_{90} - P_{10}$), with implied price levels in Indian Rupees (₹).
- **Graphical Range Visualizer**: An intuitive horizontal bar comparing the historical return spread relative to the entry close ($0.00\%$) and implied price points.
- **Uncertainty & Calibration Parameters**: Displays empirical holdout coverage (79.0%), width efficiency (-17% to -21%), and cluster-robust 95% confidence intervals.
- **Graceful Fallback**: Displays clear informational messaging when fewer than 5 independent matches exist.

---

## 5. Prohibited Uses & Compliance Guidance

All outputs are strictly labeled `RESEARCH ONLY — HISTORICAL ANALOGUE DISTRIBUTION`.

**Prohibited Representations**:
- **NOT a Guaranteed Price Range**: Real-world price action can and will breach empirical envelopes (expected empirical breach rate is $\approx 20\%$).
- **NOT a Probability of Profit**: Historical positive return fractions are descriptive summaries of past regimes, not prospective odds of a profitable trade.
- **NOT an Execution Recommendation or Trade Signal**: The engine does not generate buy, sell, or hold commands.
- **NOT Stop-Loss or Position Sizing Instructions**: Envelopes provide research context for scenario analysis; they must not be used as automated order execution parameters.

---

## 6. Verification & Reproducibility Commands

```powershell
# 1. Run the Multi-Horizon Research Envelopes test suite
cd D:\AI\Projects\ECHO\backend
.\.venv\Scripts\pytest.exe tests/test_research_envelopes.py -v

# 2. Run the full backend test suite (119 tests)
cd D:\AI\Projects\ECHO\backend
.\.venv\Scripts\pytest.exe -q

# 3. Type-check the frontend Next.js application
cd D:\AI\Projects\ECHO\apps\web
npx tsc --noEmit

# 4. Production build of the frontend application
cd D:\AI\Projects\ECHO\apps\web
npm run build
```
