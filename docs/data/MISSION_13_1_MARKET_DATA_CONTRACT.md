# ECHO INTELLIGENCE — MISSION 13.1 MARKET DATA CONTRACT
## Normalized Cross-Market Data Exchange Specification & Provenance Standards

**Specification Version:** 1.0.0  
**Effective Date:** 2026-11-29  
**Repository:** `D:\AI\Projects\ECHO`  
**Classification:** Financial Data Engineering Standard — Production Truthfulness

---

### 1. Architectural Principles

1. **Zero Silent Substitution:** A missing value or unavailable feed must never be defaulted to `0.0` or `0`. Zero is a legitimate price or volume figure. Missing fields must be represented as `null`, `None`, or an explicit `UNAVAILABLE` state.
2. **Explicit Four-Point Timestamps:** Every financial data point must strictly distinguish between:
   - **Exchange Event Timestamp ($t_{exchange}$):** The moment the trade or bar closure occurred on the exchange trading floor/matching engine.
   - **Candle Period Timestamp ($t_{period}$):** The standardized opening timestamp of the OHLCV interval in UTC.
   - **Provider Response Timestamp ($t_{provider}$):** The timestamp when the external data provider returned or stamped the response.
   - **Local Ingestion/Retrieval Timestamp ($t_{local}$):** The exact UTC moment ECHO backend received, validated, and normalized the payload.
3. **Strict Timezone Normalization:** All internal database records, cache keys, API payloads, and analytical models operate exclusively in **UTC (`timezone.utc`)**. Display conversions to local market timezones (e.g. `Asia/Kolkata` for NSE/BSE, `America/New_York` for NASDAQ/NYSE) occur strictly at the presentation layer.
4. **Data Freshness & Delay Taxonomy:** Feeds must declare one of seven explicit operational states:
   - `LIVE`: Verified real-time tick stream or sub-second broker quote feed (e.g. Samco WebSocket with authenticated active session).
   - `DELAYED`: Standard delayed exchange dissemination (e.g. 15-minute delayed quotes from Yahoo Finance).
   - `END_OF_DAY`: Finalized settlement price or EOD candle published following exchange market close.
   - `STALE`: Previously valid data where no updates have been received past the maximum allowable threshold for the session.
   - `MARKET_CLOSED`: Exchange is currently outside regular trading hours; last close remains valid historical reference.
   - `UNAVAILABLE`: Upstream provider is reachable, but the specific instrument is not quoted or unsupported.
   - `PROVIDER_ERROR`: Upstream provider returned an error (e.g. HTTP 401, 429, 500, or network timeout).

---

### 2. Normalized Market Quote Contract

```typescript
export interface NormalizedMarketQuote {
  // 1. Instrument Identification
  instrument_id?: number;          // ECHO internal instrument ID if registered in database
  symbol: string;                  // Canonical ticker symbol (e.g. "RELIANCE", "AAPL", "^NSEI")
  exchange_code: string;           // Exchange identifier ("NSE", "BSE", "NASDAQ", "NYSE")
  currency: string;                // ISO 4217 Currency Code ("INR", "USD", "EUR")

  // 2. Pricing & Market Metrics
  last_price: number | null;       // Last traded price (null if unquoted; never 0 if missing)
  previous_close: number | null;   // Official prior session closing price
  change: number | null;           // Absolute net price movement (last_price - previous_close)
  percent_change: number | null;   // Percentage change ((change / previous_close) * 100)
  open_price?: number | null;      // Current session open
  high_price?: number | null;      // Current session high
  low_price?: number | null;       // Current session low
  volume?: number | null;          // Cumulative session trading volume

  // 3. Provenance & Four-Point Timestamps
  provider: string;                // Authoritative source ("samco", "yfinance", "twelve_data", "bhavcopy")
  exchange_timestamp: string | null;  // ISO 8601 UTC timestamp from source exchange
  candle_timestamp?: string | null;   // Period timestamp if derived from bar
  provider_timestamp?: string | null; // Timestamp from external provider response
  retrieval_timestamp: string;        // ISO 8601 UTC timestamp when ECHO processed the record

  // 4. Session & Freshness State
  session_status: "PRE_OPEN" | "REGULAR_MARKET" | "POST_MARKET" | "CLOSED" | "HOLIDAY";
  feed_status: "LIVE" | "DELAYED" | "END_OF_DAY" | "STALE" | "MARKET_CLOSED" | "UNAVAILABLE" | "PROVIDER_ERROR";
  delay_minutes: number;           // Minutes of exchange dissemination delay (0 for LIVE)
  data_quality: "VERIFIED" | "SUSPECT" | "UNCHECKED";
  status_explanation?: string;     // Transparent rationale for delayed, stale, or unavailable status
}
```

---

### 3. Normalized OHLCV Candlestick Contract

```typescript
export interface NormalizedCandleRecord {
  // 1. Period Identification
  timestamp: string;               // Period start in ISO 8601 UTC format (e.g. "2026-11-28T03:45:00Z")
  interval: "1m" | "5m" | "15m" | "30m" | "1h" | "1d" | "1wk" | "1mo";

  // 2. OHLCV Bar Prices
  open: number;                    // Opening transaction price of interval
  high: number;                    // Highest transaction price of interval
  low: number;                     // Lowest transaction price of interval
  close: number;                   // Closing transaction price of interval
  volume: number;                  // Number of units/shares traded in interval (integer >= 0)
  adjusted_close?: number | null;  // Close adjusted for splits, dividends, rights issues

  // 3. Instrument & Source Metadata
  instrument_id?: number;          // ECHO database instrument ID
  symbol: string;                  // Ticker symbol
  exchange: string;                // Exchange code
  currency: string;                // Currency code
  provider: string;                // Ingestion provider
  adjustment_methodology: "RAW_UNADJUSTED" | "SPLIT_ADJUSTED" | "DIVIDEND_SPLIT_ADJUSTED";
}
```

#### OHLC Invariant Verification Rules
Every normalized candlestick record MUST pass the following mathematical integrity checks before insertion into database or delivery to analytical pipelines:
$$\text{High} \ge \text{Open}$$
$$\text{High} \ge \text{Close}$$
$$\text{Low} \le \text{Open}$$
$$\text{Low} \le \text{Close}$$
$$\text{High} \ge \text{Low}$$
$$\text{Open} > 0, \quad \text{High} > 0, \quad \text{Low} > 0, \quad \text{Close} > 0$$
$$\text{Volume} \ge 0$$

---

### 4. Implementation Validation Matrix

| Field Name | Type | Nullable? | Validation Constraint | Fallback Behaviour |
|:---|:---|:---|:---|:---|
| `symbol` | String | NO | Uppercase alphanumeric + `.`, `^`, `-` | Reject record if empty |
| `exchange_code` | String | NO | Enum: `NSE`, `BSE`, `NASDAQ`, `NYSE`, `AMEX` | Reject record if invalid |
| `last_price` | Float | YES | Must be $> 0$ if present | Display `Unavailable` |
| `previous_close` | Float | YES | Must be $> 0$ if present | Set `change` and `%` to `null` |
| `volume` | Integer | YES | Must be $\ge 0$ | Display `—` |
| `retrieval_timestamp`| DateTime | NO | Valid UTC ISO 8601 within 60s of current clock | Set to `datetime.now(timezone.utc)` |
| `feed_status` | Enum | NO | Must match defined 7-state taxonomy | Default to `UNAVAILABLE` |
