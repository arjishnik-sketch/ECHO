"""Test candle retrieval, OHLCV schema validation, and duplicate detection."""

from datetime import datetime, timezone
import pytest
from backend.app.schemas.candle import CandleData
from backend.app.services.candle_service import upsert_candles, get_cached_candles
from backend.app.models.candle import OHLCVCandle
from backend.app.db.session import SessionLocal


def test_get_instrument_candles_real_data(client):
    """Integration test verifying real candle retrieval via API."""
    list_res = client.get("/api/v1/instruments?query=RELIANCE")
    assert list_res.status_code == 200
    items = list_res.json()["items"]
    assert len(items) > 0
    reliance_id = items[0]["id"]

    res = client.get(f"/api/v1/instruments/{reliance_id}/candles?limit=10")
    assert res.status_code == 200
    data = res.json()
    assert "metadata" in data
    assert "candles" in data
    assert data["metadata"]["is_live_feed"] is False
    assert "delayed" in data["metadata"]["data_freshness"].lower()

    candles = data["candles"]
    assert len(candles) > 0
    first = candles[0]
    assert "open" in first
    assert "high" in first
    assert "low" in first
    assert "close" in first
    assert "volume" in first
    assert "timestamp" in first
    assert first["high"] >= first["low"]


def test_synthetic_fixture_candle_duplicate_detection():
    """Verify candle uniqueness by (instrument_id, timeframe, timestamp) using explicit synthetic fixture.
    
    [SYNTHETIC FIXTURE FOR TEST VERIFICATION ONLY]
    """
    with SessionLocal() as db:
        test_ts = datetime(2025, 1, 1, 9, 15, tzinfo=timezone.utc)
        test_instrument_id = 1
        timeframe = "1d"

        # Explicitly synthetic fixture candle 1
        synthetic_candle_initial = CandleData(
            timestamp=test_ts,
            open=100.0,
            high=105.0,
            low=99.0,
            close=104.0,
            volume=50000,
            adjusted_close=104.0,
        )

        # Insert first time
        upsert_candles(db, test_instrument_id, timeframe, [synthetic_candle_initial])

        # Verify exactly one record exists for this timestamp
        candles_1 = db.query(OHLCVCandle).filter(
            OHLCVCandle.instrument_id == test_instrument_id,
            OHLCVCandle.timeframe == timeframe,
            OHLCVCandle.timestamp == test_ts,
        ).all()
        assert len(candles_1) == 1
        assert float(candles_1[0].close) == 104.0

        # Duplicate insertion attempt with updated close price
        synthetic_candle_duplicate = CandleData(
            timestamp=test_ts,
            open=100.0,
            high=106.0,
            low=99.0,
            close=105.5,
            volume=55000,
            adjusted_close=105.5,
        )
        upsert_candles(db, test_instrument_id, timeframe, [synthetic_candle_duplicate])

        # Verify no duplicate was created and record was cleanly updated
        candles_2 = db.query(OHLCVCandle).filter(
            OHLCVCandle.instrument_id == test_instrument_id,
            OHLCVCandle.timeframe == timeframe,
            OHLCVCandle.timestamp == test_ts,
        ).all()
        assert len(candles_2) == 1
        assert float(candles_2[0].close) == 105.5
        assert float(candles_2[0].high) == 106.0

        # Cleanup synthetic test record
        db.query(OHLCVCandle).filter(
            OHLCVCandle.instrument_id == test_instrument_id,
            OHLCVCandle.timeframe == timeframe,
            OHLCVCandle.timestamp == test_ts,
        ).delete()
        db.commit()
