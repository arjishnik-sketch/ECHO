# ECHO Intelligence — Phase 5: Premium Market Experience & Provider Switcher

**Deliverable Report**  
**Date**: October 2026  
**Repository Root**: `D:\AI\Projects\ECHO`  
**Status**: Production Ready & Fully Tested (79/79 Pytest, 0 TS Errors, 0 ESLint Warnings, 11/11 Next.js Routes)

---

## 1. Executive Summary

Phase 5 elevates ECHO Intelligence into an institutional-grade financial intelligence terminal. It introduces:
1. **Persistent Market Data Provider Switcher**: An authoritative backend provider manager with client-side persistence and explicit multi-fact provenance disclosures.
2. **Institutional Financial-Terminal Design System**: High-density UI with a deep midnight navy palette, graphite/blue-black surfaces, electric teal live accents, icy blue navigational cues, tabular monospaced numerals, and dual market session badges aligned to IST exchange hours (`Asia/Kolkata`).
3. **Rigorous Provider Routing & Fallback Guarantees**:
   - Zero-fabrication guarantee: Yahoo Finance is **never** labeled `REAL_TIME` or `LIVE`.
   - Global Instrument Isolation: Global equities (e.g., NASDAQ, NYSE) requested under Samco are cleanly and transparently routed to Yahoo Finance with full attribution.
   - Mixed-Source Indicator Prevention: Real-time indicators disclose candle provenance and do not claim live tick status when calculated from historical daily bars.
   - Credential Confidentiality: API secrets, passwords, and tokens are never rendered in API responses, logs, or UI cards.

---

## 2. Provider Selection & Routing Architecture

### 2.1 The Three-Fact Semantic Rule

To eliminate ambiguity between user UI preference, authoritative server execution, and underlying feed capabilities, ECHO explicitly separates and communicates three distinct facts across every view:

| Metric | Property | Source of Truth | Permitted Values |
| :--- | :--- | :--- | :--- |
| **Selected Provider** | `selected_provider` | Browser `localStorage` (`echo_selected_provider`) | `samco`, `yfinance` |
| **Active Provider** | `active_provider` | Authoritative Backend Config (`ECHO_DATA_PROVIDER`) | `samco`, `yfinance`, `breeze` |
| **Feed Mode** | `feed_status` | Live Provider Telemetry & Connection Handshake | `REAL_TIME`, `DELAYED`, `HISTORICAL`, `STALE`, `UNAVAILABLE` |

```
                       ┌──────────────────────────────────────┐
                       │    Browser Client UI (Header/Pop)    │
                       └──────────────────┬───────────────────┘
                                          │
                         1. Selected Provider (localStorage)
                                          │
                                          ▼
                       ┌──────────────────────────────────────┐
                       │   POST /api/v1/providers/select      │
                       │   GET  /api/v1/providers/active      │
                       └──────────────────┬───────────────────┘
                                          │
                     2. Authoritative Active Provider (Backend)
                                          │
                   ┌──────────────────────┴──────────────────────┐
                   │                                             │
                   ▼                                             ▼
       ┌───────────────────────┐                     ┌───────────────────────┐
       │      Samco Trade      │                     │     Yahoo Finance     │
       │  (NSE / BSE Equities) │                     │ (Global / Historical) │
       └───────────┬───────────┘                     └───────────┬───────────┘
                   │                                             │
                   │ Has Credentials & WSS Connected?            │ Free Public API
                   ├─► YES: REAL_TIME                            └─► ALWAYS: DELAYED (15m)
                   └─► NO:  UNAVAILABLE / Auto-fallback
```

### 2.2 Global Symbol Fallback Protocol

Samco Trade API exclusively licenses Indian cash equities and index scrips on the National Stock Exchange (NSE) and Bombay Stock Exchange (BSE). When a user selects Samco and views a global instrument (e.g. `AAPL`, `MSFT`, `^GSPC` on NASDAQ/NYSE):
1. **Clean Route Delegation**: Backend `CandleService` detects `inst.exchange_code.upper() not in ["NSE", "BSE"]` and delegates directly to `YahooFinanceProvider`.
2. **Explicit Provenance Disclosure**: The response metadata explicitly sets:
   - `provider_source: "Yahoo Finance (Global Fallback for NASDAQ)"`
   - `freshness_explanation: "Samco Trade API only supports NSE and BSE cash equities. Global symbol AAPL (NASDAQ) was cleanly routed to Yahoo Finance research fallback."`
   - `data_freshness: "delayed_15m"`
3. **UI Awareness**: The Instrument Detail view renders a contextual informational notice explaining the routing to the operator.

### 2.3 Cache Invalidation On Switch

