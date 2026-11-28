"""
WP1 & WP2 Database Reconciliation & Historical Coverage Audit Script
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
from backend.app.market_data.nifty100_universe import NIFTY_100_UNIVERSE, BENCHMARK_INDICES
from sqlalchemy import func, text

evidence_dir = Path(r"D:\AI\Projects\ECHO\DELIVERABLES\MISSION_11_1\EVIDENCE")
evidence_dir.mkdir(parents=True, exist_ok=True)

db = SessionLocal()
try:
    print("=== QUERYING POSTGRESQL FOR CANDLE TOTALS ===")
    
    # 1. Total candles in ohlcv_candles
    total_candles = db.query(func.count(OHLCVCandle.id)).scalar()
    print(f"Total OHLCVCandle rows: {total_candles}")
    
    # By timeframe
    timeframe_counts = db.query(OHLCVCandle.timeframe, func.count(OHLCVCandle.id)).group_by(OHLCVCandle.timeframe).all()
    print("Candles by timeframe:", timeframe_counts)
    
    # By source_type
    source_counts = db.query(OHLCVCandle.source_type, func.count(OHLCVCandle.id)).group_by(OHLCVCandle.source_type).all()
    print("Candles by source_type:", source_counts)

    # By is_final
    final_counts = db.query(OHLCVCandle.is_final, func.count(OHLCVCandle.id)).group_by(OHLCVCandle.is_final).all()
    print("Candles by is_final:", final_counts)
    
    # Check other tables that might have candles or predictions
    tables_res = db.execute(text("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'")).fetchall()
    public_tables = [r[0] for r in tables_res]
    print("Public tables in DB:", public_tables)
    
    table_row_counts = {}
    for tbl in public_tables:
        cnt = db.execute(text(f'SELECT count(*) FROM "{tbl}"')).scalar()
        table_row_counts[tbl] = cnt
    print("Row counts by table:", json.dumps(table_row_counts, indent=2))
    
    # 2. Reconcile Instruments (121 active vs 117 summary vs 108+3 catalog)
    all_instruments = db.query(Instrument).order_by(Instrument.id).all()
    print(f"\nTotal instruments in DB: {len(all_instruments)}")
    
    active_instruments = [i for i in all_instruments if i.is_active]
    inactive_instruments = [i for i in all_instruments if not i.is_active]
    print(f"Active instruments: {len(active_instruments)}, Inactive: {len(inactive_instruments)}")
    
    by_exchange = defaultdict(list)
    for i in all_instruments:
        by_exchange[i.exchange_code].append(i)
        
    print("\nInstruments by Exchange:")
    for ex, insts in by_exchange.items():
        print(f"  {ex}: {len(insts)} total ({len([i for i in insts if i.is_active])} active)")
        
    # Per-instrument candle stats
    instrument_candle_stats = []
    instruments_with_candles = 0
    instruments_without_candles = []
    instruments_10y_plus = []
    
    catalog_symbols = {item["symbol"].upper(): item for item in (BENCHMARK_INDICES + NIFTY_100_UNIVERSE)}
    
    for inst in all_instruments:
        c_count = db.query(func.count(OHLCVCandle.id)).filter(OHLCVCandle.instrument_id == inst.id).scalar() or 0
        min_ts = db.query(func.min(OHLCVCandle.timestamp)).filter(OHLCVCandle.instrument_id == inst.id).scalar()
        max_ts = db.query(func.max(OHLCVCandle.timestamp)).filter(OHLCVCandle.instrument_id == inst.id).scalar()
        
        # Check timeframes present
        tfs = db.query(OHLCVCandle.timeframe, func.count(OHLCVCandle.id)).filter(OHLCVCandle.instrument_id == inst.id).group_by(OHLCVCandle.timeframe).all()
        sources = db.query(OHLCVCandle.source_type, func.count(OHLCVCandle.id)).filter(OHLCVCandle.instrument_id == inst.id).group_by(OHLCVCandle.source_type).all()
        
        years_coverage = 0.0
        if min_ts and max_ts:
            years_coverage = round((max_ts - min_ts).days / 365.25, 2)
            
        is_10y = years_coverage >= 9.5 and c_count >= 2000
        if is_10y:
            instruments_10y_plus.append(inst.symbol)
            
        if c_count > 0:
            instruments_with_candles += 1
        else:
            instruments_without_candles.append({
                "id": inst.id,
                "symbol": inst.symbol,
                "exchange": inst.exchange_code,
                "is_active": inst.is_active,
                "asset_type": inst.asset_type,
                "name": inst.name
            })
            
        instrument_candle_stats.append({
            "id": inst.id,
            "symbol": inst.symbol,
            "exchange_code": inst.exchange_code,
            "provider_ticker": inst.provider_ticker,
            "name": inst.name,
            "asset_type": inst.asset_type,
            "is_active": inst.is_active,
            "in_catalog": inst.symbol in catalog_symbols,
            "candle_count": c_count,
            "earliest_timestamp": min_ts.isoformat() if min_ts else None,
            "latest_timestamp": max_ts.isoformat() if max_ts else None,
            "years_span": years_coverage,
            "is_genuine_10y": is_10y,
            "timeframes": {tf: cnt for tf, cnt in tfs},
            "sources": {src: cnt for src, cnt in sources},
        })
        
    print(f"\nInstruments with candles: {instruments_with_candles}")
    print(f"Instruments without candles: {len(instruments_without_candles)}")
    print(f"Instruments with genuine 10+ year history: {len(instruments_10y_plus)}")
    
    # Save evidence files
    with open(evidence_dir / "database_tables_row_counts.json", "w", encoding="utf-8") as f:
        json.dump(table_row_counts, f, indent=2)
        
    with open(evidence_dir / "instrument_candle_coverage_matrix.json", "w", encoding="utf-8") as f:
        json.dump({
            "total_instruments": len(all_instruments),
            "active_instruments": len(active_instruments),
            "instruments_with_candles": instruments_with_candles,
            "instruments_without_candles_count": len(instruments_without_candles),
            "instruments_without_candles": instruments_without_candles,
            "instruments_genuine_10y_count": len(instruments_10y_plus),
            "instruments_genuine_10y": instruments_10y_plus,
            "details": instrument_candle_stats
        }, f, indent=2)
        
    print("Evidence written to DELIVERABLES/MISSION_11_1/EVIDENCE/")

finally:
    db.close()
