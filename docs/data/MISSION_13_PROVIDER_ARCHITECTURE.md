# ECHO INTELLIGENCE — MISSION 13
# EXTENSIBLE MARKET DATA PROVIDER ARCHITECTURE

**Document ID:** `DATA-13-ARCH-004`  
**Classification:** Backend Architecture & Multi-Source Provider Design  
**Application:** ECHO Intelligence Backend  
**Status:** ARCHITECTED & INTEGRATED

---

## 1. Architectural Principles

ECHO's market data subsystem is designed to support heterogeneous data providers while preserving strict provenance, deterministic normalization, and fail-closed security:

1. **Abstract Provider Adapter Interface (`BaseMarketDataProvider`):**  
   Every provider implements a unified interface exposing capabilities, market segments, supported intervals, rate limits, and health checks.
2. **Provenance Retention (`ProvenanceRecord`):**  
   Every raw payload retains originating provider ID, retrieval timestamp, original publication timestamp, raw content hash (SHA-256), and data quality status.
3. **Fail-Closed Error Handling:**  
   If a provider fails or rate-limits, the system falls back only to authorized alternative providers or returns an explicit error. Synthesizing random prices or pretending stale data is fresh is strictly prohibited.
4. **Intelligent Provider Routing:**  
   The provider switcher automatically directs requests based on instrument exchange:
   - Indian Equities (NSE/BSE): Direct to Samco / Angel One / local historical repository.
   - Global Equities (NASDAQ/NYSE): Direct to Twelve Data / Yahoo Finance / Finnhub.

---

## 2. Component Diagram

```
                     ┌───────────────────────────────────┐
                     │   FastAPI API Router (/api/v1)    │
                     └─────────────────┬─────────────────┘
                                       │
                     ┌─────────────────▼─────────────────┐
                     │    ProviderSwitcher / Manager     │
                     └───────┬───────────────┬───────────┘
                             │               │
             ┌───────────────▼───────┐       └───────────────┐
             │  Indian Market Feeds  │                       │ Global Feeds
             └───────┬───────────────┘                       │
                     │                                       │
     ┌───────────────┼───────────────┐               ┌───────┴───────┐
     │               │               │               │               │
┌────▼────┐    ┌─────▼─────┐   ┌─────▼─────┐   ┌─────▼─────┐   ┌─────▼─────┐
│  Samco  │    │   TejHQ   │   │  NSE/BSE  │   │  Twelve   │   │   Yahoo   │
│  Trade  │    │ (Hugging- │   │ Historical│   │   Data    │   │  Finance  │
│   API   │    │   Face)   │   │ Reports   │   │  Gateway  │   │  Gateway  │
└─────────┘    └───────────┘   └───────────┘   └───────────┘   └───────────┘
```

---

## 3. Provider Metadata & Telemetry Schema

Every active provider exposes structured diagnostic telemetry to the frontend workstation:

```typescript
export interface ProviderDiagnosticReport {
  provider_id: string;
  name: string;
  configured: boolean;
  credentials_present: boolean;
  authenticated: boolean;
  feed_status: "REAL_TIME" | "DELAYED" | "HISTORICAL" | "STALE" | "UNAVAILABLE";
  nse_coverage: string;
  bse_coverage: string;
  rate_limits: string;
  latency_ms?: number | null;
  error_message?: string | null;
}
```

This telemetry feeds directly into the **Data Sources Monitor** panel in the workstation settings and header indicators.