When the operator switches the active provider via the header popover or Settings:
- The backend updates `settings.ECHO_DATA_PROVIDER` in runtime.
- The React `ProviderContext` fires `setProviderChangeKey((prev) => prev + 1)`.
- All active query hooks (`fetchCandles`, `fetchLiveIndicators`, `fetchInstrumentQuote`) re-fetch immediately with the new provider parameter, purging stale local component state.

---

## 3. Institutional Visual Refresh

### 3.1 Design Tokens & Color Palette

The visual design system implements an institutional dark financial theme:

- **Deep Midnight Background**: `#060913` with subtle radial tonal background highlights.
- **Surface**: `#0d1424` (primary panel containers).
- **Surface Elevated**: `#131c31` (interactive cards, tables, popovers).
- **Restrained Borders**: `#1e293b` (structural borders), `#334155` (interactive hover boundaries).
- **Electric Teal (Primary Accent)**: `#14b8a6` (`#0d9488` hover, glow `#14b8a61a`) — designated strictly for verified live streaming, active feeds, and real-time indicators.
- **Icy Blue (Focus & Navigation)**: `#38bdf8` (`#0284c7` hover) — for selected controls, active navigation, and deep-dive links.
- **Emerald Green (Positive Movement)**: `#10b981` (pills `#022c22` with `#065f46` borders) — for upward price delta and calibrated indicators.
- **Muted Coral (Negative Movement)**: `#fb7185` (pills `#4c0519` with `#9f1239` borders) — for downward price delta and risk boundary breaches.

### 3.2 High-Density Financial Typography

- **Tabular Figures**: Every price, volume, percentage, score, and timestamp utilizes `.tabular-nums` and `font-mono` to prevent layout shift during ticks.
- **Visible Focus Rings**: Clean icy-blue focus outlines (`focus-visible:ring-2 focus-visible:ring-primary focus-visible:outline-none`) for keyboard accessibility.
- **Motion Restraint**: `@media (prefers-reduced-motion: reduce)` dampens all animations and pulse effects.

### 3.3 Reusable Institutional Components

1. **`ProviderSelector`** (`apps/web/components/ProviderSelector.tsx`):
   - Compact header popover trigger displaying `DATA: [PROVIDER] [FEED_MODE]`.
   - Expanded card displaying the Three-Fact matrix.
   - Interactive options for Yahoo Finance and Samco Trade API with credential warning badges and immediate switching.
2. **`MarketStatusBadge`** (`apps/web/components/MarketStatusBadge.tsx`):
   - Real-time IST exchange calendar checking whether the current time in `Asia/Kolkata` is within trading hours (09:15 - 15:30 IST, Monday to Friday).
   - Shows `NSE/BSE: OPEN` (emerald), `POST-MKT` (amber), or `CLOSED` (slate).
3. **`MovementBadge`** (`apps/web/components/MovementBadge.tsx`):
   - Standardized price movement pill rendering absolute change, currency sign, and percentage change with direction icons (`TrendingUp`, `TrendingDown`, `Minus`).
4. **`DataProvenanceBadge`** (`apps/web/components/DataProvenanceBadge.tsx`):
   - Standard attribution pill displaying data source (`Yahoo Finance` or `Samco`), timeliness mode (`REAL_TIME`, `DELAYED`, `HISTORICAL`), source exchange timestamp, and latency in milliseconds.

---

## 4. Settings Page & Operator Runbook

The Settings page (`apps/web/app/settings/page.tsx`) features:
1. **Live Diagnostics & Probes**: Telemetry checking backend service, PostgreSQL port 5432, readiness probe (`/ready`), and authoritative provider.
2. **Provider Switcher Panel**: Full interactive controls to select between Yahoo Finance and Samco Trade API.
3. **Safe Credential Indicators**: Shows `CONFIGURED IN ENVIRONMENT` vs `MISSING (.env)` without leaking API keys, secrets, or passwords.
4. **Samco Setup & IP Whitelisting Runbook**:
   - **Step 1**: Register a free developer account on the Samco Developer Portal.
   - **Step 2**: Obtain public static IP via `curl ifconfig.me` and register it in the Samco IP whitelist.
   - **Step 3**: Configure `.env` with:
     ```env
     ECHO_DATA_PROVIDER=samco
     SAMCO_API_KEY=your_api_key_here
     SAMCO_SECRET_KEY=your_secret_key_here
     SAMCO_USER_ID=your_user_id
     SAMCO_PASSWORD=your_password
     SAMCO_YOB=your_birth_year
     ```

---

## 5. Verification Matrix

