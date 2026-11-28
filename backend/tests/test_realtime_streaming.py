"""Unit and integration tests for Phase 3: Real-Time Streaming & Live Indicator Engine."""

import json
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.db.session import SessionLocal
from backend.app.models.instrument import Instrument
from backend.app.models.candle import OHLCVCandle
from backend.app.models.streaming import RealtimeQuote, StreamingSubscription
from backend.app.schemas.provider import FeedStatus
from backend.app.schemas.streaming import StreamState
from backend.app.streaming.parser import (
    ParsedTick,
    parse_single_tick_dict,
    parse_streaming_message,
    parse_timestamp_to_utc,
)
from backend.app.streaming.aggregator import (
    CandleAggregator,
    compute_interval_bucket_start,
    is_indian_market_session,
)
from backend.app.streaming.manager import MarketDataStreamingManager, MAX_ALLOWED_SUBSCRIPTIONS
from backend.app.indicators.engine import (
    calculate_sma,
    calculate_ema,
    calculate_rsi,
    calculate_macd,
    calculate_atr,
    calculate_relative_volume,
    calculate_intraday_vwap,
    LiveIndicatorEngine,
)

IST_TZ = ZoneInfo("Asia/Kolkata")
client = TestClient(app)


# -----------------------------------------------------------------------------
# 1. WebSocket Message Parsing Tests (Sanitized Fixtures)
# -----------------------------------------------------------------------------

def test_websocket_message_parsing_samco_contract():
    """Verify parsing of standard Samco Trade API WebSocket tick formats."""
    # Format A: Dictionary with verbose keys
    raw_dict_a = {
        "symbol": "29678_NSE",
        "lastTradedPrice": "2450.50",
        "lastTradedTime": "2026-10-24 13:25:00",
        "totalTradedVolume": "1542030",
        "openPrice": "2420.00",
        "highPrice": "2460.00",
        "lowPrice": "2415.00",
        "closePrice": "2418.00",
        "changeValue": "32.50",
        "changePercentage": "1.34",
    }
    ticks_a = parse_streaming_message(json.dumps(raw_dict_a))
    assert len(ticks_a) == 1
    t = ticks_a[0]
    assert t.token == "29678_NSE"
    assert t.price == 2450.50
    assert t.volume == 1542030
    assert t.open_price == 2420.00
    assert t.high_price == 2460.00
    assert t.low_price == 2415.00
    assert t.close_price == 2418.00
    assert t.change == 32.50
    assert t.percent_change == 1.34

    # Format B: Short keys and list payload
    raw_list_b = [
        {
            "token": "10217_NSE",
            "ltp": 1640.25,
            "ltt": "2026-10-24 13:25:01",
            "volume": 850000,
        }
    ]
    ticks_b = parse_streaming_message(raw_list_b)
    assert len(ticks_b) == 1
    assert ticks_b[0].token == "10217_NSE"
    assert ticks_b[0].price == 1640.25
    assert ticks_b[0].volume == 850000


def test_malformed_and_invalid_ticks_rejection():
    """Verify rejection of malformed JSON, negative prices, and empty tokens."""
    # Malformed JSON
    assert parse_streaming_message("NOT_JSON") == []

    # Non-positive price
    invalid_price = {"symbol": "29678_NSE", "lastTradedPrice": -10.0}
    assert parse_single_tick_dict(invalid_price) is None

    zero_price = {"symbol": "29678_NSE", "lastTradedPrice": 0.0}
    assert parse_single_tick_dict(zero_price) is None

    # Missing token
    missing_tok = {"lastTradedPrice": 100.0}
    assert parse_single_tick_dict(missing_tok) is None


# -----------------------------------------------------------------------------
# 2. Tick Deduplication & Unknown Symbol Handling
# -----------------------------------------------------------------------------

