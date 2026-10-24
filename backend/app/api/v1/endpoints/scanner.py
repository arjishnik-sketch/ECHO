"""Market Scanner and Cross-Market Analogue Discovery API Endpoints."""

import logging
from typing import Optional, List
from fastapi import APIRouter, Depends, Query, Path
from sqlalchemy.orm import Session
from sqlalchemy import desc, asc

from backend.app.db.session import get_db
from backend.app.core.security import require_role, AuthContext
from backend.app.core.errors import ResourceNotFoundException
from backend.app.models.scanner import ScannerRun, ScannerResult
from backend.app.schemas.scanner import (
    ScannerRunCreateRequest,
    ScannerRunRead,
    ScannerResultRead,
    ScannerResultsListResponse,
    ScannerCoverageReport,
    CrossMarketAnalogueResponse,
)
from backend.app.scanner.service import (
    create_scanner_run,
    cancel_scanner_run,
    get_scanner_coverage_report,
    discover_cross_market_analogues,
)

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post(
    "/scanner/runs",
    response_model=ScannerRunRead,
    summary="Create Bounded Market Scan Run",
    description="Trigger an asynchronous bounded market scan across the imported universe with configurable condition filters.",
)
def create_run(
    request: ScannerRunCreateRequest,
    db: Session = Depends(get_db),
    user: AuthContext = Depends(require_role("analyst")),
) -> ScannerRunRead:
    role_str = user.role.value if hasattr(user.role, "value") else str(user.role)
    return create_scanner_run(db, request, user_id=role_str)


@router.get(
    "/scanner/runs",
    response_model=List[ScannerRunRead],
    summary="List Recent Scanner Runs",
    description="Retrieve recent scanner executions with progress and execution audit telemetry.",
)
def list_runs(
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: AuthContext = Depends(require_role("viewer")),
) -> List[ScannerRunRead]:
    runs = db.query(ScannerRun).order_by(desc(ScannerRun.created_at)).limit(limit).all()
    return runs


@router.get(
    "/scanner/runs/{run_id}",
    response_model=ScannerRunRead,
    summary="Get Scanner Run Details",
    description="Retrieve status, progress, checkpointing and errors for a specific scan execution.",
)
def get_run(
    run_id: str = Path(..., description="Unique scanner run identifier"),
    db: Session = Depends(get_db),
    user: AuthContext = Depends(require_role("viewer")),
) -> ScannerRunRead:
    run = db.query(ScannerRun).filter(ScannerRun.id == run_id).first()
    if not run:
        raise ResourceNotFoundException("ScannerRun", run_id)
    return run


@router.post(
    "/scanner/runs/{run_id}/cancel",
    response_model=ScannerRunRead,
    summary="Cancel In-Progress Scan",
    description="Gracefully request cancellation of an active or queued scanner run.",
)
def cancel_run(
    run_id: str = Path(..., description="Unique scanner run identifier"),
    db: Session = Depends(get_db),
    user: AuthContext = Depends(require_role("analyst")),
) -> ScannerRunRead:
    return cancel_scanner_run(db, run_id)


