"""Market Scanner and Cross-Market Analogue Retrieval Service."""

import logging
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple, Any
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from sqlalchemy.orm import Session
from sqlalchemy import desc, asc

from backend.app.db.session import SessionLocal
from backend.app.core.config import settings
from backend.app.models.instrument import Instrument
from backend.app.models.scanner import ScannerRun, ScannerResult
from backend.app.schemas.scanner import (
    ScannerRunCreateRequest,
    ScannerCoverageReport,
    CrossMarketMatch,
    CrossMarketAnalogueResponse,
    ScannerConditionsPayload,
)
from backend.app.scanner.engine import evaluate_instrument_conditions
from backend.app.services.candle_service import get_instrument_candles
from backend.app.analogue.service import _candles_to_dataframe
from backend.app.analysis.feature_extractor import (
    extract_features_dataframe,
    get_feature_vector_at_index,
    CORE_FEATURE_NAMES,
    DEFAULT_FEATURE_WEIGHTS,
)
from backend.app.analogue.engine import (
    compute_weighted_distance,
    distance_to_similarity,
    deoverlap_candidates,
    verify_temporal_precedence,
)
from backend.app.analogue.outcomes import (
    compute_candidate_forward_outcomes,
    compute_horizon_statistics,
)
from backend.app.core.errors import ResourceNotFoundException, InsufficientHistoryException

logger = logging.getLogger(__name__)

# Dedicated thread pool for bounded background scanner execution
_SCANNER_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="echo_scanner")


def shutdown_scanner_executor(wait: bool = False, cancel_futures: bool = True):
    """Gracefully cancel and terminate background scanner workers."""
    global _SCANNER_EXECUTOR
    try:
        _SCANNER_EXECUTOR.shutdown(wait=wait, cancel_futures=cancel_futures)
        # Re-initialize for subsequent calls if needed
        _SCANNER_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="echo_scanner")
    except Exception as exc:
        pass


def _safe_log_info(msg: str):
    try:
        logger.info(msg)
    except Exception:
        pass


def _safe_log_warning(msg: str):
    try:
        logger.warning(msg)
    except Exception:
        pass