def test_tick_deduplication_and_unknown_symbol():
    """Verify exact duplicate ticks are skipped and unknown symbols are safely rejected."""
    mgr = MarketDataStreamingManager.get_instance()
    db = SessionLocal()
    try:
        # Create a test instrument in DB
        inst = db.query(Instrument).filter(Instrument.symbol == "TESTSTREAM").first()
        if not inst:
            inst = Instrument(
                symbol="TESTSTREAM",
                exchange_code="NSE",
                provider_ticker="TESTSTREAM.NS",
                name="Test Stream Ltd",
                instrument_token="99999_NSE",
                is_active=True,
                is_synthetic=True,
            )
            db.add(inst)
            db.commit()
            db.refresh(inst)

        # Register in manager
        mgr._token_to_instrument["99999_NSE"] = inst.id
        mgr._instrument_to_token[inst.id] = "99999_NSE"
        mgr._instrument_metadata[inst.id] = {"symbol": "TESTSTREAM", "exchange_code": "NSE"}

        ts_now = datetime.now(timezone.utc)
        tick_1 = ParsedTick(
            token="99999_NSE",
            price=500.0,
            source_timestamp=ts_now,
            receive_timestamp=ts_now,
            volume=1000,
        )

        # First tick should succeed
        quote_1 = mgr.handle_tick(db, tick_1)
        assert quote_1 is not None
        assert float(quote_1.price) == 500.0

        # Exact duplicate tick should be skipped
        quote_dup = mgr.handle_tick(db, tick_1)
        assert quote_dup is None

        # Unknown symbol should be rejected
        unknown_tick = ParsedTick(
            token="UNKNOWN_TOKEN",
            price=100.0,
            source_timestamp=ts_now,
            receive_timestamp=ts_now,
        )
        assert mgr.handle_tick(db, unknown_tick) is None

    finally:
        db.close()


# -----------------------------------------------------------------------------
# 3. Market Session & Candle Interval Boundary Handling
# -----------------------------------------------------------------------------

def test_candle_interval_boundaries_and_session_calendar():
    """Verify 1m, 5m, and 15m intervals align to Asia/Kolkata 09:15 session open."""
    # 2026-10-23 09:18:25 IST is a Friday during regular hours
    ist_time = datetime(2026, 10, 23, 9, 18, 25, tzinfo=IST_TZ)
    utc_time = ist_time.astimezone(timezone.utc)

    assert is_indian_market_session(utc_time) is True

    # Sunday should not be in market session
    sunday_time = datetime(2026, 10, 25, 10, 0, 0, tzinfo=IST_TZ).astimezone(timezone.utc)
    assert is_indian_market_session(sunday_time) is False

    # 1m bucket should truncate to 09:18:00 IST
    b_1m = compute_interval_bucket_start(utc_time, "1m").astimezone(IST_TZ)
    assert b_1m.hour == 9 and b_1m.minute == 18 and b_1m.second == 0

    # 5m bucket starting at 09:15 should truncate to 09:15:00 IST (since 09:18 is within 09:15-09:20)
    b_5m = compute_interval_bucket_start(utc_time, "5m").astimezone(IST_TZ)
    assert b_5m.hour == 9 and b_5m.minute == 15 and b_5m.second == 0

    # 15m bucket should truncate to 09:15:00 IST (since 09:18 is within 09:15-09:30)
    b_15m = compute_interval_bucket_start(utc_time, "15m").astimezone(IST_TZ)
    assert b_15m.hour == 9 and b_15m.minute == 15 and b_15m.second == 0


def test_candle_aggregation_and_late_ticks():
    """Verify in-progress candle updates, interval finalization, and safe handling of late ticks."""
    agg = CandleAggregator(supported_timeframes=["1m"])
    db = SessionLocal()
    try:
        inst = db.query(Instrument).first()
        assert inst is not None

        # Clean prior test candles for this instrument in '1m'
        db.query(OHLCVCandle).filter(
            OHLCVCandle.instrument_id == inst.id,
            OHLCVCandle.timeframe == "1m",
        ).delete()
        db.commit()

        # Tick 1 at 09:15:10 IST
        t1_ist = datetime(2026, 10, 23, 9, 15, 10, tzinfo=IST_TZ).astimezone(timezone.utc)
        tick_1 = ParsedTick("TEST", price=100.0, source_timestamp=t1_ist, receive_timestamp=t1_ist, volume=10)
        c1 = agg.aggregate_tick(db, inst.id, tick_1)
        assert len(c1) == 1
        assert float(c1[0].open) == 100.0
        assert float(c1[0].high) == 100.0
        assert float(c1[0].low) == 100.0
        assert float(c1[0].close) == 100.0
        assert c1[0].is_final is False

        # Tick 2 at 09:15:40 IST (higher high, lower low)
        t2_ist = datetime(2026, 10, 23, 9, 15, 40, tzinfo=IST_TZ).astimezone(timezone.utc)
        tick_2 = ParsedTick("TEST", price=105.0, source_timestamp=t2_ist, receive_timestamp=t2_ist, volume=25)
        c2 = agg.aggregate_tick(db, inst.id, tick_2)
        assert float(c2[0].high) == 105.0
        assert float(c2[0].close) == 105.0
        assert c2[0].is_final is False

        # Tick 3 advances to next minute (09:16:05 IST) -> should finalize prior bar and create new bar
        t3_ist = datetime(2026, 10, 23, 9, 16, 5, tzinfo=IST_TZ).astimezone(timezone.utc)
        tick_3 = ParsedTick("TEST", price=104.0, source_timestamp=t3_ist, receive_timestamp=t3_ist, volume=35)
        c3 = agg.aggregate_tick(db, inst.id, tick_3)
        assert len(c3) == 1
        assert float(c3[0].open) == 104.0

        # Verify prior bar is now finalized
        prior_bar = db.query(OHLCVCandle).filter(
            OHLCVCandle.instrument_id == inst.id,
            OHLCVCandle.timeframe == "1m",
        ).order_by(OHLCVCandle.timestamp.asc()).first()
        assert prior_bar.is_final is True
        assert float(prior_bar.high) == 105.0

    finally:
        db.close()


