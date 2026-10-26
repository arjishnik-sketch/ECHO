"""Historical Analogue Engine API Endpoints."""

from datetime import datetime
from typing import Optional, Tuple
from fastapi import APIRouter, Depends, Query, Path
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.analogue.schemas import (
    FeatureAnalysisResponse,
    AnalogueSearchResponse,
    ForecastResponse,
    MultiHorizonEnvelopesResponse,
)
from backend.app.analogue.service import (
    get_instrument_analysis,
    search_analogues,
    get_analogue_run_by_id,
    get_research_envelopes,
)
from backend.app.core.security import require_role
from backend.app.core.errors import InvalidParameterException

router = APIRouter()


def _parse_horizons(horizons_str: str) -> Tuple[int, ...]:
    """Parse comma-separated horizons string into integer tuple."""
    try:
        parts = [int(h.strip()) for h in horizons_str.split(",") if h.strip()]
        for p in parts:
            if p <= 0:
                raise ValueError()
        return tuple(parts) if parts else (1, 5, 10, 20)
    except Exception:
        raise InvalidParameterException("horizons", f"Expected comma-separated positive integers, got '{horizons_str}'")


@router.get(
    "/instruments/{instrument_id}/analysis",
    response_model=FeatureAnalysisResponse,
    summary="Get Current Market State Features",
    description="Extract normalized, scale-invariant features for an instrument at query timestamp.",
)
def get_analysis(
    instrument_id: int = Path(..., description="Unique instrument identifier"),
    timeframe: str = Query("1d", description="Candle timeframe ('1d', '1h', '15m')"),
    as_of: Optional[datetime] = Query(None, description="Optional historical cut-off timestamp in UTC (ISO 8601)"),
    db: Session = Depends(get_db),
) -> FeatureAnalysisResponse:
    return get_instrument_analysis(
        db=db,
        instrument_id=instrument_id,
        timeframe=timeframe,
        as_of=as_of,
    )


@router.get(
    "/instruments/{instrument_id}/analogues",
    response_model=AnalogueSearchResponse,
    summary="Search Historical Analogues",
    description=(
        "Retrieve historically similar market conditions, calculate similarity scores, "
        "apply temporal de-overlapping, and extract forward returns at specified horizons."
    ),
)
def get_analogues(
    instrument_id: int = Path(..., description="Unique instrument identifier"),
    timeframe: str = Query("1d", description="Candle timeframe ('1d', '1h', '15m')"),
    as_of: Optional[datetime] = Query(None, description="Optional query timestamp in UTC (ISO 8601)"),
    cross_instrument: bool = Query(False, description="Whether to search across other eligible instruments in universe"),
    min_similarity: float = Query(0.60, ge=0.0, le=1.0, description="Minimum similarity threshold (0.0 - 1.0)"),
    top_k: int = Query(20, ge=1, le=200, description="Maximum number of analogue matches to return"),
    horizons: str = Query("1,5,10,20", description="Comma-separated forward outcome horizons in bars"),
    deoverlap_window: int = Query(5, ge=0, le=50, description="Minimum separation window in bars for independent matches"),
    db: Session = Depends(get_db),
) -> AnalogueSearchResponse:
    parsed_horizons = _parse_horizons(horizons)
    search_res, _, _ = search_analogues(
        db=db,
        instrument_id=instrument_id,
        timeframe=timeframe,
        as_of=as_of,
        cross_instrument=cross_instrument,
        min_similarity=min_similarity,
        top_k=top_k,
        horizons=parsed_horizons,
        deoverlap_window=deoverlap_window,
    )
    return search_res


@router.get(
    "/instruments/{instrument_id}/forecast",
    response_model=ForecastResponse,
    summary="Get Historical Analogue Forecast",
    description=(
        "Derive empirical outcome distributions (mean, median, quantiles, positive outcome frequency, "
        "and Wilson confidence intervals) across independent historical matches."
    ),
)
def get_forecast(
    instrument_id: int = Path(..., description="Unique instrument identifier"),
    timeframe: str = Query("1d", description="Candle timeframe ('1d', '1h', '15m')"),
    as_of: Optional[datetime] = Query(None, description="Optional query timestamp in UTC (ISO 8601)"),
    cross_instrument: bool = Query(False, description="Whether to include cross-instrument candidates"),
    min_similarity: float = Query(0.60, ge=0.0, le=1.0, description="Minimum similarity threshold (0.0 - 1.0)"),
    top_k: int = Query(20, ge=1, le=200, description="Maximum number of analogue matches to consider"),
    horizons: str = Query("1,5,10,20", description="Comma-separated forward outcome horizons in bars"),
    deoverlap_window: int = Query(5, ge=0, le=50, description="Minimum separation window in bars for independent matches"),
    db: Session = Depends(get_db),
) -> ForecastResponse:
    parsed_horizons = _parse_horizons(horizons)
    _, forecast_res, _ = search_analogues(
        db=db,
        instrument_id=instrument_id,
        timeframe=timeframe,
        as_of=as_of,
        cross_instrument=cross_instrument,
        min_similarity=min_similarity,
        top_k=top_k,
        horizons=parsed_horizons,
        deoverlap_window=deoverlap_window,
    )
    return forecast_res


@router.get(
    "/analogues/{run_id}",
    summary="Get Stored Analogue Run by ID",
    description="Retrieve a persisted historical analogue search run and forecast payload.",
)
def get_analogue_run(
    run_id: str = Path(..., description="Unique AnalogueRun identifier UUID"),
    db: Session = Depends(get_db),
):
    return get_analogue_run_by_id(db=db, run_id=run_id)


@router.get(
    "/instruments/{instrument_id}/research-envelopes",
    response_model=MultiHorizonEnvelopesResponse,
    summary="Get Multi-Horizon Research Envelopes",
    description=(
        "RESEARCH ONLY — HISTORICAL ANALOGUE DISTRIBUTION. "
        "Exposes empirical 5-day and 10-day P10, P50, and P90 return envelopes derived from historical analogue matches. "
        "Enforces zero-lookahead precedence, de-overlapping, and small-sample withholding."
    ),
)
def get_envelopes(
    instrument_id: int = Path(..., description="Unique instrument identifier"),
    timeframe: str = Query("1d", description="Candle timeframe ('1d', '1h', '15m')"),
    as_of: Optional[datetime] = Query(None, description="Optional query cut-off timestamp in UTC (ISO 8601)"),
    cross_instrument: bool = Query(True, description="Whether to include cross-instrument candidates (default True for robust sample density)"),
    min_similarity: float = Query(0.55, ge=0.0, le=1.0, description="Minimum similarity threshold (0.0 - 1.0)"),
    top_k: int = Query(15, ge=1, le=200, description="Maximum number of analogue matches to consider"),
    deoverlap_window: int = Query(5, ge=0, le=50, description="Minimum separation window in bars for independent matches"),
    horizons: str = Query("5,10", description="Comma-separated forward outcome horizons in bars (default '5,10')"),
    db: Session = Depends(get_db),
    _auth = Depends(require_role("viewer")),
) -> MultiHorizonEnvelopesResponse:
    parsed_horizons = _parse_horizons(horizons)
    return get_research_envelopes(
        db=db,
        instrument_id=instrument_id,
        timeframe=timeframe,
        as_of=as_of,
        cross_instrument=cross_instrument,
        min_similarity=min_similarity,
        top_k=top_k,
        deoverlap_window=deoverlap_window,
        horizons=parsed_horizons,
    )

