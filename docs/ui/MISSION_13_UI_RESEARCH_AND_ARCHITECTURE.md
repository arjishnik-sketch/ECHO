# ECHO INTELLIGENCE — MISSION 13
# UI RESEARCH AND ARCHITECTURE SPECIFICATION

**Document ID:** `UI-13-ARCH-001`  
**Classification:** Frontend Architecture, UX/UI Research & Technical Specifications  
**Application:** ECHO Intelligence Institutional Trading Workstation  
**Repository:** `D:\AI\Projects\ECHO`  
**Target:** Web Interface (`apps/web`)  
**Status:** SPECIFIED & AUTHORIZED FOR IMPLEMENTATION

---

## 1. Executive Summary & Product Vision

ECHO Intelligence is an evidence-driven, cross-market historical observation platform for Indian (NSE, BSE) and Global equities. While previous milestones successfully established deterministic signals, quantitative analogue discovery, multi-layer evidence fusion, cryptographic signing, and transactional model governance, the user interface retained a generic SaaS dashboard layout.

Mission 13 transforms ECHO into a **high-density, institutional-grade market intelligence workstation**. The design language fuses:
- **TradingView-Grade Financial Charting:** Interactive multi-series candlestick, area, line, volume, crosshair, and indicator overlays.
- **Bloomberg Terminal-Inspired Information Density:** Dense data displays, keyboard navigation, real-time ticker monitors, and fast asset switching.
- **Linear-Inspired Minimalist Polish:** Restrained graphite-and-slate surfaces, electric cyan focus states, subtle micro-interactions, and uncluttered layout hierarchy.
- **Quantitative Research Rigor:** Mathematical transparency, clear distinction between model probability vs confidence vs accuracy, and truthful data provenance.

---

## 2. UI Engineering Research & Industry Standards

### 2.1 Financial Charting Engine: TradingView Lightweight Charts (v4.2.1)
- **Library Choice:** `lightweight-charts` v4.2.1 (already present in `apps/web/package.json`).
- **Core Advantages:**
  - High performance Canvas rendering capable of handling tens of thousands of data points at 60 FPS without DOM overhead.
  - Native support for Candlestick, Histogram (Volume), Line, Area, and Baseline series.
  - Built-in time scale, crosshair tracking, and price scale auto-scaling.
  - Apache 2.0 open-source license with minimal attribution footprint.
- **Key Engineering Invariants:**
  1. **Lifecycle & Memory Management:** React 18 StrictMode double-invokes effects in development. The chart instance must be managed inside a `useRef<IChartApi | null>(null)` and disposed explicitly via `chart.remove()` in the cleanup return function.
  2. **Responsive Resizing:** Replace rudimentary `window.addEventListener("resize")` with `ResizeObserver` observing the chart container wrapper, invoking `chart.applyOptions({ width: entry.contentRect.width })`.
  3. **Multi-Series Synchronization:** Candlestick series (primary) and Volume histogram series (secondary) share the same time scale with distinct price scale margins (`scaleMargins: { top: 0.8, bottom: 0 }` for volume).
  4. **Indicator Overlays:** Moving averages (SMA 20, SMA 50, EMA 200) and Bollinger / Envelopes rendered as synchronized LineSeries.
  5. **Prediction & Signal Markers:** Signal triggers, target price projections, and historical forecast horizons mapped via `series.setMarkers()` and `series.createPriceLine()`.
  6. **Interactive Tooltip & Crosshair:** Crosshair movement (`subscribeCrosshairMove`) delivers instantaneous OHLCV updates into a floating header strip rather than intrusive full-canvas re-renders.

### 2.2 Visualization Principles: Ant Design & Financial Data Display
- **Information Density:** Financial terminals require maximum data visibility per viewport square inch without optical noise. We employ:
  - Tabular numerals (`font-variant-numeric: tabular-nums`) across all prices, percentages, quantities, and timestamps to guarantee column alignment.
  - Compact row heights (32px to 38px) with subtle divider borders (`#1a2336`).
  - Right alignment for numeric metrics; left alignment for ticker symbols and names.
- **Visual Hierarchy & Focal Anchoring:**
  - Layer 1 (Primary Focal Area, 60%+): Dynamic candlestick chart with current timeframe and active quote summary.
  - Layer 2 (Contextual Panels, 25%): Live watchlist, active signals, scanner alerts, and regime indicators.
  - Layer 3 (Deep Intelligence & Evidence, 15%): Multi-layer fusion metrics, historical analogues, and disclosure provenance.
- **Semantic Color Strictness:**
  - Muted Emerald (`#10b981` / `#34d399`): Strictly reserved for positive price movement, upward yield, or validated bull stance.
  - Restrained Coral / Red (`#f43f5e` / `#fb7185`): Strictly reserved for negative price movement, drawdown, or adverse disclosure flags.
  - Electric Cyan (`#38bdf8`): Reserved for user focus, selected navigation items, active tab highlights, and crosshair guides.
  - Cool Gray (`#94a3b8` / `#64748b`): For neutral values, reference indicators, borders, and secondary copy.