@router.get(
    "/scanner/results",
    response_model=ScannerResultsListResponse,
    summary="Get Paginated Scan Results",
    description="Retrieve ranked and filterable market scanner matches with indicator values and condition tags.",
)
def list_results(
    run_id: Optional[str] = Query(None, description="Scanner run ID (defaults to latest active/completed run if omitted)"),
    condition: Optional[str] = Query(None, description="Filter by condition tag (e.g. RSI_OVERSOLD, BREAKOUT_20D_HIGH, VOLUME_SPIKE)"),
    min_score: Optional[float] = Query(None, ge=0.0, le=100.0, description="Minimum composite ranking score"),
    exchange: Optional[str] = Query(None, description="Filter by exchange code (e.g. NSE, BSE, NASDAQ, NYSE)"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=200, description="Items per page"),
    db: Session = Depends(get_db),
    user: AuthContext = Depends(require_role("viewer")),
) -> ScannerResultsListResponse:
    # Resolve target run ID
    if not run_id:
        latest = db.query(ScannerRun).order_by(desc(ScannerRun.created_at)).first()
        if not latest:
            return ScannerResultsListResponse(
                total=0,
                page=page,
                page_size=page_size,
                run_id="",
                results=[],
                ranking_breakdown={},
            )
        target_run_id = latest.id
    else:
        target_run_id = run_id

    q = db.query(ScannerResult).filter(ScannerResult.run_id == target_run_id)

    if exchange:
        q = q.filter(ScannerResult.exchange_code == exchange.upper())

    if min_score is not None:
        q = q.filter(ScannerResult.composite_score >= min_score)

    all_matches = q.all()

    # Apply tag filter in-memory if requested (stored as JSON array)
    if condition:
        tag_upper = condition.upper()
        filtered = [r for r in all_matches if any(tag_upper in t.upper() for t in (r.matched_conditions or []))]
    else:
        filtered = all_matches

    # Calculate ranking breakdown by primary condition category
    breakdown: dict = {
        "trend_matches": 0,
        "momentum_matches": 0,
        "volume_matches": 0,
        "volatility_matches": 0,
        "breakout_matches": 0,
        "analogue_matches": 0,
    }
    for r in all_matches:
        for t in (r.matched_conditions or []):
            tu = t.upper()
            if "SMA" in tu or "ALIGNMENT" in tu or "CROSS" in tu and "MACD" not in tu and "RSI" not in tu:
                breakdown["trend_matches"] += 1
            if "RSI" in tu or "MACD" in tu or "MOMENTUM" in tu:
                breakdown["momentum_matches"] += 1
            if "VOLUME" in tu:
                breakdown["volume_matches"] += 1
            if "VOLATILITY" in tu:
                breakdown["volatility_matches"] += 1
            if "BREAK" in tu:
                breakdown["breakout_matches"] += 1
            if "ANALOGUE" in tu:
                breakdown["analogue_matches"] += 1

    total_count = len(filtered)
    # Sort deterministically: composite_score DESC, rank ASC, symbol ASC
    sorted_res = sorted(
        filtered,
        key=lambda r: (
            -float(r.composite_score or 0.0),
            r.rank or 999999,
            r.symbol,
        ),
    )

    offset = (page - 1) * page_size
    paged = sorted_res[offset : offset + page_size]

    return ScannerResultsListResponse(
        total=total_count,
        page=page,
        page_size=page_size,
        run_id=target_run_id,
        results=paged,
        ranking_breakdown=breakdown,
    )


@router.get(
    "/scanner/coverage",
    response_model=ScannerCoverageReport,
    summary="Get Scanner Universe Coverage",
    description="Operational diagnostic report on universe size, daily vs intraday availability, and provider status.",
)
def get_coverage(
    db: Session = Depends(get_db),
    user: AuthContext = Depends(require_role("viewer")),
) -> ScannerCoverageReport:
    return get_scanner_coverage_report(db)


@router.get(
    "/analogues/cross-market",
    response_model=CrossMarketAnalogueResponse,
    summary="Discover Cross-Market Historical Analogues",
    description="Discover scale-invariant historical pattern matches across peer instruments in the universe with outcome distributions.",
)
def get_cross_market_analogues(
    instrument_id: int = Query(..., description="Target instrument identifier"),
    timeframe: str = Query("1d", description="Timeframe: 1d"),
    target_markets: Optional[List[str]] = Query(None, description="Target markets to search (e.g. NSE, BSE, NASDAQ, NYSE, ALL)"),
    min_similarity: float = Query(0.60, ge=0.1, le=1.0, description="Minimum similarity score threshold"),
    top_k: int = Query(20, ge=1, le=100, description="Maximum independent candidates to return"),
    db: Session = Depends(get_db),
    user: AuthContext = Depends(require_role("analyst")),
) -> CrossMarketAnalogueResponse:
    return discover_cross_market_analogues(
        db=db,
        target_instrument_id=instrument_id,
        timeframe=timeframe,
        target_markets=target_markets,
        min_similarity=min_similarity,
        top_k=top_k,
    )
