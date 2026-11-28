"""Regression tests for Timezone Integrity and Historical Coverage Separation (Mission 12.1)."""

import pytest
from sqlalchemy import func

from backend.app.db.session import SessionLocal
from backend.app.models.candle import OHLCVCandle
from backend.app.models.instrument import Instrument


def test_us_instruments_timezone_enforcement():
    """Verify NASDAQ and NYSE candles are strictly tagged with America/New_York and never Asia/Kolkata."""
    with SessionLocal() as db:
        us_candles_with_kolkata = (
            db.query(func.count(OHLCVCandle.id))
            .join(Instrument, Instrument.id == OHLCVCandle.instrument_id)
            .filter(Instrument.exchange_code.in_(["NASDAQ", "NYSE"]))
            .filter(OHLCVCandle.exchange_timezone == "Asia/Kolkata")
            .scalar()
        )
        assert us_candles_with_kolkata == 0, "No US instruments should have Asia/Kolkata timezone!"

        us_candles_with_ny = (
            db.query(func.count(OHLCVCandle.id))
            .join(Instrument, Instrument.id == OHLCVCandle.instrument_id)
            .filter(Instrument.exchange_code.in_(["NASDAQ", "NYSE"]))
            .filter(OHLCVCandle.exchange_timezone == "America/New_York")
            .scalar()
        )
        assert us_candles_with_ny > 0, "US instruments must have America/New_York timezone"


def test_indian_instruments_timezone_enforcement():
    """Verify NSE and BSE candles are strictly tagged with Asia/Kolkata."""
    with SessionLocal() as db:
        indian_candles_with_ny = (
            db.query(func.count(OHLCVCandle.id))
            .join(Instrument, Instrument.id == OHLCVCandle.instrument_id)
            .filter(Instrument.exchange_code.in_(["NSE", "BSE"]))
            .filter(OHLCVCandle.exchange_timezone == "America/New_York")
            .scalar()
        )
        assert indian_candles_with_ny == 0, "No Indian instruments should have America/New_York timezone!"

        indian_candles = (
            db.query(func.count(OHLCVCandle.id))
            .join(Instrument, Instrument.id == OHLCVCandle.instrument_id)
            .filter(Instrument.exchange_code.in_(["NSE", "BSE"]))
            .filter(OHLCVCandle.exchange_timezone == "Asia/Kolkata")
            .scalar()
        )
        assert indian_candles >= 89000, f"Expected >= 89,000 Indian candles with Asia/Kolkata, got {indian_candles}"


def test_synthetic_instrument_quarantine_coverage():
    """Verify synthetic instrument TESTSTREAM (ID 107) has is_synthetic=True."""
    with SessionLocal() as db:
        test_inst = db.query(Instrument).filter(Instrument.id == 107).first()
        assert test_inst is not None
        assert test_inst.symbol == "TESTSTREAM"
        assert test_inst.is_synthetic is True
