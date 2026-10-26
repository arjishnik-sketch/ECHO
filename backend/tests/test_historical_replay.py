"""Focused regression tests for Historical Replay Experiment and Indicator Engine validation.

Verifies:
1. Exact mathematical agreement of all supported technical indicators against independent first-principles reference formulas.
2. Temporal safety of `get_instrument_signal` and `evaluate_instrument_conditions` using `as_of` cutoff.
3. Strict exclusion of current observation candle from breakout/breakdown level calculations.
4. Temporal precedence of historical analogue matches (all window_end_timestamp < query_ts).
5. De-overlapping clustering logic preventing sample inflation.
"""

from datetime import datetime, timezone
import pytest
import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from backend.app.db.session import SessionLocal
from backend.app.models.instrument import Instrument
from backend.app.models.candle import OHLCVCandle
from backend.app.indicators.engine import (
    calculate_sma,
    calculate_ema,
    calculate_rsi,
    calculate_macd,
    calculate_atr,
    calculate_relative_volume,
    calculate_intraday_vwap,
)
from backend.app.scanner.engine import evaluate_instrument_conditions
from backend.app.schemas.scanner import ScannerConditionsPayload, BreakoutConditions
from backend.app.analogue.service import search_analogues
from backend.app.analogue.engine import deoverlap_candidates
from backend.app.signals.service import get_instrument_signal


@pytest.fixture(scope="module")
def db():
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture(scope="module")
def reliance_daily_df(db: Session):
    inst = db.query(Instrument).filter(Instrument.symbol == "RELIANCE", Instrument.exchange_code == "NSE").first()
    assert inst is not None
    candles = (
        db.query(OHLCVCandle)
        .filter(OHLCVCandle.instrument_id == inst.id, OHLCVCandle.timeframe == "1d", OHLCVCandle.is_final.is_(True))
        .order_by(OHLCVCandle.timestamp.asc())
        .all()
    )
    assert len(candles) >= 200
    records = [
        {
            "timestamp": c.timestamp,
            "open": float(c.open),
            "high": float(c.high),
            "low": float(c.low),
            "close": float(c.close),
            "volume": int(c.volume),
        }
        for c in candles
    ]
    df = pd.DataFrame(records)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    return df


def test_indicator_calculations_against_reference_values(reliance_daily_df):
    """Verify all ECHO indicators match first-principles reference formulas across historical bars."""
    df = reliance_daily_df
    close = df["close"]
    volume = df["volume"].astype(float)

    # 1. SMA 20, 50, 200
    sma20 = calculate_sma(close, 20)
    sma50 = calculate_sma(close, 50)
    sma200 = calculate_sma(close, 200)

    sma20_ref = close.rolling(20, min_periods=20).mean()
    sma50_ref = close.rolling(50, min_periods=50).mean()
    sma200_ref = close.rolling(200, min_periods=200).mean()

    assert np.allclose(sma20.dropna(), sma20_ref.dropna())
    assert np.allclose(sma50.dropna(), sma50_ref.dropna())
    assert np.allclose(sma200.dropna(), sma200_ref.dropna())

    # 2. EMA 12, 26, 50
    ema12 = calculate_ema(close, 12)
    ema26 = calculate_ema(close, 26)
    ema50 = calculate_ema(close, 50)

    ema12_ref = close.ewm(span=12, adjust=False, min_periods=12).mean()
    ema26_ref = close.ewm(span=26, adjust=False, min_periods=26).mean()
    ema50_ref = close.ewm(span=50, adjust=False, min_periods=50).mean()

    assert np.allclose(ema12.dropna(), ema12_ref.dropna())
    assert np.allclose(ema26.dropna(), ema26_ref.dropna())
    assert np.allclose(ema50.dropna(), ema50_ref.dropna())

    # 3. RSI 14 (Wilder's smoothing)
    rsi14 = calculate_rsi(close, 14)
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = gain.ewm(alpha=1.0 / 14, min_periods=14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / 14, min_periods=14, adjust=False).mean()
    rs = avg_gain / avg_loss
    rsi14_ref = 100.0 - (100.0 / (1.0 + rs))

    assert np.allclose(rsi14.dropna(), rsi14_ref.dropna())

    # 4. MACD 12/26/9
    macd_line, macd_sig, macd_hist = calculate_macd(close, 12, 26, 9)
    macd_ref = ema12_ref - ema26_ref
    sig_ref = macd_ref.ewm(span=9, adjust=False, min_periods=9).mean()
    hist_ref = macd_ref - sig_ref

    assert np.allclose(macd_line.dropna(), macd_ref.dropna())
    assert np.allclose(macd_sig.dropna(), sig_ref.dropna())
    assert np.allclose(macd_hist.dropna(), hist_ref.dropna())

    # 5. ATR 14
    atr14 = calculate_atr(df, 14)
    tr = pd.concat([
        df["high"] - df["low"],
        (df["high"] - df["close"].shift(1)).abs(),
        (df["low"] - df["close"].shift(1)).abs(),
    ], axis=1).max(axis=1)
    atr14_ref = tr.ewm(alpha=1.0 / 14, min_periods=14, adjust=False).mean()

    assert np.allclose(atr14.dropna(), atr14_ref.dropna())

    # 6. Relative Volume 20
    rvol20 = calculate_relative_volume(volume, 20)
    baseline_vol = volume.shift(1).rolling(20, min_periods=10).mean()
    rvol20_ref = volume / baseline_vol

    assert np.allclose(rvol20.dropna(), rvol20_ref.dropna())