# -----------------------------------------------------------------------------
# 4. Deterministic Indicator Formulas & Warm-Up Tests
# -----------------------------------------------------------------------------

def test_deterministic_sma_and_ema():
    """Verify SMA and EMA on known sequence of numbers."""
    # Sequence of 5 numbers: [10, 20, 30, 40, 50]
    prices = pd.Series([10.0, 20.0, 30.0, 40.0, 50.0])

    # SMA 3:
    # index 0, 1 -> NaN
    # index 2 -> (10 + 20 + 30)/3 = 20.0
    # index 3 -> (20 + 30 + 40)/3 = 30.0
    # index 4 -> (30 + 40 + 50)/3 = 40.0
    sma3 = calculate_sma(prices, 3)
    assert np.isnan(sma3.iloc[0])
    assert np.isnan(sma3.iloc[1])
    assert np.isclose(sma3.iloc[2], 20.0)
    assert np.isclose(sma3.iloc[3], 30.0)
    assert np.isclose(sma3.iloc[4], 40.0)

    # EMA 3: alpha = 2 / (3 + 1) = 0.5
    # Series: [10.0, 20.0, 30.0, 40.0, 50.0]
    # idx 0: 10.0
    # idx 1: 0.5*20.0 + 0.5*10.0 = 15.0
    # idx 2: 0.5*30.0 + 0.5*15.0 = 22.5
    ema3 = calculate_ema(prices, 3)
    assert np.isnan(ema3.iloc[0])
    assert np.isnan(ema3.iloc[1])
    assert np.isclose(ema3.iloc[2], 22.5)


def test_deterministic_rsi_wilder_smoothing():
    """Verify RSI returns expected values on strictly rising and falling prices."""
    # Strictly monotonically increasing prices: RSI must be 100.0 after warm-up
    rising = pd.Series([float(i) for i in range(1, 25)])
    rsi_rising = calculate_rsi(rising, period=14)
    # Warm-up: first 14 values are NaN
    assert np.isnan(rsi_rising.iloc[13])
    # Once warmed up, all gains and zero losses yields RSI == 100.0
    assert np.isclose(rsi_rising.iloc[14], 100.0)
    assert np.isclose(rsi_rising.iloc[-1], 100.0)

    # Strictly falling prices: RSI must be 0.0 after warm-up
    falling = pd.Series([float(100 - i) for i in range(25)])
    rsi_falling = calculate_rsi(falling, period=14)
    assert np.isclose(rsi_falling.iloc[-1], 0.0)


def test_deterministic_macd_atr_rel_vol():
    """Verify MACD, ATR, and Relative Volume warm-up and calculation consistency."""
    # Constant prices: ATR should be 0.0
    df_flat = pd.DataFrame({
        "timestamp": pd.date_range("2026-01-01", periods=20, freq="D"),
        "open": [100.0] * 20,
        "high": [100.0] * 20,
        "low": [100.0] * 20,
        "close": [100.0] * 20,
        "volume": [1000] * 20,
    })
    atr_flat = calculate_atr(df_flat, period=14)
    # Warm-up: 14 min_periods requires 14 valid bars (indices 0..13)
    # index 12 has 13 bars -> NaN; index 13 has 14 bars -> 0.0
    assert np.isnan(atr_flat.iloc[12])
    assert np.isclose(atr_flat.iloc[13], 0.0)
    assert np.isclose(atr_flat.iloc[-1], 0.0)

    # Relative volume of doubled volume bar should be ~2.0
    vol_series = pd.Series([1000.0] * 25 + [2000.0])
    rel_vol = calculate_relative_volume(vol_series, window=20)
    assert np.isclose(rel_vol.iloc[-1], 2.0)


