"""Continuous prospective prediction validation and ledger API endpoints."""

import logging
from typing import Optional, List
from fastapi import APIRouter, Depends, Query, Path
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.core.security import require_role, AuthContext
from backend.app.core.errors import ResourceNotFoundException
from backend.app.schemas.prediction_ledger import (
    PredictionCreateRequest,
    PredictionBatchCreateRequest,
    PredictionRead,
    PredictionListResponse,
    EvaluationTriggerRequest,
    EvaluationRunResult,
    ValidationMetricsSummary,
    EngineVersionComparison,
    EvaluatorHealthStatus,
)
from backend.app.services.prediction_service import (
    create_prospective_prediction,
    batch_create_universe_predictions,
    list_predictions,
    get_prediction_by_id,
)
from backend.app.services.evaluator_service import (
    evaluate_pending_predictions,
    get_evaluator_health,
)
from backend.app.services.validation_metrics_service import (
    compute_validation_metrics,
    compare_engine_versions,
)

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post(
    "/predictions",
    response_model=PredictionRead,
    summary="Create Prospective Prediction",
    description="Generate and record a prospective forecast with an immutable cryptographic audit snapshot.",
)
def create_prediction(
    request: PredictionCreateRequest,
    db: Session = Depends(get_db),
    user: AuthContext = Depends(require_role("analyst")),
) -> PredictionRead:
    role_str = user.role.value if hasattr(user.role, "value") else str(user.role)
    record = create_prospective_prediction(db, request, created_by=role_str)
    return PredictionRead.model_validate(record)


@router.post(
    "/predictions/batch",
    response_model=List[PredictionRead],
    summary="Batch Create Universe Prospective Predictions",
    description="Record prospective forecasts across all eligible active instruments in the universe.",
)
def batch_create_predictions(
    request: PredictionBatchCreateRequest,
    db: Session = Depends(get_db),
    user: AuthContext = Depends(require_role("analyst")),
) -> List[PredictionRead]:
    role_str = user.role.value if hasattr(user.role, "value") else str(user.role)
    records = batch_create_universe_predictions(db, request, created_by=role_str)
    return [PredictionRead.model_validate(r) for r in records]


@router.get(
    "/predictions",
    response_model=PredictionListResponse,
    summary="List Prediction Ledger Records",
    description="Query filterable, paginated prospective forecasts and evaluation states.",
)
def get_predictions(
    instrument_id: Optional[int] = Query(None, description="Filter by instrument ID"),
    symbol: Optional[str] = Query(None, description="Filter by symbol"),
    exchange: Optional[str] = Query(None, description="Filter by exchange"),
    horizon: Optional[str] = Query(None, description="Filter by horizon ('15m', '1h', '1d')"),
    status: Optional[str] = Query(None, description="Filter by status ('PENDING', 'EVALUATED', 'EXPIRED', 'FAILED')"),
    engine_version: Optional[str] = Query(None, description="Filter by engine rule version"),
    limit: int = Query(50, ge=1, le=200, description="Items per page"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    db: Session = Depends(get_db),
    user: AuthContext = Depends(require_role("viewer")),
) -> PredictionListResponse:
    return list_predictions(
        db=db,
        instrument_id=instrument_id,
        symbol=symbol,
        exchange=exchange,
        horizon=horizon,
        status=status,
        engine_version=engine_version,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/predictions/{prediction_id}",
    response_model=PredictionRead,
    summary="Get Prediction Detail & Provenance",
    description="Retrieve complete immutable audit snapshot, input data hash, and evaluation outcome.",
)
def get_prediction(
    prediction_id: str = Path(..., description="Unique prediction identifier (UUID)"),
    db: Session = Depends(get_db),
    user: AuthContext = Depends(require_role("viewer")),
) -> PredictionRead:
    record = get_prediction_by_id(db, prediction_id)
    if not record:
        raise ResourceNotFoundException("PredictionRecord", prediction_id)
    return PredictionRead.model_validate(record)


@router.post(
    "/predictions/evaluate",
    response_model=EvaluationRunResult,
    summary="Trigger Prospective Outcome Evaluation",
    description="Idempotently evaluate pending forecasts whose horizon has elapsed and finalized candles are available.",
)
def trigger_evaluation(
    request: EvaluationTriggerRequest = EvaluationTriggerRequest(),
    db: Session = Depends(get_db),
    user: AuthContext = Depends(require_role("analyst")),
) -> EvaluationRunResult:
    return evaluate_pending_predictions(
        db=db,
        batch_size=request.batch_size,
        timeout_days=request.timeout_days,
    )


@router.get(
    "/predictions/metrics/summary",
    response_model=ValidationMetricsSummary,
    summary="Get Prospective Validation Performance Metrics",
    description="Aggregated directional accuracy, Wilson confidence intervals, baseline comparisons, and score bucket analysis.",
)
def get_validation_metrics(
    horizon: Optional[str] = Query(None, description="Filter by horizon"),
    exchange: Optional[str] = Query(None, description="Filter by exchange"),
    engine_version: Optional[str] = Query(None, description="Filter by engine version"),
    db: Session = Depends(get_db),
    user: AuthContext = Depends(require_role("viewer")),
) -> ValidationMetricsSummary:
    return compute_validation_metrics(
        db=db,
        horizon=horizon,
        exchange=exchange,
        engine_version=engine_version,
    )


@router.get(
    "/predictions/metrics/versions",
    response_model=List[EngineVersionComparison],
    summary="Compare Engine Rule Versions",
    description="Comparative prospective performance breakdown across engine versions on identical cohorts.",
)
def get_engine_version_comparison(
    db: Session = Depends(get_db),
    user: AuthContext = Depends(require_role("viewer")),
) -> List[EngineVersionComparison]:
    return compare_engine_versions(db)


@router.get(
    "/predictions/evaluator/health",
    response_model=EvaluatorHealthStatus,
    summary="Get Evaluator Pipeline Health",
    description="Inspect pending evaluations backlog, overdue counts, and pipeline status.",
)
def get_health(
    db: Session = Depends(get_db),
    user: AuthContext = Depends(require_role("viewer")),
) -> EvaluatorHealthStatus:
    return get_evaluator_health(db)
