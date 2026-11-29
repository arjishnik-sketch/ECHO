# ECHO INTELLIGENCE — MISSION 13.1 DATA LICENSING & GOVERNANCE REVIEW
## Legal & Operational Compliance Re-Audit Across Free & Low-Cost Market Data Sources

**Audit Date:** 2026-11-29  
**Repository:** `D:\AI\Projects\ECHO`  
**Classification:** Regulatory & IP Compliance Review

---

### 1. Executive Directive & Critical Clarifications

A previous report prematurely categorized certain community datasets as open-source (`Apache-2.0`).

Under Mission 13.1, direct inspection of the authoritative metadata and terms on HuggingFace Hub and upstream source repositories confirms that:
1. **TejHQ Dataset License is `other` (`exchange-public-data`), NOT Apache-2.0.**
2. While the data processing pipeline code ([github.com/tejhq/tej-bazaar](https://github.com/tejhq/tej-bazaar)) is released under the MIT License, **the underlying market data is derived directly from official exchange files.**
3. TejHQ explicitly documents in its repository terms:
   > *"The MIT licence covers the code, not the data. The data is derived from exchange-published files and TejHQ holds no exchange licence, so it cannot grant rights on the exchanges' behalf. Free for personal and research use; check NSE and BSE terms before redistribution or commercial use."*
4. A dataset being technically downloadable over HTTP or HuggingFace does **NOT** grant commercial redistribution rights.

---

### 2. Multi-Tier Governance & Licensing Matrix

| Data Source | Formal License Tag | Personal Research | Internal Private Workstation | Public Showcase / Demo | Commercial Multi-Tenant SaaS | Redistribution Rights | Retention Rights | Attribution Requirements |
|:---|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---|
| **TejHQ (`tejhq/indian-markets`)** | `other` (`exchange-public-data`) | **PERMITTED** | **PERMITTED** | CONDITIONAL (Derived indicators only) | **RESTRICTED (Requires direct NSE/BSE exchange license)** | **NO** | YES (Local research cache) | Must attribute TejHQ & NSE/BSE source |
| **Official NSE/BSE Bhavcopy** | Public Regulatory Settlement | **PERMITTED** | **PERMITTED** | CONDITIONAL (Derived/Delayed) | **RESTRICTED (Commercial redistribution requires data vendor agreement)** | **NO** | YES (Regulatory archive) | Must cite National Stock Exchange of India |
| **Yahoo Finance (`yfinance`)** | Proprietary Dissemination | **PERMITTED** | **PERMITTED** | CONDITIONAL (15-min delay mandatory) | **RESTRICTED (Violates Terms of Service if resold)** | **NO** | TEMPORARY (Ephemeral cache) | Display "Data delayed 15 minutes" |
| **Twelve Data** | Developer API Terms | **PERMITTED** | **PERMITTED** | **PERMITTED** (Free tier 8 req/min) | **PERMITTED** (Requires Commercial Paid Plan) | CONDITIONAL (Per plan) | Ephemeral / Standard DB | "Powered by Twelve Data" |
| **Finnhub** | Developer API Terms | **PERMITTED** | **PERMITTED** | **PERMITTED** (Free tier 60 req/min) | **PERMITTED** (Requires Commercial Paid Plan) | CONDITIONAL (Per plan) | Ephemeral / Standard DB | "Market Data provided by Finnhub" |
| **Samco Trade API** | Broker Client License | **PERMITTED** | **PERMITTED** (Personal Trading Account) | **RESTRICTED** | **RESTRICTED (Personal execution only)** | **NO** | Operational session | Samco Securities attribution |
| **Stooq** | Anti-bot Challenge | **N/A** | **N/A** | **N/A** | **N/A** | **N/A** | **N/A** | **DEFECTIVE / BLOCKED** (Anti-bot script prevents automated ingestion) |

---

### 3. Four Operational Deployment Stances for ECHO

ECHO Intelligence strictly enforces four compliance boundaries:

#### Tier 1: Personal Quantitative Research (Local Machine)
- **Scope:** Single quantitative researcher running locally (`localhost`).
- **Permitted Data Providers:** All tested providers (Yahoo Finance, TejHQ, Official Bhavcopy, Samco API, Twelve Data).
- **Compliance Status:** 100% compliant with fair-use and personal educational research provisions.

#### Tier 2: Private Institutional Workstation (Single Firm / Prop Desk)
- **Scope:** Internal research firm or private family office running dedicated servers without external clients.
- **Permitted Data Providers:** TejHQ (local EOD database), Official Exchange Bhavcopy settlement reconciliation, authenticated broker APIs (Samco, Angel One, Upstox).
- **Compliance Status:** Compliant for proprietary strategy discovery and risk analytics.

#### Tier 3: Public Research Showcase (GitHub / Portfolio Demo)
- **Scope:** Public web interface demonstrating ECHO capabilities.
- **Mandatory Constraints:**
  - Zero raw tick or raw candle redistribution.
  - Delayed status disclosure clearly visible.
  - Derived analytical metrics (analogue scores, prediction calibration, VaR) displayed rather than downloadable raw bulk historical feeds.

#### Tier 4: Commercial Institutional SaaS (Paid Client Subscription)
- **Scope:** Monetized financial intelligence platform serving third-party subscribers.
- **Mandatory Requirements:**
  - Must execute formal **Market Data Vendor Agreements** with NSE Data & Analytics Ltd and BSE Ltd.
  - Direct exchange feeds or enterprise licensed aggregators (Refinitiv, Bloomberg, Interactive Data).
  - Provider API keys and credentials stored exclusively in backend vault/environment; zero client-side exposure.

---

### 4. Technical Enforcement Rules in ECHO Codebase

1. **Server-Side Credential Isolation:** All API keys (`SAMCO_API_KEY`, `TWELVE_DATA_API_KEY`, `FINNHUB_API_KEY`) reside exclusively in backend environment configuration (`backend/app/core/config.py`).
2. **Honest License Declarations in UI:** The `DataSourceMonitor` component must reflect the exact licensing class (`Class A Research`, `Class B Private Workstation`, `Class D Restricted`) rather than claiming open-source commercial freedom.
3. **Audit Trail Retention:** When caching external provider records, ECHO stores provider identifier and ingestion timestamp to ensure complete provenance auditability.
