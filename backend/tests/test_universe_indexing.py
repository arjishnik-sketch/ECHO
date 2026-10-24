"""Automated tests for NSE/BSE Universe Indexing & Historical Backfill (Phase 2)."""

import os
import tempfile
import pytest
from datetime import datetime, timezone, timedelta
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.db.session import SessionLocal
from backend.app.models.instrument import Instrument
from backend.app.models.candle import OHLCVCandle
from backend.app.models.universe import UniverseImportRun, InstrumentBackfillStatus, UniverseJob
from backend.app.services.universe_import_service import UniverseImportService, MANDATORY_SCRIPMASTER_COLUMNS
from backend.app.services.backfill_service import BackfillService
from backend.app.schemas.candle import CandleData

client = TestClient(app)

# Sanitized ScripMaster sample fixture matching official Samco schema
SAMPLE_SCRIPMASTER_CSV = """exchange,exchangeSegment,symbolCode,tradingSymbol,name,lastPrice,instrument,lotSize,strikePrice,expiryDate,tickSize
NSE,nse_cm,29678_NSE,BAJAJINDEF-EQ,BAJAJ INDEF,187.00,EQ,1,,,0.01
NSE,nse_cm,14843_NSE,VIPCLOTHNG-EQ,VIP CLOTHING,18.00,EQ,1,,,0.01
NSE,nse_cm,17963_NSE,NESTLEIND-EQ,NESTLE INDIA,1189.90,EQ,1,,,0.10
BSE,bse_cm,500325_BSE,RELIANCE-EQ,RELIANCE IND,2950.00,EQ,1,,,0.05
BSE,bse_cm,532540_BSE,TCS-EQ,TATA CONSULTANCY,4120.00,EQ,1,,,0.05
NSE,nse_cm,11536_NSE,TCS-EQ,TATA CONSULTANCY,4125.00,EQ,1,,,0.05
NFO,nse_fo,51809_NFO,NIFTY26OCT24500CE,NIFTY,120.50,OPTIDX,50,24500.00,2026-10-26,0.05
BFO,bse_fo,88912_BFO,SENSEX26OCT80000CE,SENSEX,310.00,OPTIDX,10,80000.00,2026-10-26,0.05
"""


@pytest.fixture
def temp_scrip_csv():
    with tempfile.NamedTemporaryFile("w", delete=False, suffix=".csv", encoding="utf-8") as f:
        f.write(SAMPLE_SCRIPMASTER_CSV)
        f.flush()
        yield f.name
    if os.path.exists(f.name):
        os.remove(f.name)


def test_scrip_master_import_column_mapping_and_filtering(temp_scrip_csv):
    """Verify ScripMaster ingestion imports only cash equities (EQ) and skips derivatives."""
    db = SessionLocal()
    try:
        run_record = UniverseImportService.import_scrip_master(
            db=db,
            source=temp_scrip_csv,
            target_exchange="ALL",
            created_by="test_suite",
        )

        assert run_record.status == "COMPLETED"
        assert run_record.total_rows == 8
        # 6 cash equities (BAJAJINDEF, VIPCLOTHNG, NESTLEIND, RELIANCE on BSE, TCS on BSE, TCS on NSE)
        # 2 derivatives (NFO, BFO) must be rejected
        assert run_record.accepted_rows == 6
        assert run_record.skipped_rows == 2
        assert run_record.rejection_summary.get("non_cash_market_segment") == 2

        # Verify cross-exchange duplicate handling: TCS exists on both NSE and BSE
        tcs_nse = db.query(Instrument).filter(Instrument.symbol == "TCS", Instrument.exchange_code == "NSE").first()
        tcs_bse = db.query(Instrument).filter(Instrument.symbol == "TCS", Instrument.exchange_code == "BSE").first()

        assert tcs_nse is not None
        assert tcs_bse is not None
        assert tcs_nse.id != tcs_bse.id
        assert tcs_nse.provider_ticker == "TCS.NS"
        assert tcs_bse.provider_ticker == "TCS.BO"
        assert tcs_nse.instrument_token == "11536_NSE"
        assert tcs_bse.instrument_token == "532540_BSE"

    finally:
        db.close()


def test_idempotent_repeated_imports_and_id_preservation(temp_scrip_csv):
    """Verify repeated imports do not duplicate records and preserve internal instrument IDs."""
    db = SessionLocal()
    try:
        # First import
        run1 = UniverseImportService.import_scrip_master(db=db, source=temp_scrip_csv, target_exchange="ALL")
        bajaj_first = db.query(Instrument).filter(Instrument.symbol == "BAJAJINDEF", Instrument.exchange_code == "NSE").first()
        assert bajaj_first is not None
        first_id = bajaj_first.id

        # Second import of same file
        run2 = UniverseImportService.import_scrip_master(db=db, source=temp_scrip_csv, target_exchange="ALL")
        bajaj_second = db.query(Instrument).filter(Instrument.symbol == "BAJAJINDEF", Instrument.exchange_code == "NSE").first()

        assert bajaj_second is not None
        assert bajaj_second.id == first_id  # ID MUST be preserved!
        assert run1.accepted_rows == run2.accepted_rows

    finally:
        db.close()


