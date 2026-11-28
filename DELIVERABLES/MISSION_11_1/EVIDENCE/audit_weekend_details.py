"""Weekend candle audit details."""
import sys
from pathlib import Path
root_dir = Path(r"D:\AI\Projects\ECHO")
backend_dir = root_dir / "backend"
sys.path.insert(0, str(root_dir))
sys.path.insert(0, str(backend_dir))

from backend.app.db.session import SessionLocal
from sqlalchemy import text

db = SessionLocal()
try:
    sql = """
        SELECT i.symbol, i.exchange_code, c.timeframe, c.source_type, 
               EXTRACT(DOW FROM c.timestamp) as dow, count(*) as cnt,
               min(c.timestamp) as min_ts, max(c.timestamp) as max_ts
        FROM ohlcv_candles c 
        JOIN instruments i ON c.instrument_id = i.id 
        WHERE EXTRACT(DOW FROM c.timestamp) IN (0, 6) 
        GROUP BY i.symbol, i.exchange_code, c.timeframe, c.source_type, EXTRACT(DOW FROM c.timestamp)
        ORDER BY i.symbol, dow
    """
    res = db.execute(text(sql)).fetchall()
    print("Weekend candles detail:")
    for r in res:
        day = "Sunday" if int(r[4]) == 0 else "Saturday"
        print(f"Symbol: {r[0]:<12} Exch: {r[1]:<6} TF: {r[2]:<4} Source: {r[3]:<15} Day: {day:<8} Cnt: {r[5]:<4} Span: {r[6]} to {r[7]}")
finally:
    db.close()
