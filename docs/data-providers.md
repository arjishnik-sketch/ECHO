# ECHO Intelligence — Market Data Providers & Usage Contracts

This document records the evaluation, licensing boundaries, data freshness guarantees, and technical design of data providers in ECHO Intelligence.

---

## 1. Provider Evaluation Summary

| Provider | Coverage | Permitted Usage | Data Freshness | Intraday Depth | Evaluation & Decision |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Yahoo Finance (Active)** | NSE, BSE, NASDAQ, NYSE, AMEX | **Personal research only**; non-commercial | Delayed 15m; EOD finalized | 1m, 5m, 15m, 1h (last 30-60d); 1d (decades) | **Selected for Foundation**. Broad cross-market equity coverage without requiring paid subscriptions. |
| **Polygon.io** | US Equities only | Free tier for personal; commercial paid | Delayed 15m; EOD on free tier | Free tier lacks Indian markets (NSE/BSE) and caps at 5 calls/min. | Supported via pluggable interface for US-dedicated feeds. |
| **Alpha Vantage** | US & Global Equities | Free tier 25 req/day | Delayed | Limited on free tier | Free rate limit (25 req/day) too low for historical matrix ingestion. |
| **Direct Exchange Scraping** | NSE / BSE / SEC | **Prohibited** by Exchange Terms | N/A | Variable | **Strictly Rejected**. ECHO adheres to ethical access rules and does not bypass exchange bot protections. |

---

## 2. Active Provider: Yahoo Finance (`yfinance`)

### A. Permitted Usage & Licensing Scope
- **Non-Commercial Research**: Yahoo Finance data retrieved via public endpoints is legally constrained to personal, non-commercial analytical evaluation.
- **Redistribution Prohibited**: Data must not be resold, repackaged as a commercial SaaS feed, or redistributed publicly for commercial gain.
- **Live Automated Execution Prohibited**: High-frequency algorithmic execution must utilize licensed broker APIs (e.g., Zerodha Kite Connect, Interactive Brokers, Upstox) or direct exchange feeds rather than public consumer feeds.

### B. Freshness & Latency Reporting
Global stock exchanges (National Stock Exchange of India, Bombay Stock Exchange, Nasdaq, New York Stock Exchange) mandate dissemination latency rules for non-licensed redistributors:
1. **Intraday Quotes & Candles**: Subject to a **15-minute mandatory delay**.
2. **Daily OHLCV Candles**: Finalized after market closing and end-of-day settlement cycles.
3. **API Guarantees**: All API responses explicitly carry:
   ```json
   "metadata": {
     "data_freshness": "delayed_15m",
     "is_live_feed": false,
     "freshness_explanation": "Data is delayed by at least 15 minutes for equities and indices per public exchange dissemination agreements. End-of-day candles are finalized after daily market settlement. Never treated as a live or real-time tick stream."
   }
   ```

### C. Symbol Suffix Conventions
- **NSE (India)**: Appended with `.NS` (e.g., `RELIANCE.NS`, `TCS.NS`, `INFY.NS`). Benchmark index: `^NSEI`.
- **BSE (India)**: Appended with `.BO` (e.g., `TCS.BO`). Benchmark index: `^BSESN`.
- **US Equities**: Direct ticker (e.g., `AAPL`, `MSFT`, `SPY`, `QQQ`). Benchmark: `^GSPC`.

---

## 3. Provider Architecture & Extensibility

All provider implementations implement `BaseMarketDataProvider` in `backend/app/providers/base.py`:

```python
class BaseMarketDataProvider(ABC):
    @abstractmethod
    def get_provider_info(self) -> ProviderInfo: ...
    
    @abstractmethod
    def search_instruments(self, query: str, market: Optional[str] = None) -> List[InstrumentSearchResult]: ...
    
    @abstractmethod
    def get_historical_candles(self, symbol: str, exchange: str, timeframe: str = "1d", ...) -> List[CandleData]: ...
    
    @abstractmethod
    def get_latest_quote(self, symbol: str, exchange: str) -> Optional[QuoteData]: ...
    
    @abstractmethod
    def check_health(self) -> bool: ...
```

To switch or extend providers, configure the `ECHO_DATA_PROVIDER` environment variable:
```env
ECHO_DATA_PROVIDER=yfinance
```
When an enterprise key (e.g. Polygon, FactSet, or broker API) is provisioned, a new subclass is registered in `backend/app/providers/factory.py` without modifying downstream services.