### 2.3 Keyboard Navigation & Command Palette
- **Command Palette (`Ctrl+K` / `Cmd+K`):** Global overlay modal allowing instant search across instruments (NSE, BSE, Global), navigation to any system screen, timeframe switching, and provider toggling.
- **Direct Shortcuts:**
  - `1` through `8`: Quick screen switching (1: Terminal, 2: Markets, 3: Scanner, 4: Instruments, 5: Predictions, 6: Validation, 7: Research, 8: Portfolio).
  - `ESC`: Dismiss active dialogs, command palettes, and contextual menus.
  - `?`: Toggle keyboard shortcuts cheatsheet modal.

---

## 3. System Architecture & Component Hierarchy

```
apps/web/
├── app/
│   ├── layout.tsx                   # Master layout with ProviderContext & CommandPalette
│   ├── page.tsx                     # SCREEN A: Terminal (Main Workstation)
│   ├── markets/page.tsx             # SCREEN B: Markets Exploration
│   ├── scanner/page.tsx             # SCREEN C: Market Scanner
│   ├── instruments/[id]/page.tsx    # SCREEN D: Instrument Intelligence Workstation
│   ├── predictions/page.tsx         # SCREEN E: Prediction Lab & Validation Ledger
│   ├── backtesting/page.tsx         # SCREEN F: Quantitative Backtesting & Walk-Forward
│   ├── portfolio/page.tsx           # SCREEN G: Portfolio Intelligence (Honest Stance)
│   ├── analogue/page.tsx            # SCREEN H: Historical Analogue Research
│   ├── discovery/page.tsx           # Autonomous Market Discovery (Mode A)
│   ├── settings/page.tsx            # Data Providers & System Calibration
│   └── globals.css                  # Terminal design tokens & dark-first styling
├── components/
│   ├── terminal/
│   │   ├── TerminalWorkspace.tsx    # Primary workstation composite
│   │   ├── TradingChart.tsx         # Enterprise Lightweight Charts wrapper
│   │   ├── WatchlistPanel.tsx       # Real-time multi-exchange watchlist
│   │   ├── MarketTickerRibbon.tsx   # Top-line index & currency ribbon
│   │   ├── SignalStreamPanel.tsx    # Live rule-engine & probabilistic signals
│   │   ├── ScannerHighlights.tsx    # Real-time breakout & volume surge table
│   │   └── MarketRegimeWidget.tsx   # Current volatility & market regime badge
│   ├── shared/
│   │   ├── CommandPalette.tsx       # Ctrl+K global navigation & search
│   │   ├── KeyboardShortcutsModal.tsx
│   │   ├── StatCard.tsx             # Dense financial metric card
│   │   ├── FinancialTable.tsx       # Virtualized/compact financial table
│   │   ├── TimeframeSelector.tsx    # 1m, 5m, 15m, 1h, 1d, 1w selector
│   │   ├── MetricPill.tsx           # Directional & confidence badge
│   │   ├── EmptyState.tsx           # Honest, technical empty state
│   │   └── LoadingSkeleton.tsx      # Low-flicker shimmer loaders
│   ├── Header.tsx                   # Workstation top bar with live clock & status
│   └── Sidebar.tsx                  # Collapsible workstation navigation rail
└── lib/
    ├── api.ts                       # Typed REST client connecting to backend API
    ├── formatters.ts                # Tabular currency, percentage, and date utilities
    └── chart-themes.ts              # TradingView palette & canvas styling options
```

---

## 4. Technical Constraints & Data Truthfulness

1. **No Simulated Real-Time Values:** If the backend provides an instrument quote or candle, display it with exact timestamp and provider attribution (`Samco` or `Yahoo Finance`). If data is missing or markets are closed, show explicit status (`MARKET_CLOSED`, `NO_RECORDS`, or `UNAVAILABLE`).
2. **Strict Metric Distinction in Prediction Lab:**
   - **Model Probability:** Internal logistic/Bayesian output score ($P \in [0, 1]$).
   - **Model Confidence:** Evidence provenance and source credibility weighting ($C \in [0, 1]$).
   - **Historical Accuracy:** Empirical percentage of past directional forecasts verified on out-of-sample data.
   - **Statistical Significance:** Wilson score 95% confidence intervals derived from sample size $N$.
   - **Expected Return:** Arithmetic or geometric mean return of historical analogue outcomes.
   Under no circumstances shall confidence be reported as accuracy, nor shall uncalibrated 95% confidence claims be fabricated.
3. **Licensing & Attribution:**
   TradingView Lightweight Charts is licensed under Apache License 2.0. Attribution is embedded in the chart container footer with a clean link to `tradingview.com/lightweight-charts`.
