"""
WP3 Temporal and Provenance Audit Script
"""
import sys
import json
from pathlib import Path
from collections import defaultdict
from datetime import datetime, timezone

root_dir = Path(r"D:\AI\Projects\ECHO")
backend_dir = root_dir / "backend"
sys.path.insert(0, str(root_dir))
sys.path.insert(0, str(backend_dir))

from backend.app.db.session import SessionLocal
from backend.app.models.instrument import Instrument
from backend.app.models.candle import OHLCVCandle
from sqlalchemy import func, text

evidence_dir = Path(r"D:\AI\Projects\ECHO\DELIVERABLES\MISSION_11_1\EVIDENCE")
evidence_dir.mkdir(parents=True, exist_ok=True)

db = SessionLocal()
try:
    print("=== WP3: INVESTIGATING TEMPORAL ANOMALIES & SATURDAY 2026-11-28 RECORDS ===")
    
    # 1. Investigate candles on or after 2026-11-28
    sat_candles = db.query(OHLCVCandle).filter(OHLCVCandle.timestamp >= datetime(2026, 11, 28, tzinfo=timezone.utc)).all()
    print(f"Total candles with timestamp >= 2026-11-28: {len(sat_candles)}")
    
    sat_details = []
    for c in sat_candles:
        inst = db.query(Instrument).filter(Instrument.id == c.instrument_id).first()
        weekday_name = c.timestamp.strftime("%A")
        sat_details.append({
            "candle_id": c.id,
            "instrument_id": c.instrument_id,
            "symbol": inst.symbol if inst else "UNKNOWN",
            "exchange": inst.exchange_code if inst else "UNKNOWN",
            "timeframe": c.timeframe,
            "timestamp": c.timestamp.isoformat(),
            "weekday": weekday_name,
            "open": float(c.open),
            "high": float(c.high),
            "low": float(c.low),
            "close": float(c.close),
            "volume": c.volume,
            "source_type": c.source_type,
            "is_final": c.is_final,
            "exchange_timezone": c.exchange_timezone,
            "created_at": c.created_at.isoformat() if c.created_at else None,
        })
        print(f"Candle {c.id}: Inst={inst.symbol if inst else c.instrument_id} TF={c.timeframe} TS={c.timestamp} Weekday={weekday_name} Source={c.source_type} is_final={c.is_final}")

    # 2. Investigate TESTSTREAM and synthetic instruments
    test_insts = db.query(Instrument).filter((Instrument.symbol.like("%TEST%")) | (Instrument.symbol.like("%SYNTH%"))).all()
    print(f"\nSynthetic / Test instruments found: {len(test_insts)}")
    test_inst_details = []
    for ti in test_insts:
        c_cnt = db.query(func.count(OHLCVCandle.id)).filter(OHLCVCandle.instrument_id == ti.id).scalar() or 0
        min_ts = db.query(func.min(OHLCVCandle.timestamp)).filter(OHLCVCandle.instrument_id == ti.id).scalar()
        max_ts = db.query(func.max(OHLCVCandle.timestamp)).filter(OHLCVCandle.instrument_id == ti.id).scalar()
        sources = db.query(OHLCVCandle.source_type, func.count(OHLCVCandle.id)).filter(OHLCVCandle.instrument_id == ti.id).group_by(OHLCVCandle.source_type).all()
        tfs = db.query(OHLCVCandle.timeframe, func.count(OHLCVCandle.id)).filter(OHLCVCandle.instrument_id == ti.id).group_by(OHLCVCandle.timeframe).all()
        
        info = {
            "id": ti.id,
            "symbol": ti.symbol,
            "exchange": ti.exchange_code,
            "provider_ticker": ti.provider_ticker,
            "name": ti.name,
            "is_active": ti.is_active,
            "candle_count": c_cnt,
            "earliest_timestamp": min_ts.isoformat() if min_ts else None,
            "latest_timestamp": max_ts.isoformat() if max_ts else None,
            "sources": {s: c for s, c in sources},
            "timeframes": {tf: c for tf, c in tfs},
        }
        test_inst_details.append(info)
        print(f"  Test Instrument {ti.id} ({ti.symbol}): {c_cnt} candles, sources={dict(sources)}, timeframes={dict(tfs)}")

    # 3. Global Instruments (NASDAQ/NYSE)
    global_insts = db.query(Instrument).filter(Instrument.exchange_code.in_(["NASDAQ", "NYSE"])).all()
    print(f"\nGlobal Instruments (NASDAQ/NYSE): {len(global_insts)}")
    global_details = []
    for gi in global_insts:
        c_cnt = db.query(func.count(OHLCVCandle.id)).filter(OHLCVCandle.instrument_id == gi.id).scalar() or 0
        min_ts = db.query(func.min(OHLCVCandle.timestamp)).filter(OHLCVCandle.instrument_id == gi.id).scalar()
        max_ts = db.query(func.max(OHLCVCandle.timestamp)).filter(OHLCVCandle.instrument_id == gi.id).scalar()
        global_details.append({
            "id": gi.id,
            "symbol": gi.symbol,
            "exchange": gi.exchange_code,
            "provider_ticker": gi.provider_ticker,
            "name": gi.name,
            "is_active": gi.is_active,
            "candle_count": c_cnt,
            "earliest_timestamp": min_ts.isoformat() if min_ts else None,
            "latest_timestamp": max_ts.isoformat() if max_ts else None,
        })
        print(f"  Global {gi.symbol} ({gi.exchange_code}): {c_cnt} candles, span={min_ts} to {max_ts}")

    # 4. Check all weekends across the entire database!
    # In PostgreSQL, EXTRACT(DOW FROM timestamp) gives 0=Sunday, 6=Saturday
    dow_query = text("""
        SELECT EXTRACT(DOW FROM timestamp) AS dow, count(*) as cnt
        FROM ohlcv_candles
        GROUP BY EXTRACT(DOW FROM timestamp)
        ORDER BY dow
    """)
    dow_counts = db.execute(dow_query).fetchall()
    dow_map = {0: "Sunday", 1: "Monday", 2: "Tuesday", 3: "Wednesday", 4: "Thursday", 5: "Friday", 6: "Saturday"}
    print("\nCandles by Day of Week across entire database:")
    dow_summary = {}
    for r in dow_counts:
        day_name = dow_map[int(r[0])]
        dow_summary[day_name] = r[1]
        print(f"  {day_name} (DOW {int(r[0])}): {r[1]:,} candles")

    # Save evidence
    with open(evidence_dir / "saturday_2026_11_28_investigation.json", "w", encoding="utf-8") as f:
        json.dump(sat_details, f, indent=2)

    with open(evidence_dir / "synthetic_and_test_instruments_audit.json", "w", encoding="utf-8") as f:
        json.dump(test_inst_details, f, indent=2)

    with open(evidence_dir / "global_instruments_audit.json", "w", encoding="utf-8") as f:
        json.dump(global_details, f, indent=2)

    with open(evidence_dir / "day_of_week_distribution.json", "w", encoding="utf-8") as f:
        json.dump(dow_summary, f, indent=2)

    print("\nWP3 Evidence dumped successfully to DELIVERABLES/MISSION_11_1/EVIDENCE/")

finally:
    db.close()
