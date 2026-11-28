"""Generate Mission 11 Evidence and Audit Artifacts."""

import sys
import json
from pathlib import Path

# Add project root and backend directory to sys.path
root_dir = Path(r"D:\AI\Projects\ECHO")
backend_dir = root_dir / "backend"
sys.path.insert(0, str(root_dir))
sys.path.insert(0, str(backend_dir))

from backend.app.db.session import SessionLocal
from backend.app.models.instrument import Instrument
from backend.app.models.candle import OHLCVCandle
from backend.app.market_data import HistoricalIngestionService, NIFTY_100_UNIVERSE, BENCHMARK_INDICES
from backend.app.market_data.market_close_scheduler import MarketCloseScheduler
from sqlalchemy import func

evidence_dir = Path(r"D:\AI\Projects\ECHO\DELIVERABLES\MISSION_11\EVIDENCE")
evidence_dir.mkdir(parents=True, exist_ok=True)

db = SessionLocal()
try:
    print("Dumping Database Hygiene Audit...")
    service = HistoricalIngestionService(db)
    hygiene = service.verify_database_hygiene()
    with open(evidence_dir / "database_hygiene_audit.json", "w", encoding="utf-8") as f:
        json.dump(hygiene, f, indent=2)

    print("Dumping NIFTY 100 Universe Catalog...")
    catalog = {
        "benchmark_indices": BENCHMARK_INDICES,
        "nifty_100_universe_count": len(NIFTY_100_UNIVERSE),
        "universe": NIFTY_100_UNIVERSE,
    }
    with open(evidence_dir / "nifty100_universe_catalog.json", "w", encoding="utf-8") as f:
        json.dump(catalog, f, indent=2)

    print("Dumping Scheduler Status...")
    scheduler = MarketCloseScheduler(target_hour_ist=18, target_minute_ist=0)
    sched_info = {
        "target_hour_ist": scheduler.target_hour_ist,
        "target_minute_ist": scheduler.target_minute_ist,
        "is_daemon_running": scheduler.is_running,
        "execution_frequency": "Every business day (Mon-Fri) at 18:00 IST / 12:30 UTC",
    }
    with open(evidence_dir / "scheduler_status.json", "w", encoding="utf-8") as f:
        json.dump(sched_info, f, indent=2)

    print("Dumping Ingested Candle Summary by Instrument...")
    candle_summary = []
    instruments = db.query(Instrument).filter(Instrument.is_active == True).order_by(Instrument.id).all()
    for inst in instruments:
        c_count = db.query(func.count(OHLCVCandle.id)).filter(OHLCVCandle.instrument_id == inst.id).scalar() or 0
        if c_count > 0:
            min_date = db.query(func.min(OHLCVCandle.timestamp)).filter(OHLCVCandle.instrument_id == inst.id).scalar()
            max_date = db.query(func.max(OHLCVCandle.timestamp)).filter(OHLCVCandle.instrument_id == inst.id).scalar()
            candle_summary.append({
                "instrument_id": inst.id,
                "symbol": inst.symbol,
                "exchange_code": inst.exchange_code,
                "provider_ticker": inst.provider_ticker,
                "candles_count": c_count,
                "earliest_date": min_date.strftime("%Y-%m-%d") if min_date else None,
                "latest_date": max_date.strftime("%Y-%m-%d") if max_date else None,
            })
    with open(evidence_dir / "ingested_candle_summary.json", "w", encoding="utf-8") as f:
        json.dump(candle_summary, f, indent=2)

    print(f"Evidence dumped successfully: {len(candle_summary)} instruments with candles.")

finally:
    db.close()
