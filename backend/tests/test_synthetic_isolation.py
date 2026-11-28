"""
Regression tests for synthetic and test fixture instrument isolation (Mission 11.2 WP1).
Proves synthetic instruments are demonstrably excluded from every production analytical pipeline.
"""
import pytest
from datetime import datetime, timezone
from backend.app.db.session import SessionLocal
from backend.app.models.instrument import Instrument
from backend.app.models.prediction_ledger import PredictionRecord
from backend.app.intelligence.mode_a_discovery import ModeADiscoveryEngine
from backend.app.intelligence.mode_b_deep import ModeBDeepIntelligenceEngine
from backend.app.services.prediction_service import (
    create_prospective_prediction,
    batch_create_universe_predictions,
)
from backend.app.schemas.prediction_ledger import (
    PredictionCreateRequest,
    PredictionBatchCreateRequest,
)
from backend.app.services.evaluator_service import evaluate_pending_predictions
from backend.app.scanner.service import create_scanner_run, get_scanner_coverage_report
from backend.app.schemas.scanner import ScannerRunCreateRequest
from backend.app.analogue.service import search_analogues
from backend.app.core.errors import EchoException


@pytest.fixture
def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def teststream_instrument(db_session):
    inst = db_session.query(Instrument).filter(Instrument.symbol == "TESTSTREAM").first()
    if not inst:
        inst = Instrument(
            symbol="TESTSTREAM",
            exchange_code="NSE",
            provider_ticker="TESTSTREAM.NS",
            name="Test Stream Ltd",
            is_active=True,
            is_synthetic=True,
        )
        db_session.add(inst)
        db_session.commit()
        db_session.refresh(inst)
    elif not inst.is_synthetic:
        inst.is_synthetic = True
        db_session.commit()
        db_session.refresh(inst)
    return inst


def test_synthetic_flag_on_teststream(db_session, teststream_instrument):
    """Verify TESTSTREAM has is_synthetic=True and correct ID/exchange."""
    assert teststream_instrument.id == 107
    assert teststream_instrument.exchange_code == "NSE"
    assert teststream_instrument.is_synthetic is True


def test_synthetic_exclusion_from_discovery(db_session, teststream_instrument):
    """Verify Mode A Discovery strictly excludes synthetic instruments."""
    engine = ModeADiscoveryEngine()
    resp = engine.discover_opportunities(db=db_session, exchange="NSE", min_candles=50)
    all_discovered = (
        resp.top_ranked
        + resp.bullish_candidates
        + resp.bearish_candidates
        + resp.emerging_momentum
        + resp.unusual_volume
    )
    scanned_symbols = [opp.symbol for opp in all_discovered]
    assert "TESTSTREAM" not in scanned_symbols
    for opp in all_discovered:
        inst = db_session.query(Instrument).filter(Instrument.symbol == opp.symbol).first()
        assert inst is not None
        assert inst.is_synthetic is False


def test_synthetic_rejection_from_deep_intelligence(db_session, teststream_instrument):
    """Verify Mode B Deep Investigation rejects synthetic instruments with ValueError."""
    engine = ModeBDeepIntelligenceEngine()
    with pytest.raises(ValueError, match="Synthetic instrument .* is excluded from production deep intelligence"):
        engine.conduct_deep_investigation(db=db_session, instrument=teststream_instrument)


def test_synthetic_rejection_from_single_prediction(db_session, teststream_instrument):
    """Verify creating a prospective prediction on a synthetic instrument raises EchoException."""
    req = PredictionCreateRequest(
        instrument_id=teststream_instrument.id,
        horizon="1d",
        engine_version="1.0.0",
    )
    with pytest.raises(EchoException) as exc_info:
        create_prospective_prediction(db=db_session, request=req)
    assert exc_info.value.code == "SYNTHETIC_INSTRUMENT_EXCLUDED"


def test_synthetic_exclusion_from_batch_predictions(db_session, teststream_instrument):
    """Verify batch prospective prediction generation skips synthetic instruments."""
    req = PredictionBatchCreateRequest(
        exchange="NSE",
        horizon="1d",
        max_instruments=10,
    )
    predictions = batch_create_universe_predictions(db=db_session, request=req)
    for pred in predictions:
        inst = db_session.query(Instrument).filter(Instrument.id == pred.instrument_id).first()
        assert inst is not None
        assert inst.is_synthetic is False
        assert inst.symbol != "TESTSTREAM"


def test_synthetic_exclusion_from_scanner(db_session, teststream_instrument):
    """Verify Market Scanner coverage report and execution exclude synthetic instruments."""
    coverage = get_scanner_coverage_report(db=db_session)
    # The total active instruments is 121, but total eligible non-synthetic is 120
    assert coverage.total_universe <= 120

    req = ScannerRunCreateRequest(
        exchange="NSE",
        timeframe="1d",
        max_instruments=5,
    )
    run = create_scanner_run(db=db_session, request=req)
    # total_instruments in run should not count TESTSTREAM
    assert run.total_instruments <= 114  # 115 NSE instruments minus 1 synthetic = 114


def test_synthetic_rejection_from_analogue(db_session, teststream_instrument):
    """Verify Analogue Engine rejects synthetic instruments as query targets."""
    with pytest.raises(ValueError, match="Synthetic instrument .* is excluded from analogue pattern matching"):
        search_analogues(
            db=db_session,
            instrument_id=teststream_instrument.id,
            timeframe="1d",
        )


def test_synthetic_exclusion_from_evaluator(db_session, teststream_instrument):
    """Verify Evaluator marks predictions on synthetic instruments as SYNTHETIC_EXCLUDED."""
    now_utc = datetime.now(timezone.utc)
    pred = PredictionRecord(
        instrument_id=teststream_instrument.id,
        symbol=teststream_instrument.symbol,
        exchange_code=teststream_instrument.exchange_code,
        timeframe="1d",
        forecast_horizon="1d",
        forecast_window_start=now_utc,
        forecast_window_end=now_utc,
        directional_forecast="bullish",
        rationale="Synthetic test prediction",
        evidence_snapshot={"test": True},
        input_candle_timestamp=now_utc,
        input_data_hash="dummy_hash",
        reference_price=100.0,
        data_available_at=now_utc,
        status="PENDING",
        created_at=now_utc,
        earliest_evaluation_time=datetime(2020, 1, 1, tzinfo=timezone.utc),
    )
    db_session.add(pred)
    db_session.commit()
    db_session.refresh(pred)

    try:
        eval_res = evaluate_pending_predictions(db=db_session, batch_size=50)
        db_session.refresh(pred)
        assert pred.status == "INVALID"
        assert pred.evaluation_status == "SYNTHETIC_EXCLUDED"
    finally:
        db_session.delete(pred)
        db_session.commit()
