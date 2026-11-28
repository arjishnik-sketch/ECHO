# ECHO INTELLIGENCE — MISSION 13
# MARKET DATA LICENSING & COMPLIANCE MATRIX

**Document ID:** `DATA-13-LICE-003`  
**Classification:** Legal Compliance, Data Rights & Regulatory Licensing  
**Status:** SPECIFIED & AUDITED

---

## 1. Compliance Tiers & Operational Modes

ECHO Intelligence distinguishes between four operational environments:
1. **Personal Research (Tier 1):** Single-user offline model training, walk-forward validation, local backtesting.
2. **Private Internal Workstation (Tier 2):** Authenticated workstation deployed for private quantitative research or proprietary trading.
3. **Public Non-Commercial Platform (Tier 3):** Open web application showcasing historical research, educational models, and delayed market data.
4. **Commercial Multi-User Service (Tier 4):** Paid institutional subscription service offering real-time intelligence feeds.

---

## 2. Comprehensive Licensing Matrix by Provider

| Provider | Permitted Tiers | Public Display Permitted? | Redistribution Permitted? | Local Storage / Caching? | Terms & Conditions Summary |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Samco Trade API** | Tier 1, Tier 2 | **NO** (Private Only) | **NO** | Allowed for private order logging & backtesting | Scoped specifically for trading account holders to execute transactions and monitor private portfolios. Exchange agreements prohibit public republishing. |
| **TejHQ (HuggingFace)** | Tier 1, Tier 2, Tier 3 | **YES** (With Attribution) | **YES** (Under Dataset License) | **YES** (Full Local Repository) | Community dataset released under open research license. Ideal for local versioned historical databases. |
| **NSE Public Reports** | Tier 1, Tier 2 | **NO** (Fair Use/Internal) | **NO** | Permitted for internal archival | Downloadable for public reference, but NSE Data Policy strictly regulates commercial redistribution or web mirroring. |
| **BSE Bhavcopy** | Tier 1, Tier 2 | **NO** (Fair Use/Internal) | **NO** | Permitted for internal archival | Subject to BSE information policy. Permitted for private research and regulatory compliance verification. |
| **Twelve Data** | Tier 1, Tier 2 (Free) / Tier 3, 4 (Paid) | **Paid Tier Only** | **Paid Tier Only** | Permitted on free tier for temporary caching | Free tier terms specify private, internal analytics. Commercial public display requires commercial plan with display license. |
| **Finnhub** | Tier 1, Tier 2 (Free) / Tier 3, 4 (Paid) | **NO** (Free Tier) | **NO** | Permitted for private cache | Free tier is for non-commercial personal/research use. Commercial redistribution requires enterprise data agreement. |
| **Yahoo Finance** | Tier 1 (Research Only) | **NO** | **NO** | Temporary memory cache only | Terms of Service strictly specify personal, non-commercial use. Unsuitable for commercial redistribution or public commercial SaaS. |

---

## 3. Mandatory Engineering Rules

1. **Do Not Expose Private Broker Credentials:** API secrets, user keys, and tokens remain strictly on the backend (`.env` / secure environment). No client-side browser exposure.
2. **Clear Licensing Badges in UI:** Every displayed instrument and candle series indicates its data provider and licensing tier (`PRIVATE_RESEARCH`, `COMMUNITY_OPEN`, or `BROKER_PRIVATE`).
3. **Honest Stance for Public Deployments:** When deployed in public or multi-user mode, real-time proprietary broker feeds must be isolated or replaced with licensed or delayed community sources.