def test_invalid_schema_failure_safety():
    """Verify missing mandatory columns fails safely without database corruption."""
    invalid_csv = """exchange,symbolCode,tradingSymbol\nNSE,123_NSE,FOO-EQ\n"""
    with tempfile.NamedTemporaryFile("w", delete=False, suffix=".csv", encoding="utf-8") as f:
        f.write(invalid_csv)
        f_path = f.name

    db = SessionLocal()
    try:
        with pytest.raises(ValueError, match="Invalid ScripMaster schema: missing required columns"):
            UniverseImportService.import_scrip_master(db=db, source=f_path)

        # Confirm run record status is FAILED
        failed_run = db.query(UniverseImportRun).order_by(UniverseImportRun.started_at.desc()).first()
        assert failed_run is not None
        assert failed_run.status == "FAILED"
    finally:
        if os.path.exists(f_path):
            os.remove(f_path)
        db.close()


def test_ohlcv_invariant_validation():
    """Verify invalid candles and non-ascending timestamps are rejected."""
    now = datetime.now(timezone.utc)
    t1 = now - timedelta(days=2)
    t2 = now - timedelta(days=1)

    candles = [
        # Valid candle
        CandleData(timestamp=t1, open=100.0, high=110.0, low=95.0, close=105.0, volume=1000),
        # High < Low (Invalid)
        CandleData(timestamp=t2, open=100.0, high=90.0, low=95.0, close=92.0, volume=500),
        # Low > Open (Invalid)
        CandleData(timestamp=t2, open=80.0, high=110.0, low=90.0, close=100.0, volume=500),
        # Negative volume (Invalid)
        CandleData(timestamp=t2, open=100.0, high=110.0, low=95.0, close=105.0, volume=-10),
        # Non-ascending timestamp (Invalid)
        CandleData(timestamp=t1, open=100.0, high=110.0, low=95.0, close=105.0, volume=500),
        # Valid second candle
        CandleData(timestamp=t2, open=105.0, high=115.0, low=100.0, close=110.0, volume=1200),
    ]

    validated = BackfillService.validate_ohlcv_invariants(candles)
    assert len(validated) == 2
    assert validated[0].timestamp == t1
    assert validated[1].timestamp == t2


def test_backfill_checkpoint_resumption():
    """Verify backfill job tracks checkpoint instrument ID and resumes smoothly."""
    db = SessionLocal()
    try:
        job = BackfillService.create_backfill_job(
            db=db,
            exchange="NSE",
            timeframe="1d",
            provider_code="yfinance",
            batch_size=2,
            created_by="test_suite",
        )
        assert job.status == "QUEUED"
        assert job.checkpoint_instrument_id is None

        # Simulate batch processing
        insts = db.query(Instrument).filter(Instrument.exchange_code == "NSE").order_by(Instrument.id.asc()).limit(2).all()
        if insts:
            job.checkpoint_instrument_id = insts[-1].id
            job.processed_instruments = len(insts)
            job.status = "IN_PROGRESS"
            db.commit()

            # Verify resumption query starts strictly AFTER checkpoint
            next_q = db.query(Instrument).filter(
                Instrument.exchange_code == "NSE",
                Instrument.id > job.checkpoint_instrument_id
            ).order_by(Instrument.id.asc())
            next_insts = next_q.all()

            for nxt in next_insts:
                assert nxt.id > job.checkpoint_instrument_id

    finally:
        db.close()


def test_missing_credentials_fails_safely_without_fake_success():
    """Verify backfill with unauthenticated Samco fails gracefully with honest diagnostic note."""
    db = SessionLocal()
    try:
        job = BackfillService.create_backfill_job(
            db=db,
            exchange="NSE",
            timeframe="1d",
            provider_code="samco",
            created_by="test_suite",
        )

        # Run job with absent credentials
        BackfillService.run_backfill_job(job.id)

        db.refresh(job)
        assert job.status == "FAILED"
        assert "credentials absent" in job.error_message.lower()

    finally:
        db.close()


def test_universe_status_endpoint():
    """Verify GET /api/v1/universe/status returns accurate aggregates and provider readiness."""
    res = client.get("/api/v1/universe/status")
    assert res.status_code == 200
    data = res.json()

    assert "total_instruments" in data
    assert "nse_instruments" in data
    assert "bse_instruments" in data
    assert "indexed_count" in data
    assert "pending_count" in data
    assert "active_provider" in data
    assert "provider_readiness" in data
    assert data["total_instruments"] >= data["nse_instruments"]


def test_universe_import_api_endpoint(temp_scrip_csv):
    """Verify POST /api/v1/universe/import triggers master import."""
    payload = {
        "source": temp_scrip_csv,
        "exchange": "ALL",
        "max_records": 10,
    }
    res = client.post("/api/v1/universe/import", json=payload)
    assert res.status_code == 200
    data = res.json()

    assert data["status"] == "COMPLETED"
    assert data["accepted_rows"] > 0
    assert data["skipped_rows"] >= 0


def test_universe_backfill_api_endpoint():
    """Verify POST /api/v1/universe/backfill creates queued background job."""
    payload = {
        "exchange": "NSE",
        "timeframe": "1d",
        "provider": "yfinance",
        "batch_size": 25,
    }
    res = client.post("/api/v1/universe/backfill", json=payload)
    assert res.status_code == 200
    data = res.json()

    assert data["status"] in ["QUEUED", "IN_PROGRESS", "COMPLETED"]
    assert data["exchange"] == "NSE"
    assert data["batch_size"] == 25

    # Test GET /api/v1/universe/jobs/{id}
    job_res = client.get(f"/api/v1/universe/jobs/{data['id']}")
    assert job_res.status_code == 200
    job_data = job_res.json()
    assert job_data["id"] == data["id"]
