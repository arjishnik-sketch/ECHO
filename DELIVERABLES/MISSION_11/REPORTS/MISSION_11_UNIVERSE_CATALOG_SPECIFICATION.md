# ECHO INTELLIGENCE — MISSION 11 REPORT
# UNIVERSE CATALOG SPECIFICATION: NIFTY 100 & INDIAN BENCHMARKS

**Mission ID:** MISSION-11  
**Document:** Universe Catalog & Taxonomy Specification  
**Date:** November 28, 2026  
**Status:** IMPLEMENTED & SYNCHRONIZED  

---

## 1. Scope & Design Principles

The NIFTY 100 index represents the top 100 companies based on full market capitalization listed on the National Stock Exchange of India (NSE). It captures approximately 80% of the free-float market capitalization and over 85% of total traded volume across Indian equity cash markets.

To ensure quantitative and technical integrity, the universe registry enforces:
1. **Symbol Normalization:** All symbols are stored in standard uppercase ticker notation (e.g. `RELIANCE`, `TCS`, `INFY`) with exact exchange mapping (`NSE`).
2. **Provider Suffix Resolution:** Provider tickers explicitly map to Yahoo Finance conventions (e.g. `RELIANCE.NS`, `TCS.NS`, `^NSEI` for Nifty 50, `^INDIAVIX` for India VIX).
3. **Sector & Industry Hierarchies:** Every constituent is mapped to standardized sectors (Information Technology, Financial Services, Energy, Consumer Goods, Automobile, Healthcare, Metals & Mining, Capital Goods, Consumer Services, Utilities, Chemicals, Construction Materials).
4. **Benchmark Anchors:** Key macro benchmark indices are permanently registered to enable relative-strength calculations, beta estimation, and volatility regime tracking.

---

## 2. Benchmark Indices Catalog

| Symbol | Provider Ticker | Exchange | Asset Type | Name | Sector / Role |
|---|---|---|---|---|---|
| `NIFTY50` | `^NSEI` | NSE | index | Nifty 50 Index | Primary Equity Benchmark (Top 50 scrips) |
| `NIFTYBANK` | `^NSEBANK` | NSE | index | Nifty Bank Index | Banking Sector Benchmark (Top 12 banks) |
| `INDIAVIX` | `^INDIAVIX` | NSE | index | India Volatility Index | Implied Volatility & Risk Regime Anchor |

---

## 3. Sector Distribution of NIFTY 100 Constituents

```mermaid
pie title NIFTY 100 Sector Weight Distribution (by Count)
    "Financial Services & Banking" : 23
    "Consumer Goods & FMCG" : 10
    "Information Technology" : 10
    "Automobile & Components" : 10
    "Healthcare & Pharmaceuticals" : 10
    "Capital Goods & Defence" : 10
    "Energy, Oil & Utilities" : 12
    "Metals & Mining" : 7
    "Consumer Discretionary & Retail" : 8
    "Chemicals & Materials" : 6
    "Real Estate & Others" : 5
```

---

## 4. Representative Constituent Catalog (Excerpt)

### 4.1 Information Technology
- `TCS` (`TCS.NS`) — Tata Consultancy Services Ltd (IT Services)
- `INFY` (`INFY.NS`) — Infosys Ltd (IT Services)
- `HCLTECH` (`HCLTECH.NS`) — HCL Technologies Ltd (IT Services)
- `WIPRO` (`WIPRO.NS`) — Wipro Ltd (IT Services)
- `TECHM` (`TECHM.NS`) — Tech Mahindra Ltd (IT Services)
- `LTIM` (`LTIM.NS`) — LTIMindtree Ltd (IT Services)
- `PERSISTENT` (`PERSISTENT.NS`) — Persistent Systems Ltd (Software Products)
- `COFORGE` (`COFORGE.NS`) — Coforge Ltd (IT Services)

### 4.2 Financial Services & Private / Public Banking
- `HDFCBANK` (`HDFCBANK.NS`) — HDFC Bank Ltd (Private Sector Bank)
- `ICICIBANK` (`ICICIBANK.NS`) — ICICI Bank Ltd (Private Sector Bank)
- `SBIN` (`SBIN.NS`) — State Bank of India (Public Sector Bank)
- `KOTAKBANK` (`KOTAKBANK.NS`) — Kotak Mahindra Bank Ltd (Private Sector Bank)
- `AXISBANK` (`AXISBANK.NS`) — Axis Bank Ltd (Private Sector Bank)
- `BAJFINANCE` (`BAJFINANCE.NS`) — Bajaj Finance Ltd (Non-Banking Finance)
- `BAJAJFINSV` (`BAJAJFINSV.NS`) — Bajaj Finserv Ltd (Financial Holding)
- `CHOLAFIN` (`CHOLAFIN.NS`) — Cholamandalam Investment & Finance (Vehicle Finance)
- `MUTHOOTFIN` (`MUTHOOTFIN.NS`) — Muthoot Finance Ltd (Gold Loans)
- `HDFCLIFE` (`HDFCLIFE.NS`) — HDFC Life Insurance Co Ltd (Life Insurance)

### 4.3 Energy, Power & Utilities
- `RELIANCE` (`RELIANCE.NS`) — Reliance Industries Ltd (Integrated Oil, Retail, Telecom)
- `ONGC` (`ONGC.NS`) — Oil & Natural Gas Corp Ltd (Exploration & Production)
- `BPCL` (`BPCL.NS`) — Bharat Petroleum Corp Ltd (Refining & Marketing)
- `NTPC` (`NTPC.NS`) — NTPC Ltd (Thermal Power Generation)
- `POWERGRID` (`POWERGRID.NS`) — Power Grid Corporation of India (Power Transmission)
- `COALINDIA` (`COALINDIA.NS`) — Coal India Ltd (Coal Mining)
- `TATAPOWER` (`TATAPOWER.NS`) — Tata Power Co Ltd (Integrated Power)

### 4.4 Automobile & Components
- `MARUTI` (`MARUTI.NS`) — Maruti Suzuki India Ltd (Passenger Cars)
- `M&M` (`M&M.NS`) — Mahindra & Mahindra Ltd (Utility Vehicles & Farm Equipment)
- `BAJAJ-AUTO` (`BAJAJ-AUTO.NS`) — Bajaj Auto Ltd (2 & 3 Wheelers)
- `EICHERMOT` (`EICHERMOT.NS`) — Eicher Motors Ltd (Royal Enfield Motorcycles)
- `HEROMOTOCO` (`HEROMOTOCO.NS`) — Hero MotoCorp Ltd (Two Wheelers)
- `ASHOKLEY` (`ASHOKLEY.NS`) — Ashok Leyland Ltd (Commercial Vehicles)
- `BHARATFORG` (`BHARATFORG.NS`) — Bharat Forge Ltd (Auto Forgings)

---

## 5. Synchronization & Idempotency Guarantee

The catalog synchronization in `HistoricalIngestionService.sync_universe_instruments` enforces idempotent database transactions:
- Instruments matching `(symbol, exchange_code)` have metadata updated while preserving `instrument.id` and all existing candle linkages.
- New instruments are inserted with `is_active=True` and `listing_status="ACTIVE"`.
- Tested and verified by `test_universe_synchronization_idempotency` in `test_mission11_market_data.py`.
