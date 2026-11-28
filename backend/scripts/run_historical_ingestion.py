"""
Script to execute Universe Synchronization and 10-Year Historical Ingestion for ECHO Intelligence (Mission 11).
"""
import sys
import time
from pathlib import Path

# Add project root and backend directory to sys.path
root_dir = Path(r"D:\AI\Projects\ECHO")
backend_dir = root_dir / "backend"
sys.path.insert(0, str(root_dir))
sys.path.insert(0, str(backend_dir))

from backend.app.db.session import SessionLocal
from backend.app.market_data import HistoricalIngestionService, NIFTY_100_UNIVERSE, BENCHMARK_INDICES

def main():
    print("==================================================================")
    print("  ECHO INTELLIGENCE — MISSION 11: HISTORICAL DATA SCALE & INGESTION")
    print("==================================================================")
    
    db = SessionLocal()
    try:
        service = HistoricalIngestionService(db)
        
        # 1. Sync universe instruments
        print("\n[Step 1] Synchronizing NIFTY 100 Universe & Benchmark Instruments...")
        sync_res = service.sync_universe_instruments()
        print(f" -> Universe Sync Result: {sync_res}")
        
        # 2. Select priority cohort for 10-year deep historical ingestion
        # Ingest benchmark indices and liquid sector leaders first
        priority_symbols = [
            "NIFTY50", "NIFTYBANK", "INDIAVIX",
            "RELIANCE", "TCS", "INFY", "HDFCBANK", "ICICIBANK", "SBIN",
            "ASHOKLEY", "MARUTI", "ITC", "HINDUNILVR", "LT", "SUNPHARMA",
            "TATASTEEL", "BHARTIARTL", "BAJFINANCE", "NTPC", "TITAN"
        ]
        
        print(f"\n[Step 2] Ingesting 10-Year Daily History (2014-2026) for {len(priority_symbols)} Core Benchmark & Sector Leaders...")
        batch_res = service.ingest_universe_batch(
            symbols=priority_symbols,
            start_date="2014-01-01",
            delay_between_instruments=0.3,
        )
        print(f" -> Batch Result: Processed={batch_res['total_instruments']}, Success={batch_res['successful_instruments']}, Failed={batch_res['failed_instruments']}")
        print(f" -> Total Candles Ingested: {batch_res['total_candles_ingested']:,} in {batch_res['duration_seconds']}s")
        
        # 3. Data Hygiene Verification
        print("\n[Step 3] Running Data Quality & Hygiene Verification Audit...")
        hygiene = service.verify_database_hygiene()
        print(f" -> Total Candles in DB: {hygiene['total_candles']:,}")
        print(f" -> Active Instruments: {hygiene['active_instruments']}")
        print(f" -> Earliest Candle: {hygiene['earliest_timestamp']}")
        print(f" -> Latest Candle: {hygiene['latest_timestamp']}")
        print(f" -> Inverted Candles: {hygiene['inverted_candles_count']}")
        print(f" -> Invalid Prices: {hygiene['invalid_prices_count']}")
        print(f" -> Negative Volume: {hygiene['negative_volume_count']}")
        print(f" -> Overall Hygiene Status: {hygiene['hygiene_status']}")
        
        print("\nMission 11 Ingestion Execution Complete.")
        
    finally:
        db.close()

if __name__ == "__main__":
    main()