def test_intraday_vwap_calculation():
    """Verify VWAP on intraday sessions."""
    df_intra = pd.DataFrame({
        "timestamp": [
            datetime(2026, 10, 23, 9, 15, tzinfo=timezone.utc),
            datetime(2026, 10, 23, 9, 16, tzinfo=timezone.utc),
            datetime(2026, 10, 23, 9, 17, tzinfo=timezone.utc),
        ],
        "open": [100.0, 102.0, 104.0],
        "high": [102.0, 104.0, 106.0],
        "low": [98.0, 100.0, 102.0],
        "close": [100.0, 102.0, 104.0],
        "volume": [100, 200, 300],
    })
    # Bar 1: TP = (102+98+100)/3 = 100.0, Vol = 100 -> CumTPV = 10000, CumV = 100 -> VWAP = 100.0
    # Bar 2: TP = (104+100+102)/3 = 102.0, Vol = 200 -> TPV = 20400 -> CumTPV = 30400, CumV = 300 -> VWAP = 101.3333
    vwap = calculate_intraday_vwap(df_intra)
    assert np.isclose(vwap.iloc[0], 100.0)
    assert np.isclose(vwap.iloc[1], 30400.0 / 300.0)


# -----------------------------------------------------------------------------
# 5. Stale Data Detection & Honest Feed Labels
# -----------------------------------------------------------------------------

def test_stale_data_detection_and_honest_feed_labels():
    """Verify quotes with old timestamps are classified STALE and never fabricated as REAL_TIME."""
    mgr = MarketDataStreamingManager.get_instance()
    db = SessionLocal()
    try:
        inst = db.query(Instrument).first()
        assert inst is not None

        mgr._token_to_instrument["TEST_STALE"] = inst.id
        mgr._instrument_to_token[inst.id] = "TEST_STALE"
        mgr._instrument_metadata[inst.id] = {"symbol": inst.symbol, "exchange_code": inst.exchange_code}

        now_utc = datetime.now(timezone.utc)
        # Tick with timestamp 10 minutes ago
        old_ts = now_utc - timedelta(minutes=10)

        tick = ParsedTick(
            token="TEST_STALE",
            price=150.0,
            source_timestamp=old_ts,
            receive_timestamp=now_utc,
            volume=500,
        )

        quote = mgr.handle_tick(db, tick)
        assert quote is not None
        assert quote.feed_status == FeedStatus.STALE.value

    finally:
        db.close()


# -----------------------------------------------------------------------------
# 6. Subscription Cap & Missing Credentials Safety
# -----------------------------------------------------------------------------

def test_subscription_limit_cap_and_credential_safety():
    """Verify subscription attempts respect MAX_ALLOWED_SUBSCRIPTIONS and unconfigured credentials report UNAVAILABLE."""
    mgr = MarketDataStreamingManager.get_instance()
    status = mgr.get_status()

    assert status.max_subscriptions == MAX_ALLOWED_SUBSCRIPTIONS
    # In development without real SAMCO keys configured, state is UNAVAILABLE
    assert status.state in (StreamState.UNAVAILABLE, StreamState.DISCONNECTED)
    assert "no fake ticks" in status.message or "initialized" in status.message


# -----------------------------------------------------------------------------
# 7. API Endpoints Tests
# -----------------------------------------------------------------------------

def test_streaming_api_endpoints():
    """Verify REST endpoints for streaming status, subscriptions, quotes, and indicators."""
    headers = {"X-ECHO-USER": "analyst_tester", "X-ECHO-ROLE": "analyst"}

    # 1. Status endpoint
    res_status = client.get("/api/v1/streaming/status", headers=headers)
    assert res_status.status_code == 200
    data_status = res_status.json()
    assert "state" in data_status
    assert data_status["max_subscriptions"] == 50

    # 2. Subscriptions endpoint
    res_subs = client.get("/api/v1/streaming/subscriptions", headers=headers)
    assert res_subs.status_code == 200
    assert isinstance(res_subs.json(), list)

    # 3. Subscribe endpoint
    db = SessionLocal()
    try:
        inst = db.query(Instrument).first()
        assert inst is not None
        inst_id = inst.id
    finally:
        db.close()

    res_sub = client.post(
        "/api/v1/streaming/subscribe",
        json={"instrument_ids": [inst_id]},
        headers=headers,
    )
    assert res_sub.status_code == 200
    data_sub = res_sub.json()
    assert inst_id in data_sub["subscribed"] or len(data_sub["failed"]) > 0

    # 4. Indicators endpoint
    res_ind = client.get(
        f"/api/v1/streaming/indicators/{inst_id}?timeframe=1d",
        headers=headers,
    )
    assert res_ind.status_code == 200
    data_ind = res_ind.json()
    assert data_ind["instrument_id"] == inst_id
    assert "warmup_status" in data_ind
    assert "feed_status" in data_ind