### 5.1 Backend Test Suite (Pytest)
```
============================= test session starts =============================
platform win32 -- Python 3.10.4, pytest-8.3.3 -- D:\AI\Projects\ECHO\backend\.venv\Scripts\python.exe
testpaths: backend/tests

backend/tests/test_analogue_api.py .................................. PASSED [  7%]
backend/tests/test_analogue_engine.py ............................... PASSED [ 15%]
backend/tests/test_backtesting.py ................................... PASSED [ 18%]
backend/tests/test_candles.py ....................................... PASSED [ 21%]
backend/tests/test_features.py ...................................... PASSED [ 30%]
backend/tests/test_health.py ........................................ PASSED [ 31%]
backend/tests/test_instruments.py ................................... PASSED [ 36%]
backend/tests/test_markets.py ....................................... PASSED [ 37%]
backend/tests/test_provider.py ...................................... PASSED [ 40%]
backend/tests/test_provider_qualification.py ........................ PASSED [ 53%]
backend/tests/test_provider_switcher.py ............................. PASSED [ 63%]
backend/tests/test_realtime_streaming.py ............................ PASSED [ 78%]
backend/tests/test_security.py ...................................... PASSED [ 82%]
backend/tests/test_signals.py ....................................... PASSED [ 88%]
backend/tests/test_universe_indexing.py ............................. PASSED [100%]

============================= 79 passed in 15.70s =============================
```

### 5.2 TypeScript Compilation Check
```bash
cd apps/web && npx tsc --noEmit
# Exit code: 0 (Zero errors)
```

### 5.3 ESLint Linter Check
```bash
cd apps/web && npm run lint
# Exit code: 0 (No ESLint warnings or errors)
```

### 5.4 Production Build Verification
```bash
cd apps/web && npm run build
# Exit code: 0
# 11/11 Static & Dynamic Routes Generated Successfully:
#   / (Overview)
#   /markets (Markets Explorer & Charts)
#   /instruments/[id] (Deep Dive, Signals & Indicators)
#   /analogue (Analogue Pattern Retrieval)
#   /forecast (Statistical Forward Outcomes)
#   /signals (Multi-factor Confluence Signals)
#   /backtesting (Walk-Forward Strategy Validation)
#   /universe (Universe Status & Ingestion Controls)
#   /settings (Diagnostics & Provider Configuration)
#   /_not-found
```

---

## 6. Git Summary & File Inventory

| File Path | Description |
| :--- | :--- |
| `backend/app/schemas/provider.py` | `ProviderSelectRequest` & `ActiveProviderStatus` schemas with timezone-aware datetime defaults |
| `backend/app/api/v1/endpoints/providers.py` | `GET /providers/active` & `POST /providers/select` endpoints |
| `backend/app/services/candle_service.py` | Provider-aware candle retrieval with clean global exchange delegation |
| `backend/app/api/v1/endpoints/instruments.py` | `?provider=` query parameter handling for candles and quotes |
| `backend/app/indicators/engine.py` | Mixed-source indicator prevention and explicit provenance tracking |
| `backend/app/api/v1/endpoints/streaming.py` | Provider parameter support on indicator endpoints |
| `backend/tests/test_provider_switcher.py` | 8 dedicated unit and integration tests for switching and routing |
| `apps/web/tailwind.config.js` | Refreshed institutional dark palette (midnight, graphite, electric teal, icy blue) |
| `apps/web/app/globals.css` | Radial gradients, tabular numbers, focus rings, reduced motion styling |
| `apps/web/lib/api.ts` | Provider status API client functions and typed query extensions |
| `apps/web/context/ProviderContext.tsx` | React Context managing persistent provider state and cache invalidation |
| `apps/web/components/ProviderSelector.tsx` | Institutional header popover with Three-Fact status matrix |
| `apps/web/components/MarketStatusBadge.tsx` | Indian market session status pill (`Asia/Kolkata` hours) |
| `apps/web/components/MovementBadge.tsx` | Standardized tabular numeral movement badge |
| `apps/web/components/DataProvenanceBadge.tsx` | Provenance attribution pill with latency and source timestamp |
| `apps/web/components/Header.tsx` | Application header integrating ProviderSelector and MarketStatusBadge |
| `apps/web/app/instruments/[id]/page.tsx` | Provider-aware instrument deep dive with dual source badges |
| `apps/web/app/markets/page.tsx` | Provider-aware market chart with provenance indicators |
| `apps/web/app/page.tsx` | Institutional telemetry strip and dynamic provider status |
| `apps/web/app/settings/page.tsx` | Interactive provider switcher and Samco setup runbook |
| `docs/provider-switcher-and-visual-refresh.md` | Complete deliverable documentation report |
