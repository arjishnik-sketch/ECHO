"""Performance and Resilience Benchmarking Script for ECHO Intelligence Phase 7.
Measures execution speed, query latency, cancellation latency, and API responsiveness
on the actual local database without invoking uncontrolled external provider APIs.
"""

import sys
import os
import time
import tracemalloc
from datetime import datetime, timezone
import pandas as pd
from sqlalchemy import create_engine, text
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath("."))
sys.path.insert(0, os.path.abspath("backend"))

from backend.app.core.config import settings
from backend.app.main import app
from backend.app.db.session import SessionLocal
from backend.app.models.instrument import Instrument
from backend.app.scanner.service import create_scanner_run, cancel_scanner_run, _execute_scanner_run_background
from backend.app.schemas.scanner import ScannerConditionsPayload, TrendConditions, MomentumConditions, ScannerRunCreateRequest

client = TestClient(app)

def run_benchmarks():
    print("=" * 70)
    print("ECHO INTELLIGENCE — PHASE 7: PERFORMANCE & RESILIENCE BENCHMARKS")
    print("=" * 70)

    db = SessionLocal()
    engine = create_engine(settings.DATABASE_URL)

    # 1. Measure DB Query Latency
    print("\n--- 1. DATABASE QUERY LATENCIES ---")
    with engine.connect() as conn:
        t0 = time.perf_counter()
        inst_count = conn.execute(text("SELECT count(*) FROM instruments;")).scalar()
        t_inst = (time.perf_counter() - t0) * 1000.0
        print(f"Instrument Count Query: {t_inst:.2f} ms (Total instruments: {inst_count})")

        t0 = time.perf_counter()
        candle_rows = conn.execute(text("""
            SELECT count(*) FROM ohlcv_candles 
            WHERE timeframe = '1d' AND is_final = true;
        """)).scalar()
        t_candle = (time.perf_counter() - t0) * 1000.0
        print(f"Finalized Daily Candles Count Query: {t_candle:.2f} ms (Total: {candle_rows})")

        # Benchmark dominant query: single instrument candle history retrieval
        t0 = time.perf_counter()
        candles = conn.execute(text("""
            SELECT timestamp, open, high, low, close, volume
            FROM ohlcv_candles
            WHERE instrument_id = 1 AND timeframe = '1d' AND is_final = true
            ORDER BY timestamp ASC
            LIMIT 500;
        """)).fetchall()
        t_single = (time.perf_counter() - t0) * 1000.0
        print(f"Instrument 1 (RELIANCE) 500-candle Fetch: {t_single:.2f} ms ({len(candles)} rows)")

    # 2. Small Bounded Scanner Benchmark (N=5 instruments)
    print("\n--- 2. SMALL BOUNDED SCAN BENCHMARK (N=5) ---")
    tracemalloc.start()
    t0 = time.perf_counter()
    small_run = create_scanner_run(
        db=db,
        request=ScannerRunCreateRequest(
            exchange="ALL",
            timeframe="1d",
            conditions=ScannerConditionsPayload(
                trend=TrendConditions(sma_bullish_alignment=True),
            ),
            batch_size=5,
            max_instruments=5,
        ),
        user_id="benchmark_agent",
    )
    # Execute synchronously in this thread for precise timing
    _execute_scanner_run_background(small_run.id, batch_size=5, max_instruments=5, provider_code="yfinance")
    t_small = time.perf_counter() - t0
    mem_current, mem_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    db.refresh(small_run)
    print(f"N=5 Scan Runtime: {t_small:.3f} s ({5 / t_small:.1f} inst/sec)")
    print(f"Peak Memory Overhead: {mem_peak / (1024 * 1024):.2f} MB")
    print(f"Run Status: {small_run.status} | Scanned: {small_run.scanned_instruments} | Matched: {small_run.matched_instruments}")

    # 3. Full Local Universe Benchmark (N=15 instruments)
    print("\n--- 3. FULL LOCAL UNIVERSE BENCHMARK (N=15) ---")
    tracemalloc.start()
    t0 = time.perf_counter()
    full_run = create_scanner_run(
        db=db,
        request=ScannerRunCreateRequest(
            exchange="ALL",
            timeframe="1d",
            conditions=ScannerConditionsPayload(
                trend=TrendConditions(above_sma_20=True),
                momentum=MomentumConditions(rsi_overbought=70.0),
            ),
            batch_size=10,
            max_instruments=None,
        ),
        user_id="benchmark_agent",
    )
    _execute_scanner_run_background(full_run.id, batch_size=10, max_instruments=None, provider_code="yfinance")
    t_full = time.perf_counter() - t0
    mem_current, mem_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    db.refresh(full_run)
    total_processed = full_run.scanned_instruments
    inst_per_sec = total_processed / t_full if t_full > 0 else 0.0
    print(f"N={total_processed} Scan Runtime: {t_full:.3f} s ({inst_per_sec:.1f} inst/sec)")
    print(f"Peak Memory Overhead: {mem_peak / (1024 * 1024):.2f} MB")
    print(f"Run Status: {full_run.status} | Scanned: {full_run.scanned_instruments} | Matched: {full_run.matched_instruments}")

    # 4. Cancellation Latency & State Correctness
    print("\n--- 4. CANCELLATION LATENCY & STATE CORRECTNESS ---")
    cancel_run = create_scanner_run(
        db=db,
        request=ScannerRunCreateRequest(
            exchange="ALL",
            timeframe="1d",
            conditions=ScannerConditionsPayload(),
            batch_size=5,
        ),
        user_id="benchmark_agent",
    )
    t_c0 = time.perf_counter()
    # Request cancellation
    cancel_res = cancel_scanner_run(db, cancel_run.id)
    t_cancel = (time.perf_counter() - t_c0) * 1000.0
    print(f"Cancel Request Latency: {t_cancel:.2f} ms")
    print(f"Cancel Flag Set: {cancel_res.cancel_requested} | Status: {cancel_res.status}")

    # Attempt execution and verify immediate cooperative exit
    t_exec_c0 = time.perf_counter()
    _execute_scanner_run_background(cancel_run.id, batch_size=2)
    t_cancel_exit = (time.perf_counter() - t_exec_c0) * 1000.0
    db.refresh(cancel_run)
    print(f"Cooperative Exit Latency: {t_cancel_exit:.2f} ms | Final Status: {cancel_run.status}")

    # 5. REST API Latencies via TestClient
    print("\n--- 5. REST API RESPONSE LATENCIES ---")
    headers = {"Authorization": "Bearer analyst_token", "X-Role": "analyst"}

    # Coverage endpoint
    t0 = time.perf_counter()
    res_cov = client.get("/api/v1/scanner/coverage", headers=headers)
    t_cov = (time.perf_counter() - t0) * 1000.0
    print(f"GET /scanner/coverage: {t_cov:.2f} ms (Status: {res_cov.status_code})")

    # List runs endpoint
    t0 = time.perf_counter()
    res_runs = client.get("/api/v1/scanner/runs?limit=10", headers=headers)
    t_runs = (time.perf_counter() - t0) * 1000.0
    print(f"GET /scanner/runs: {t_runs:.2f} ms (Status: {res_runs.status_code})")

    # Results query endpoint
    t0 = time.perf_counter()
    res_res = client.get(f"/api/v1/scanner/results?run_id={full_run.id}&limit=25", headers=headers)
    t_res = (time.perf_counter() - t0) * 1000.0
    print(f"GET /scanner/results: {t_res:.2f} ms (Status: {res_res.status_code})")

    # Cross-Market Analogue endpoint (RELIANCE vs market)
    t0 = time.perf_counter()
    res_xana = client.get("/api/v1/analogues/cross-market?instrument_id=1&top_k=5", headers=headers)
    t_xana = (time.perf_counter() - t0) * 1000.0
    print(f"GET /analogues/cross-market: {t_xana:.2f} ms (Status: {res_xana.status_code})")

    db.close()
    print("\nBenchmark completed successfully.")

if __name__ == "__main__":
    run_benchmarks()
