# ECHO INTELLIGENCE — MISSION 13.2 LICENSING EVIDENCE REGISTER
## Legal Terms, Redistribution Rights & Usage Policies for Market Data Providers

**Project:** ECHO Intelligence  
**Document Classification:** Legal Compliance & Intellectual Property Audit  
**Standard:** Strict Truthfulness in Licensing Claims | Explicit Redistribution Restrictions  

---

## 1. EXECUTIVE LICENSING STATEMENT

ECHO Intelligence does not claim commercial redistribution licenses for proprietary exchange feeds. In compliance with financial regulatory frameworks and exchange market-data policies, ECHO's data layer operates strictly under **internal analytical research and non-commercial development** guidelines. 

All providers integrated or evaluated are cataloged below with direct citations to their terms of service, acceptable use policies, and redistribution boundaries.

---

## 2. PROVIDER LICENSING MATRIX

| Provider | Official Data Policy / Terms URL | Permitted Use | Commercial Redistribution | Authentication Required | ECHO Operational Stance |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Yahoo Finance** | [Yahoo Terms](https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html) | Personal / Academic Research | **STRICTLY PROHIBITED** | No (Unofficial Scraping / Library) | Personal research only. Delayed 15m quotes. Never claimed as licensed commercial feed. |
| **Twelve Data** | [Twelve Data Terms](https://twelvedata.com/terms) | Personal / Internal Apps (Free Tier) | **PROHIBITED** without Enterprise License | Yes (`apikey`) | Free tier demo mode (8 calls/min). Marked `DEMO_ONLY`. |
| **Finnhub** | [Finnhub Terms](https://finnhub.io/terms) | Personal Sandbox (Free Tier) | **PROHIBITED** on Free Tier | Yes (`token`) | Free sandbox requiring dedicated key. Marked `AUTH_REQUIRED`. |
| **Stooq** | [Stooq Terms](https://stooq.com) | Personal Manual Download | **PROHIBITED** for Automated Scraping | No (Cloudflare Protected) | Automated programmatic access blocked by anti-bot challenge. Excluded from production. |
| **NSE India** | [NSE Data Policy](https://www.nseindia.com/static/market-data/nse-data-policy) | Public Historical Record Inspection | **STRICTLY PROHIBITED** without Vendor License | No (Public Bhavcopy Archives) | End-of-day public archive analysis only. Real-time streaming requires official market data vendor agreement. |
| **BSE India** | [BSE Data Policy](https://www.bseindia.com) | Public Historical Bhavcopy | **PROHIBITED** without License | No (Public Bhavcopy) | End-of-day historical analysis only. |
| **TejHQ** | [TejHQ Dev](https://tejhq.dev/) | Academic / Quant Research | Limited by Provider Agreement | Optional / Keyed | Valid for research datasets. Licensing status: `UNVERIFIED` for commercial redistribution. |
| **Samco Trade API** | [Samco Terms](https://www.samco.in/) | Account Holders / Algorithmic Trading | **PROHIBITED** for Non-Account Redistribution | Yes (API Key + Secret + TOTP Session) | Requires active funded brokerage account. Marked `AUTH_REQUIRED` until authenticated. |

---

## 3. EXCHANGE DATA POLICY DEEP-DIVE (NSE & BSE)

### 3.1 National Stock Exchange of India (NSE)
- **Policy Reference:** [NSE Market Data Policy](https://www.nseindia.com/static/market-data/nse-data-policy)
- **Key Clauses:**
  1. Real-time market feeds (Level 1, Level 2, Level 3 tick-by-tick) are proprietary intellectual property of NSE Data & Analytics Ltd.
  2. Any redistribution, commercial broadcast, or multi-user display of real-time or delayed data requires a formal **Market Data Vendor Agreement** and recurring licensing fees.
  3. Historical end-of-day Bhavcopy reports published under `https://www.nseindia.com/all-reports` are public statistical records available for compliance and educational reference, but cannot be re-packaged for commercial sale as a raw market data feed.
- **ECHO Architectural Stance:**
  ECHO uses NSE historical archives strictly for historical simulation VaR, regime testing, and model validation. Real-time order execution and proprietary tick distribution are disabled.

### 3.2 Bombay Stock Exchange (BSE)
- **Policy Reference:** BSE Information Services Policy.
- **Key Clauses:**
  1. BSE trade and quote marks are copyrighted marks of BSE Ltd.
  2. End-of-day equity Bhavcopy records are provided for post-trade public reconciliation.

---

## 4. TELEMETRY BADGING COMPLIANCE

In accordance with these findings, the ECHO trading workstation displays:
1. `LICENSING: UNVERIFIED` on all free or reverse-engineered market data sources in `DataSourceMonitor.tsx`.
2. Explicit `SANDBOX / DEMONSTRATION` disclaimers across all risk exposure interfaces.
3. No claims that ECHO is an authorized NSE/BSE market data vendor.