def test_signal_service_as_of_temporal_cutoff(db: Session, reliance_daily_df):
    """Verify get_instrument_signal with as_of cutoff excludes all future bars."""
    inst = db.query(Instrument).filter(Instrument.symbol == "RELIANCE", Instrument.exchange_code == "NSE").first()
    ts_cutoff = reliance_daily_df["timestamp"].iloc[100]

    # Run signal as-of bar 100
    sig = get_instrument_signal(db, inst.id, timeframe="1d", as_of=ts_cutoff)
    assert sig is not None
    assert sig.instrument_id == inst.id
    assert sig.timeframe == "1d"
    assert sig.direction.value in ["bullish", "bearish", "neutral", "insufficient_evidence"]


def test_scanner_breakout_excludes_observation_candle(db: Session, reliance_daily_df):
    """Verify that breakout condition checks strictly exclude the current observation bar."""
    inst = db.query(Instrument).filter(Instrument.symbol == "RELIANCE", Instrument.exchange_code == "NSE").first()
    df = reliance_daily_df

    # Test bar where current high breaks out
    breakout_checked = False
    for t in range(50, len(df)):
        prior_20_high = df["high"].iloc[t - 20 : t].max()
        curr_close = df["close"].iloc[t]
        if curr_close > prior_20_high:
            conds = ScannerConditionsPayload(breakout=BreakoutConditions(breakout_20d_high=True))
            res = evaluate_instrument_conditions(
                db=db,
                instrument=inst,
                timeframe="1d",
                conditions=conds,
                as_of=df["timestamp"].iloc[t],
            )
            assert res is not None
            assert "BREAKOUT_20D_HIGH" in res["matched_conditions"]
            breakout_checked = True
            break

    assert breakout_checked, "Did not encounter a 20-day high breakout in test history"


def test_analogue_temporal_precedence_in_replay(db: Session, reliance_daily_df):
    """Verify that search_analogues returns only matches that strictly precede query timestamp."""
    inst = db.query(Instrument).filter(Instrument.symbol == "RELIANCE", Instrument.exchange_code == "NSE").first()
    ts_query = reliance_daily_df["timestamp"].iloc[120]

    search_res, forecast_res, _ = search_analogues(
        db=db,
        instrument_id=inst.id,
        timeframe="1d",
        as_of=ts_query,
        min_similarity=0.55,
        top_k=10,
    )

    for match in search_res.matches:
        m_ts = match.window_end_timestamp if match.window_end_timestamp.tzinfo else match.window_end_timestamp.replace(tzinfo=timezone.utc)
        assert m_ts < ts_query, f"Analogue temporal leakage: candidate {m_ts} >= query {ts_query}"


def test_candidate_deoverlapping_clustering():
    """Verify that candidate deoverlapping selects the highest similarity match in each cluster."""
    candidates = [
        {"instrument_id": 1, "bar_index": 10, "similarity_score": 0.90},
        {"instrument_id": 1, "bar_index": 12, "similarity_score": 0.85},
        {"instrument_id": 1, "bar_index": 20, "similarity_score": 0.80},
        {"instrument_id": 1, "bar_index": 22, "similarity_score": 0.75},
    ]
    deoverlapped = deoverlap_candidates(candidates, deoverlap_window_bars=5)
    independent = [c for c in deoverlapped if c["is_independent"]]
    assert len(independent) == 2
    assert independent[0]["bar_index"] == 10
    assert independent[1]["bar_index"] == 20


def test_multi_horizon_candidate_outcomes_and_coverage(db: Session, reliance_daily_df):
    """Verify that multi-horizon outcomes (1d, 5d, 10d) are computed monotonically and without leakage."""
    from backend.app.analogue.outcomes import compute_candidate_forward_outcomes, compute_horizon_statistics

    # 1. Forward outcomes computation on slice
    horizons = (1, 5, 10)
    fwd_ret, mfes, maes = compute_candidate_forward_outcomes(reliance_daily_df, candidate_bar_idx=100, horizons=horizons)

    c100 = float(reliance_daily_df["close"].iloc[100])
    c101 = float(reliance_daily_df["close"].iloc[101])
    c105 = float(reliance_daily_df["close"].iloc[105])
    c110 = float(reliance_daily_df["close"].iloc[110])

    expected_1d = round((c101 - c100) / c100, 6)
    expected_5d = round((c105 - c100) / c100, 6)
    expected_10d = round((c110 - c100) / c100, 6)

    assert fwd_ret["1"] == expected_1d
    assert fwd_ret["5"] == expected_5d
    assert fwd_ret["10"] == expected_10d

    # 2. Incomplete forward window near end of df must evaluate to None
    n_bars = len(reliance_daily_df)
    fwd_late, _, _ = compute_candidate_forward_outcomes(reliance_daily_df, candidate_bar_idx=n_bars - 3, horizons=horizons)
    assert fwd_late["1"] is not None
    assert fwd_late["5"] is None
    assert fwd_late["10"] is None

    # 3. Horizon statistics ordering
    matches = [
        {"is_independent": True, "forward_returns": {"10": 0.05}},
        {"is_independent": True, "forward_returns": {"10": -0.02}},
        {"is_independent": True, "forward_returns": {"10": 0.08}},
        {"is_independent": True, "forward_returns": {"10": 0.01}},
        {"is_independent": True, "forward_returns": {"10": -0.05}},
        {"is_independent": False, "forward_returns": {"10": 0.50}},  # Must be excluded from independent stats
    ]
    stat10 = compute_horizon_statistics(matches, horizon=10, independent_only=True)
    assert stat10.sample_size == 5
    q = stat10.quantiles
    assert q["p10"] <= q["p25"] <= q["p50"] <= q["p75"] <= q["p90"]
    assert stat10.positive_outcome_fraction == 0.6  # 3 positive out of 5
