"""Database Audit Script for ECHO Intelligence Phase 7.
Queries the actual PostgreSQL echo_db to produce an empirical data quality and coverage report.
"""

import sys
import os
import json
from datetime import datetime, timezone
sys.path.insert(0, os.path.abspath("."))
sys.path.insert(0, os.path.abspath("backend"))

from sqlalchemy import create_engine, text
from backend.app.core.config import settings

def run_audit():
    print(f"Connecting to database: {settings.POSTGRES_SERVER}:{settings.POSTGRES_PORT}/{settings.POSTGRES_DB}...")
    engine = create_engine(settings.DATABASE_URL)
    
    with engine.connect() as conn:
        print("\n=== 1. INSTRUMENTS INDEXED ===")
        res = conn.execute(text("""
            SELECT exchange_code, asset_type, is_active, listing_status, count(*) as count
            FROM instruments
            GROUP BY exchange_code, asset_type, is_active, listing_status
            ORDER BY exchange_code, is_active DESC;
        """)).fetchall()
        for r in res:
            print(f"Exchange: {r.exchange_code} | Asset: {r.asset_type} | Active: {r.is_active} | Status: {r.listing_status} | Count: {r.count}")
            
        total_inst = conn.execute(text("SELECT count(*) FROM instruments;")).scalar()
        print(f"Total Instruments: {total_inst}")

        sample_inst = conn.execute(text("""
            SELECT id, symbol, exchange_code, provider_ticker, instrument_token, trading_symbol, is_active
            FROM instruments
            LIMIT 10;
        """)).fetchall()
        print("\nSample Instruments:")
        for s in sample_inst:
            print(f"  ID: {s.id} | {s.symbol} ({s.exchange_code}) | Provider Ticker: {s.provider_ticker} | Token: {s.instrument_token}")

        print("\n=== 2. INSTRUMENTS WITH CANDLES ===")
        inst_candles = conn.execute(text("""
            SELECT i.exchange_code, c.timeframe, count(DISTINCT c.instrument_id) as inst_count, count(*) as total_candles
            FROM ohlcv_candles c
            JOIN instruments i ON c.instrument_id = i.id
            GROUP BY i.exchange_code, c.timeframe
            ORDER BY i.exchange_code, c.timeframe;
        """)).fetchall()
        for ic in inst_candles:
            print(f"Exchange: {ic.exchange_code} | Timeframe: {ic.timeframe} | Instruments with candles: {ic.inst_count} | Total candles: {ic.total_candles}")

        total_candles = conn.execute(text("SELECT count(*) FROM ohlcv_candles;")).scalar()
        print(f"Total Candles in DB: {total_candles}")

        print("\n=== 3. CANDLE RANGES BY EXCHANGE / TIMEFRAME ===")
        ranges = conn.execute(text("""
            SELECT i.exchange_code, c.timeframe, 
                   min(c.timestamp) as min_ts, max(c.timestamp) as max_ts,
                   count(*) as total_candles,
                   round(count(*)::numeric / NULLIF(count(DISTINCT c.instrument_id), 0), 1) as avg_candles_per_inst
            FROM ohlcv_candles c
            JOIN instruments i ON c.instrument_id = i.id
            GROUP BY i.exchange_code, c.timeframe
            ORDER BY i.exchange_code, c.timeframe;
        """)).fetchall()
        for rg in ranges:
            print(f"Exchange: {rg.exchange_code} | TF: {rg.timeframe} | Min: {rg.min_ts} | Max: {rg.max_ts} | Total: {rg.total_candles} | Avg/Inst: {rg.avg_candles_per_inst}")

        print("\n=== 4. DATA QUALITY & INTEGRITY CHECKS ===")
        # Invalid OHLC
        invalid_ohlc = conn.execute(text("""
            SELECT id, instrument_id, timeframe, timestamp, open, high, low, close, volume
            FROM ohlcv_candles
            WHERE high < low 
               OR high < open 
               OR high < close 
               OR low > open 
               OR low > close
               OR open <= 0
               OR high <= 0
               OR low <= 0
               OR close <= 0
               OR volume < 0;
        """)).fetchall()
        print(f"Invalid OHLCV records: {len(invalid_ohlc)}")
        for inv in invalid_ohlc:
            print(f"  ID: {inv.id} | Inst: {inv.instrument_id} | TF: {inv.timeframe} | TS: {inv.timestamp} | O={inv.open}, H={inv.high}, L={inv.low}, C={inv.close}, V={inv.volume}")

        # Duplicates
        duplicates = conn.execute(text("""
            SELECT count(*) FROM (
                SELECT instrument_id, timeframe, timestamp, count(*)
                FROM ohlcv_candles
                GROUP BY instrument_id, timeframe, timestamp
                HAVING count(*) > 1
            ) d;
        """)).scalar()
        print(f"Duplicate (instrument_id, timeframe, timestamp) rows: {duplicates}")

        # Incomplete / non-final candles
        non_final = conn.execute(text("""
            SELECT id, instrument_id, timeframe, timestamp, open, high, low, close, volume, is_final, source_type
            FROM ohlcv_candles WHERE is_final = false;
        """)).fetchall()
        print(f"Non-final (incomplete) candles: {len(non_final)}")
        for nf in non_final:
            print(f"  ID: {nf.id} | Inst: {nf.instrument_id} | TF: {nf.timeframe} | TS: {nf.timestamp} | Final: {nf.is_final} | Src: {nf.source_type}")

        # Null adjusted close
        null_adj = conn.execute(text("""
            SELECT id, instrument_id, timeframe, timestamp, open, high, low, close, volume, source_type
            FROM ohlcv_candles WHERE adjusted_close IS NULL;
        """)).fetchall()
        print(f"Candles with NULL adjusted_close: {len(null_adj)}")
        for na in null_adj:
            print(f"  ID: {na.id} | Inst: {na.instrument_id} | TF: {na.timeframe} | TS: {na.timestamp} | Src: {na.source_type}")

        # Source type distribution
        print("\n=== 5. SOURCE & PROVENANCE DISTRIBUTION ===")
        sources = conn.execute(text("""
            SELECT source_type, count(*) as count
            FROM ohlcv_candles
            GROUP BY source_type;
        """)).fetchall()
        for sc in sources:
            print(f"Source Type: {sc.source_type} | Count: {sc.count}")

        # Backfill status distribution
        backfills = conn.execute(text("""
            SELECT status, provider_source, timeframe, count(*) as count, sum(total_candles_ingested) as total_candles
            FROM instrument_backfill_status
            GROUP BY status, provider_source, timeframe
            ORDER BY status;
        """)).fetchall()
        print("\nInstrument Backfill Statuses:")
        for bf in backfills:
            print(f"Status: {bf.status} | Provider: {bf.provider_source} | TF: {bf.timeframe} | Count: {bf.count} | Candles: {bf.total_candles}")

        # Jobs
        jobs = conn.execute(text("""
            SELECT job_type, provider, exchange, status, total_instruments, processed_instruments, failed_instruments, created_at
            FROM universe_jobs
            ORDER BY created_at DESC
            LIMIT 10;
        """)).fetchall()
        print("\nUniverse Jobs (recent 10):")
        for jb in jobs:
            print(f"Type: {jb.job_type} | Provider: {jb.provider} | Status: {jb.status} | Total: {jb.total_instruments} | Done: {jb.processed_instruments} | Failed: {jb.failed_instruments} | Time: {jb.created_at}")

        # Import Runs
        runs = conn.execute(text("""
            SELECT id, exchange, total_rows, accepted_rows, skipped_rows, status, started_at
            FROM universe_import_runs
            ORDER BY started_at DESC
            LIMIT 5;
        """)).fetchall()
        print("\nUniverse Import Runs (recent 5):")
        for ur in runs:
            print(f"Run: {ur.id} | Exch: {ur.exchange} | Total: {ur.total_rows} | Accepted: {ur.accepted_rows} | Skipped: {ur.skipped_rows} | Status: {ur.status} | Started: {ur.started_at}")

        print("\n=== 6. INSUFFICIENT HISTORY ANALYSIS (DAILY CANDLES) ===")
        history_dist = conn.execute(text("""
            WITH counts AS (
                SELECT i.id, i.symbol, i.exchange_code, count(c.id) as candle_count
                FROM instruments i
                LEFT JOIN ohlcv_candles c ON i.id = c.instrument_id AND c.timeframe = '1d'
                GROUP BY i.id, i.symbol, i.exchange_code
            )
            SELECT 
                count(*) as total_instruments,
                count(*) FILTER (WHERE candle_count = 0) as zero_candles,
                count(*) FILTER (WHERE candle_count > 0 AND candle_count < 20) as lt_20_candles,
                count(*) FILTER (WHERE candle_count >= 20 AND candle_count < 50) as gte_20_lt_50,
                count(*) FILTER (WHERE candle_count >= 50 AND candle_count < 60) as gte_50_lt_60,
                count(*) FILTER (WHERE candle_count >= 60 AND candle_count < 200) as gte_60_lt_200,
                count(*) FILTER (WHERE candle_count >= 200) as gte_200_candles
            FROM counts;
        """)).fetchone()
        print(f"Total Instruments: {history_dist.total_instruments}")
        print(f"  Zero candles: {history_dist.zero_candles}")
        print(f"  < 20 candles (insufficient for SMA20/RelVol/20d breakout): {history_dist.lt_20_candles}")
        print(f"  20-49 candles (SMA20 only, insufficient for SMA50): {history_dist.gte_20_lt_50}")
        print(f"  50-59 candles (SMA50 ready, insufficient for Analogue Confluence): {history_dist.gte_50_lt_60}")
        print(f"  60-199 candles (Analogue Confluence ready, insufficient for SMA200): {history_dist.gte_60_lt_200}")
        print(f"  >= 200 candles (Full Indicator & Full Bullish/Bearish Alignment ready): {history_dist.gte_200_candles}")

        print("\n=== 7. SCANNER RUNS & RESULTS ===")
        scanner_runs = conn.execute(text("""
            SELECT id, status, exchange, timeframe, total_instruments, scanned_instruments, matched_instruments, provider_source, feed_mode, created_at
            FROM scanner_runs
            ORDER BY created_at DESC
            LIMIT 5;
        """)).fetchall()
        print(f"Recent Scanner Runs ({len(scanner_runs)}):")
        for sr in scanner_runs:
            print(f"ID: {sr.id} | Status: {sr.status} | Exch: {sr.exchange} | Total: {sr.total_instruments} | Scanned: {sr.scanned_instruments} | Matched: {sr.matched_instruments} | Provider: {sr.provider_source} ({sr.feed_mode})")

        total_scan_results = conn.execute(text("SELECT count(*) FROM scanner_results;")).scalar()
        print(f"Total Scanner Results in DB: {total_scan_results}")

        print("\nAudit completed.")

if __name__ == "__main__":
    run_audit()