def create_scanner_run(
    db: Session,
    request: ScannerRunCreateRequest,
    user_id: str = "analyst",
) -> ScannerRun:
    """Initialize a new bounded scanner run and schedule background processing."""
    # Count eligible instruments in universe
    q = db.query(Instrument).filter(
        Instrument.is_active.is_(True),
        Instrument.is_synthetic.is_(False),
    )
    if request.exchange.upper() != "ALL":
        q = q.filter(Instrument.exchange_code == request.exchange.upper())
    else:
        if not settings.GLOBAL_MARKET_ENABLED:
            q = q.filter(Instrument.exchange_code.in_(settings.operational_exchanges_list))

    total_inst = q.count()
    if request.max_instruments:
        total_inst = min(total_inst, request.max_instruments)

    conditions_dict = request.conditions.dict() if request.conditions else {}

    run = ScannerRun(
        id=str(uuid.uuid4()),
        exchange=request.exchange.upper(),
        timeframe=request.timeframe,
        status="QUEUED",
        conditions=conditions_dict,
        total_instruments=total_inst,
        scanned_instruments=0,
        matched_instruments=0,
        error_count=0,
        provider_source=request.provider or settings.ECHO_DATA_PROVIDER,
        feed_mode="DELAYED" if (request.provider or settings.ECHO_DATA_PROVIDER) == "yfinance" else "REAL_TIME",
        started_at=datetime.now(timezone.utc),
        created_by=user_id,
        error_log=[],
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    # Dispatch to background thread pool
    _SCANNER_EXECUTOR.submit(
        _execute_scanner_run_background,
        run_id=run.id,
        batch_size=request.batch_size,
        max_instruments=request.max_instruments,
        provider_code=request.provider,
    )

    return run


def _execute_scanner_run_background(
    run_id: str,
    batch_size: int = 25,
    max_instruments: Optional[int] = None,
    provider_code: Optional[str] = None,
):
    """Background worker executing bounded, resumable scanner over instrument batches."""
    logger.info(f"Starting background market scan for run {run_id}")
    with SessionLocal() as db:
        run = db.query(ScannerRun).filter(ScannerRun.id == run_id).first()
        if not run:
            logger.error(f"Scanner run {run_id} not found.")
            return

        run.status = "IN_PROGRESS"
        db.commit()

        # Query eligible instruments
        q = db.query(Instrument).filter(
            Instrument.is_active.is_(True),
            Instrument.is_synthetic.is_(False),
        )
        if run.exchange != "ALL":
            q = q.filter(Instrument.exchange_code == run.exchange)
        else:
            if not settings.GLOBAL_MARKET_ENABLED:
                q = q.filter(Instrument.exchange_code.in_(settings.operational_exchanges_list))

        # Checkpoint support for resumption
        if run.checkpoint_instrument_id:
            q = q.filter(Instrument.id > run.checkpoint_instrument_id)

        instruments = q.order_by(Instrument.id.asc()).all()
        if max_instruments:
            instruments = instruments[:max_instruments]

        conds_payload = ScannerConditionsPayload(**run.conditions)

        matched_count = 0
        scanned_count = run.scanned_instruments
        error_count = run.error_count
        error_events = run.error_log or []

        # Process in bounded batches
        for i in range(0, len(instruments), batch_size):
            # Check cancellation request
            db.refresh(run)
            if run.cancel_requested:
                _safe_log_info(f"Cancellation requested for scan {run_id}; halting.")
                run.status = "CANCELLED"
                run.completed_at = datetime.now(timezone.utc)
                db.commit()
                return

            batch = instruments[i : i + batch_size]
            batch_results = []

            for inst in batch:
                try:
                    match_data = evaluate_instrument_conditions(
                        db=db,
                        instrument=inst,
                        timeframe=run.timeframe,
                        conditions=conds_payload,
                        provider_code=provider_code,
                    )
                    scanned_count += 1

                    if match_data:
                        matched_count += 1
                        res = ScannerResult(
                            run_id=run.id,
                            instrument_id=inst.id,
                            symbol=inst.symbol,
                            exchange_code=inst.exchange_code,
                            timeframe=run.timeframe,
                            observation_timestamp=match_data["observation_timestamp"],
                            close_price=float(match_data["close_price"]),
                            change_percent=float(match_data["change_percent"]) if match_data["change_percent"] is not None else None,
                            matched_conditions=match_data["matched_conditions"],
                            indicator_values=match_data["indicator_values"],
                            composite_score=float(match_data["composite_score"]),
                            analogue_matches_count=int(match_data["analogue_matches_count"]),
                            analogue_top_similarity=float(match_data["analogue_top_similarity"]) if match_data["analogue_top_similarity"] is not None else None,
                            analogue_forward_expectation=float(match_data["analogue_forward_expectation"]) if match_data["analogue_forward_expectation"] is not None else None,
                            provider_source=match_data["provider_source"],
                            feed_mode=match_data["feed_mode"],
                        )
                        batch_results.append(res)
                except Exception as exc:
                    error_count += 1
                    _safe_log_warning(f"Error scanning instrument {inst.symbol}: {exc}")
                    error_events.append({"instrument": inst.symbol, "error": str(exc)})

            # Save batch results and checkpoint
            if batch_results:
                db.add_all(batch_results)

            run.scanned_instruments = scanned_count
            run.matched_instruments = matched_count
            run.error_count = error_count
            run.error_log = error_events[:50]  # Cap audit logs
            if batch:
                run.checkpoint_instrument_id = batch[-1].id
            db.commit()

        # Compute deterministic ranking across all results in this run
        all_results = (
            db.query(ScannerResult)
            .filter(ScannerResult.run_id == run.id)
            .order_by(
                desc(ScannerResult.composite_score),
                asc(ScannerResult.symbol),
            )
            .all()
        )
        for rank_idx, r in enumerate(all_results, start=1):
            r.rank = rank_idx

        run.status = "COMPLETED"
        run.completed_at = datetime.now(timezone.utc)
        db.commit()
        _safe_log_info(f"Market scan {run_id} completed successfully with {matched_count} matches.")


def cancel_scanner_run(db: Session, run_id: str) -> ScannerRun:
    """Flag a running market scan for graceful cooperative cancellation."""
    run = db.query(ScannerRun).filter(ScannerRun.id == run_id).first()
    if not run:
        raise ResourceNotFoundException("ScannerRun", run_id)

    if run.status in ["QUEUED", "IN_PROGRESS"]:
        run.cancel_requested = True
        run.status = "CANCELLED"
        run.completed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(run)

    return run


def get_scanner_coverage_report(db: Session) -> ScannerCoverageReport:
    """Generate diagnostic coverage report across imported instruments."""
    instruments = db.query(Instrument).filter(
        Instrument.is_active.is_(True),
        Instrument.is_synthetic.is_(False),
    ).all()
    exchange_counts: Dict[str, int] = {}
    for inst in instruments:
        exchange_counts[inst.exchange_code] = exchange_counts.get(inst.exchange_code, 0) + 1

    latest_run = db.query(ScannerRun).order_by(desc(ScannerRun.created_at)).first()

    return ScannerCoverageReport(
        total_universe=len(instruments),
        exchanges=exchange_counts,
        eligible_daily=len(instruments),  # All active registered instruments eligible for daily backfill
        eligible_intraday=exchange_counts.get("NSE", 0) + exchange_counts.get("BSE", 0),
        insufficient_history_count=0,
        active_provider=settings.ECHO_DATA_PROVIDER,
        feed_status="REAL_TIME" if settings.ECHO_DATA_PROVIDER == "samco" and settings.SAMCO_API_KEY else "DELAYED",
        last_scanned_at=latest_run.created_at if latest_run else None,
    )


def discover_cross_market_analogues(
    db: Session,
    target_instrument_id: int,
    timeframe: str = "1d",
    target_markets: Optional[List[str]] = None,
    min_similarity: float = 0.60,
    top_k: int = 20,
    horizons: Tuple[int, ...] = (1, 5, 10, 20),
) -> CrossMarketAnalogueResponse:
    """Discover comparable historical states across different instruments in the eligible universe.
    
    Guarantees:
    - Zero lookahead bias: every candidate vector uses data strictly up to candidate timestamp.
    - Scale invariance: features normalized across price scales and volatilities.
    - Deoverlapping: greedy non-maximum suppression prevents temporal clustering.
    - True forward returns: calculated strictly after candidate timestamp.
    """
    target_inst = db.query(Instrument).filter(Instrument.id == target_instrument_id).first()
    if not target_inst:
        raise ResourceNotFoundException("Instrument", target_instrument_id)

    # 1. Extract Target Instrument Query Vector
    target_candles = get_instrument_candles(db, target_inst.id, timeframe=timeframe, limit=500)
    target_df = _candles_to_dataframe(target_candles)

    min_required_bars = 50
    if len(target_df) < min_required_bars:
        raise InsufficientHistoryException(target_inst.symbol, len(target_df), min_required_bars)

    _, target_features_df = extract_features_dataframe(target_df, min_bars=min_required_bars)
    query_bar_idx = len(target_df) - 1
    query_ts = target_df["timestamp"].iloc[query_bar_idx].to_pydatetime()
    query_vector_dict = get_feature_vector_at_index(target_features_df, query_bar_idx, CORE_FEATURE_NAMES)
    query_vector_arr = np.array([query_vector_dict[name] for name in CORE_FEATURE_NAMES], dtype=float)

    # 2. Select Eligible Candidate Instruments (Cross-Market)
    q = db.query(Instrument).filter(
        Instrument.is_active.is_(True),
        Instrument.id != target_inst.id,  # Exclude self for purely cross-market discovery
    )
    if target_markets and "ALL" not in [m.upper() for m in target_markets]:
        q = q.filter(Instrument.exchange_code.in_([m.upper() for m in target_markets]))

    candidate_instruments = q.all()

    # Active feature weights
    weights_arr = np.array([DEFAULT_FEATURE_WEIGHTS.get(name, 1.0) for name in CORE_FEATURE_NAMES], dtype=float)

    candidate_records: List[Dict[str, Any]] = []
    total_evaluated_count = 0

    for cand_inst in candidate_instruments:
        cand_candles = get_instrument_candles(db, cand_inst.id, timeframe=timeframe, limit=500)
        cand_df = _candles_to_dataframe(cand_candles)
        if len(cand_df) < min_required_bars:
            continue

        # Lookahead prevention: candidate timestamp must be strictly before query timestamp
        eligible_mask = cand_df["timestamp"] < query_ts
        eligible_indices = cand_df.index[eligible_mask].tolist()
        if not eligible_indices:
            continue

        _, cand_features_df = extract_features_dataframe(cand_df, min_bars=min_required_bars)

        for bar_idx in eligible_indices:
            if bar_idx < min_required_bars - 1:
                continue

            cand_ts = cand_df["timestamp"].iloc[bar_idx].to_pydatetime()
            verify_temporal_precedence(cand_ts, query_ts)

            total_evaluated_count += 1
            row_vals = cand_features_df.iloc[bar_idx][CORE_FEATURE_NAMES].values.astype(float)
            if np.all(np.isnan(row_vals)):
                continue

            candidate_records.append({
                "instrument_id": cand_inst.id,
                "symbol": cand_inst.symbol,
                "exchange_code": cand_inst.exchange_code,
                "bar_index": bar_idx,
                "timestamp": cand_ts,
                "features": row_vals,
                "df_ref": cand_df,
            })

    if not candidate_records:
        return CrossMarketAnalogueResponse(
            target_instrument_id=target_inst.id,
            target_symbol=target_inst.symbol,
            target_exchange=target_inst.exchange_code,
            query_timestamp=query_ts,
            timeframe=timeframe,
            total_candidates_evaluated=0,
            qualifying_matches_count=0,
            independent_matches_count=0,
            matches=[],
            forecast_summary=None,
            provider_source=target_candles.metadata.provider_source,
            feed_mode=target_candles.metadata.data_freshness.upper(),
        )

    # 3. Vectorized Distance & Similarity Calculation
    cand_matrix = np.array([c["features"] for c in candidate_records], dtype=float)
    valid_mask = ~np.isnan(cand_matrix)

    distances = compute_weighted_distance(query_vector_arr, cand_matrix, weights_arr, valid_mask)
    similarities = distance_to_similarity(distances)

    for i, sim in enumerate(similarities):
        candidate_records[i]["similarity_score"] = float(sim)

    # Filter by minimum similarity
    qualifying = [c for c in candidate_records if c["similarity_score"] >= min_similarity]

    # 4. De-overlap candidates to ensure independence
    independent_candidates = deoverlap_candidates(qualifying, deoverlap_window_bars=5)

    # Limit to top_k
    top_candidates = independent_candidates[:top_k]

    # 5. Compute forward outcomes strictly after candidate timestamp
    final_matches: List[CrossMarketMatch] = []
    forward_returns_by_horizon: Dict[int, List[float]] = {h: [] for h in horizons}

    for c in top_candidates:
        fwd_rets, _, _ = compute_candidate_forward_outcomes(
            df=c["df_ref"],
            candidate_bar_idx=c["bar_index"],
            horizons=horizons,
        )
        for h_str, ret in fwd_rets.items():
            if ret is not None:
                forward_returns_by_horizon[int(h_str)].append(ret)

        outcomes_str_keys = {k: round(v, 4) for k, v in fwd_rets.items() if v is not None}

        match_obj = CrossMarketMatch(
            candidate_id=str(uuid.uuid4()),
            source_instrument_id=c["instrument_id"],
            source_symbol=c["symbol"],
            source_exchange=c["exchange_code"],
            candidate_timestamp=c["timestamp"],
            similarity_score=round(c["similarity_score"], 4),
            is_independent=c.get("is_independent", True),
            subsequent_outcomes=outcomes_str_keys,
        )
        final_matches.append(match_obj)

    # Forecast summary
    candidate_dicts = [
        {
            "is_independent": m.is_independent,
            "forward_returns": m.subsequent_outcomes,
            "max_favourable_excursion": {},
            "max_adverse_excursion": {},
        }
        for m in final_matches
    ]
    forecast_stats = {}
    for h in horizons:
        stats = compute_horizon_statistics(candidate_dicts, horizon=h)
        if stats.sample_size >= 3:
            forecast_stats[str(h)] = stats.dict() if hasattr(stats, "dict") else stats.model_dump()

    return CrossMarketAnalogueResponse(
        target_instrument_id=target_inst.id,
        target_symbol=target_inst.symbol,
        target_exchange=target_inst.exchange_code,
        query_timestamp=query_ts,
        timeframe=timeframe,
        total_candidates_evaluated=total_evaluated_count,
        qualifying_matches_count=len(qualifying),
        independent_matches_count=sum(1 for m in final_matches if m.is_independent),
        matches=final_matches,
        forecast_summary=forecast_stats if forecast_stats else None,
        provider_source=target_candles.metadata.provider_source,
        feed_mode=target_candles.metadata.data_freshness.upper(),
    )
