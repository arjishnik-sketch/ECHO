import sys
import json
from pathlib import Path

root_dir = Path(r"D:\AI\Projects\ECHO")
backend_dir = root_dir / "backend"
sys.path.insert(0, str(root_dir))
sys.path.insert(0, str(backend_dir))

from backend.app.db.session import engine
from sqlalchemy import text

def run_audit():
    results = {}
    with engine.connect() as conn:
        # 1. TESTSTREAM Investigation
        print("=== 1. TESTSTREAM INVESTIGATION ===")
        test_instruments = conn.execute(text("""
            SELECT id, symbol, name, exchange_code, provider_ticker, asset_type, is_active, created_at
            FROM instruments
            WHERE symbol ILIKE '%TEST%' OR name ILIKE '%TEST%' OR id IN (107, 122)
            ORDER BY id;
        """)).fetchall()
        results["test_instruments"] = [dict(row._mapping) for row in test_instruments]
        print(f"Test/suspect instruments found: {len(results['test_instruments'])}")
        for inst in results["test_instruments"]:
            print(f"  ID {inst['id']}: Symbol={inst['symbol']}, Name={inst['name']}, ExchangeCode={inst['exchange_code']}, Ticker={inst['provider_ticker']}, Active={inst['is_active']}")
            
            # Check candles for this instrument
            candles = conn.execute(text("""
                SELECT timeframe, COUNT(*), MIN(timestamp) as min_ts, MAX(timestamp) as max_ts, array_agg(DISTINCT source_type) as sources
                FROM ohlcv_candles
                WHERE instrument_id = :iid
                GROUP BY timeframe;
            """), {"iid": inst["id"]}).fetchall()
            inst_candles = [dict(c._mapping) for c in candles]
            print(f"    Candles: {inst_candles}")

        # Let's also check if ANY instrument has ID 122 or symbol TESTSTREAM
        all_teststream = conn.execute(text("SELECT id, symbol, exchange_code, is_active FROM instruments WHERE symbol = 'TESTSTREAM';")).fetchall()
        print(f"All TESTSTREAM rows: {[dict(r._mapping) for r in all_teststream]}")
        id_122 = conn.execute(text("SELECT id, symbol, exchange_code, is_active FROM instruments WHERE id = 122;")).fetchall()
        print(f"Row with ID 122: {[dict(r._mapping) for r in id_122]}")
        id_107 = conn.execute(text("SELECT id, symbol, exchange_code, is_active FROM instruments WHERE id = 107;")).fetchall()
        print(f"Row with ID 107: {[dict(r._mapping) for r in id_107]}")

        # 2. TCS and Historical Candle Counts
        print("\n=== 2. TCS INVESTIGATION ===")
        tcs_rows = conn.execute(text("""
            SELECT id, symbol, name, exchange_code, provider_ticker, is_active
            FROM instruments
            WHERE symbol ILIKE '%TCS%'
            ORDER BY id;
        """)).fetchall()
        results["tcs_instruments"] = [dict(row._mapping) for row in tcs_rows]
        for tcs in results["tcs_instruments"]:
            print(f"  ID {tcs['id']}: Symbol={tcs['symbol']}, Exchange={tcs['exchange_code']}, Active={tcs['is_active']}")
            candles = conn.execute(text("""
                SELECT timeframe, COUNT(*), MIN(timestamp) as min_ts, MAX(timestamp) as max_ts
                FROM ohlcv_candles
                WHERE instrument_id = :iid
                GROUP BY timeframe;
            """), {"iid": tcs["id"]}).fetchall()
            print(f"    Candles: {[dict(c._mapping) for c in candles]}")

            c_2014 = conn.execute(text("""
                SELECT COUNT(*) FROM ohlcv_candles
                WHERE instrument_id = :iid AND timeframe = '1d' AND timestamp >= '2014-01-01';
            """), {"iid": tcs["id"]}).scalar()
            c_all_1d = conn.execute(text("""
                SELECT COUNT(*) FROM ohlcv_candles
                WHERE instrument_id = :iid AND timeframe = '1d';
            """), {"iid": tcs["id"]}).scalar()
            print(f"    1d all time: {c_all_1d}, 1d >= 2014-01-01: {c_2014}")

        print("\n=== 2b. CORE INSTRUMENTS CANDLE COUNTS ===")
        sample_scrip_ids = [1, 2, 3, 4, 5, 21]
        for sid in sample_scrip_ids:
            inst_info = conn.execute(text("SELECT id, symbol, exchange_code FROM instruments WHERE id = :id"), {"id": sid}).fetchone()
            if inst_info:
                c_all = conn.execute(text("SELECT COUNT(*) FROM ohlcv_candles WHERE instrument_id = :id AND timeframe = '1d'"), {"id": sid}).scalar()
                c_2014 = conn.execute(text("SELECT COUNT(*) FROM ohlcv_candles WHERE instrument_id = :id AND timeframe = '1d' AND timestamp >= '2014-01-01'"), {"id": sid}).scalar()
                min_max = conn.execute(text("SELECT MIN(timestamp), MAX(timestamp) FROM ohlcv_candles WHERE instrument_id = :id AND timeframe = '1d'"), {"id": sid}).fetchone()
                print(f"  ID {sid} ({inst_info.symbol} {inst_info.exchange_code}): 1d all={c_all}, 1d >= 2014-01-01={c_2014}, range={min_max[0]} to {min_max[1]}")

        # 3. Saturday 2026-11-28 Intraday Records
        print("\n=== 3. SATURDAY 2026-11-28 RECORDS ===")
        sat_records = conn.execute(text("""
            SELECT c.id, c.instrument_id, i.symbol, i.exchange_code, c.timeframe, c.timestamp, c.open, c.high, c.low, c.close, c.volume, c.source_type
            FROM ohlcv_candles c
            JOIN instruments i ON c.instrument_id = i.id
            WHERE c.timestamp >= '2026-11-28 00:00:00'
            ORDER BY c.id ASC;
        """)).fetchall()
        results["sat_records"] = [dict(r._mapping) for r in sat_records]
        print(f"Saturday 2026-11-28 records count: {len(results['sat_records'])}")
        for r in results["sat_records"]:
            print(f"  Candle ID {r['id']}: InstID={r['instrument_id']}, Symbol={r['symbol']} ({r['exchange_code']}), TF={r['timeframe']}, TS={r['timestamp']}, Src={r['source_type']}")

        # 4. Check max candle ID in database
        max_id = conn.execute(text("SELECT MAX(id), MIN(id), COUNT(*) FROM ohlcv_candles;")).fetchone()
        print(f"\nCandle ID range: min={max_id[1]}, max={max_id[0]}, count={max_id[2]}")

        # 5. Check all instruments counts
        inst_count = conn.execute(text("SELECT COUNT(*), COUNT(CASE WHEN is_active THEN 1 END) FROM instruments;")).fetchone()
        print(f"Instruments: total={inst_count[0]}, active={inst_count[1]}")

    with open(r"D:\AI\Projects\ECHO\DELIVERABLES\MISSION_11_2\EVIDENCE\ground_truth_audit.json", "w") as f:
        def default_ser(obj):
            return str(obj)
        json.dump(results, f, default=default_ser, indent=2)
    print("Wrote D:\\AI\\Projects\\ECHO\\DELIVERABLES\\MISSION_11_2\\EVIDENCE\\ground_truth_audit.json")

if __name__ == "__main__":
    run_audit()
