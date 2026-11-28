"""Universe Ingestion and Historical Backfill API Endpoints."""

import logging
from typing import Optional
from fastapi import APIRouter, Depends, Query, Path, BackgroundTasks
from sqlalchemy.orm import Session
from sqlalchemy import func

from backend.app.db.session import get_db
from backend.app.core.config import settings
from backend.app.core.security import require_role
from backend.app.core.errors import ResourceNotFoundException
from backend.app.models.instrument import Instrument
from backend.app.models.universe import UniverseImportRun, InstrumentBackfillStatus, UniverseJob
from backend.app.schemas.universe import (
    UniverseStatusResponse,
    UniverseImportRequest,
    UniverseImportRunRead,
    UniverseBackfillRequest,
    UniverseJobRead,
    UniverseJobListResponse,
)
from backend.app.services.universe_import_service import UniverseImportService
from backend.app.services.backfill_service import BackfillService
from backend.app.providers.factory import get_data_provider

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get(
    "/universe/status",
    response_model=UniverseStatusResponse,
    summary="Get Universe Ingestion & Backfill Status",
    description="Inspect instrument counts by exchange, sync states, and provider readiness.",
)
def get_universe_status(
    db: Session = Depends(get_db),
    _auth=Depends(require_role("viewer")),
) -> UniverseStatusResponse:
    total_inst = db.query(Instrument).filter(Instrument.is_synthetic.is_(False)).count()
    nse_inst = db.query(Instrument).filter(Instrument.exchange_code == "NSE", Instrument.is_synthetic.is_(False)).count()
    bse_inst = db.query(Instrument).filter(Instrument.exchange_code == "BSE", Instrument.is_synthetic.is_(False)).count()
    global_inst = db.query(Instrument).filter(Instrument.exchange_code.in_(["NASDAQ", "NYSE", "AMEX"]), Instrument.is_synthetic.is_(False)).count()
    active_inst = db.query(Instrument).filter(Instrument.is_active.is_(True), Instrument.is_synthetic.is_(False)).count()

    # Backfill metrics from instrument_backfill_status
    indexed_cnt = db.query(InstrumentBackfillStatus).filter(InstrumentBackfillStatus.status == "SYNCED").count()
    failed_cnt = db.query(InstrumentBackfillStatus).filter(InstrumentBackfillStatus.status == "FAILED").count()
    empty_cnt = db.query(InstrumentBackfillStatus).filter(InstrumentBackfillStatus.status == "EMPTY").count()
    
    # Instruments without backfill status record or status == 'PENDING'
    tracked_ids_subq = db.query(InstrumentBackfillStatus.instrument_id).scalar_subquery()
    untracked_cnt = db.query(Instrument).filter(Instrument.id.notin_(tracked_ids_subq)).count()
    pending_records = db.query(InstrumentBackfillStatus).filter(InstrumentBackfillStatus.status == "PENDING").count()
    pending_cnt = untracked_cnt + pending_records

    # Latest runs
    latest_import = db.query(UniverseImportRun).order_by(UniverseImportRun.started_at.desc()).first()
    latest_job = db.query(UniverseJob).order_by(UniverseJob.created_at.desc()).first()

    # Provider Readiness
    provider = get_data_provider()
    diag = provider.diagnose_connectivity()

    return UniverseStatusResponse(
        total_instruments=total_inst,
        nse_instruments=nse_inst,
        bse_instruments=bse_inst,
        global_instruments=global_inst,
        active_instruments=active_inst,
        indexed_count=indexed_cnt,
        pending_count=pending_cnt,
        failed_count=failed_cnt,
        empty_count=empty_cnt,
        latest_import_run=UniverseImportRunRead.model_validate(latest_import) if latest_import else None,
        latest_backfill_job=UniverseJobRead.model_validate(latest_job) if latest_job else None,
        active_provider=settings.ECHO_DATA_PROVIDER,
        provider_readiness={
            "provider_id": diag.provider_id,
            "feed_status": diag.feed_status.value,
            "credentials_present": diag.credentials_present,
            "authenticated": diag.authenticated,
            "auth_prerequisites": diag.auth_prerequisites,
            "rate_limits": diag.rate_limits,
        },
    )


@router.post(
    "/universe/import",
    response_model=UniverseImportRunRead,
    summary="Import Instrument Master",
    description="Ingest and deduplicate instruments from the official Samco ScripMaster CSV.",
)
def import_universe(
    payload: UniverseImportRequest,
    db: Session = Depends(get_db),
    auth_ctx=Depends(require_role("admin")),
) -> UniverseImportRunRead:
    caller = auth_ctx.role if hasattr(auth_ctx, "role") else "admin"
    run_record = UniverseImportService.import_scrip_master(
        db=db,
        source=payload.source,
        target_exchange=payload.exchange,
        max_records=payload.max_records,
        created_by=caller,
    )
    return UniverseImportRunRead.model_validate(run_record)


@router.post(
    "/universe/backfill",
    response_model=UniverseJobRead,
    summary="Queue Historical Candle Backfill",
    description="Enqueue a bounded, resumable background backfill job for historical OHLCV candles.",
)
def queue_backfill(
    payload: UniverseBackfillRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    auth_ctx=Depends(require_role("admin")),
) -> UniverseJobRead:
    caller = auth_ctx.role if hasattr(auth_ctx, "role") else "admin"

    job = BackfillService.create_backfill_job(
        db=db,
        exchange=payload.exchange,
        timeframe=payload.timeframe,
        provider_code=payload.provider,
        start_date=payload.start_date,
        end_date=payload.end_date,
        batch_size=payload.batch_size,
        created_by=caller,
    )

    # Queue background processing
    background_tasks.add_task(BackfillService.run_backfill_job, job.id)

    return UniverseJobRead.model_validate(job)


@router.get(
    "/universe/jobs",
    response_model=UniverseJobListResponse,
    summary="List Universe Jobs",
    description="List recent universe background jobs with checkpoints and status.",
)
def list_jobs(
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _auth=Depends(require_role("viewer")),
) -> UniverseJobListResponse:
    total = db.query(UniverseJob).count()
    items = db.query(UniverseJob).order_by(UniverseJob.created_at.desc()).limit(limit).all()
    return UniverseJobListResponse(
        total=total,
        items=[UniverseJobRead.model_validate(j) for j in items],
    )


@router.get(
    "/universe/jobs/{job_id}",
    response_model=UniverseJobRead,
    summary="Get Job Details",
    description="Retrieve progress, checkpoint instrument, and error status of a universe job.",
)
def get_job(
    job_id: str = Path(..., description="Unique job identifier"),
    db: Session = Depends(get_db),
    _auth=Depends(require_role("viewer")),
) -> UniverseJobRead:
    job = db.query(UniverseJob).filter(UniverseJob.id == job_id).first()
    if not job:
        raise ResourceNotFoundException("UniverseJob", job_id)
    return UniverseJobRead.model_validate(job)
