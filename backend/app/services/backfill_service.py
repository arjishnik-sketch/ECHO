"""Resumable Historical Backfill Service for ECHO Intelligence.

Orchestrates bounded, resumable historical OHLCV candle ingestion with checkpointing,
provider rate-limiting, exponential backoff, dead-letter recording, and OHLCV invariant validation.
"""

import logging
import random
import time
import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session

from backend.app.db.session import SessionLocal
from backend.app.models.instrument import Instrument
from backend.app.models.candle import OHLCVCandle
from backend.app.models.universe import UniverseJob, InstrumentBackfillStatus
from backend.app.providers.factory import get_data_provider
from backend.app.services.candle_service import upsert_candles
from backend.app.schemas.candle import CandleData

logger = logging.getLogger(__name__)


class BackfillService:
    """Bounded, checkpoint-resumable historical candle backfill engine."""

    @staticmethod
    def validate_ohlcv_invariants(candles: List[CandleData]) -> List[CandleData]:
        """Verify mathematical OHLCV invariants, non-NaN positive prices, and ascending temporal ordering."""
        import math
        if not candles:
            return []

        validated: List[CandleData] = []
        last_ts: Optional[datetime] = None

        for c in candles:
            # Check for non-null, non-NaN, positive prices
            prices = [c.open, c.high, c.low, c.close]
            if any(p is None or math.isnan(p) or math.isinf(p) or p <= 0 for p in prices):
                logger.warning(f"Invalid non-positive or NaN price rejected at {c.timestamp}: O={c.open}, H={c.high}, L={c.low}, C={c.close}")
                continue

            # Mathematical invariants
            if c.high < c.low:
                logger.warning(f"Invalid candle rejected: High ({c.high}) < Low ({c.low}) at {c.timestamp}")
                continue
            if c.high < c.open or c.high < c.close:
                logger.warning(f"Invalid candle rejected: High ({c.high}) < Open/Close at {c.timestamp}")
                continue
            if c.low > c.open or c.low > c.close:
                logger.warning(f"Invalid candle rejected: Low ({c.low}) > Open/Close at {c.timestamp}")
                continue
            if c.volume < 0:
                logger.warning(f"Invalid candle rejected: Volume ({c.volume}) < 0 at {c.timestamp}")
                continue

            # Strict ascending timestamp ordering & duplicate timestamp rejection
            if last_ts is not None and c.timestamp <= last_ts:
                logger.warning(f"Non-ascending timestamp rejected: {c.timestamp} <= {last_ts}")
                continue

            last_ts = c.timestamp
            validated.append(c)

        return validated

    @classmethod
    def create_backfill_job(
        cls,
        db: Session,
        exchange: str = "NSE",
        timeframe: str = "1d",
        provider_code: str = "samco",
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        batch_size: int = 50,
        created_by: str = "admin",
    ) -> UniverseJob:
        """Register a new backfill job in the database with checkpoint state."""
        exc = exchange.strip().upper()
        if exc not in ["NSE", "BSE", "ALL"]:
            raise ValueError(f"Invalid exchange '{exchange}'. Supported: NSE, BSE, ALL")

        job_id = f"job_{uuid.uuid4().hex[:12]}"
        now_utc = datetime.now(timezone.utc)

        # Count candidate instruments
        q = db.query(Instrument).filter(Instrument.is_active.is_(True))
        if exc != "ALL":
            q = q.filter(Instrument.exchange_code == exc)
        total_inst = q.count()

        job = UniverseJob(
            id=job_id,
            job_type="backfill_history",
            provider=provider_code,
            exchange=exc,
            timeframe=timeframe,
            start_date=start_date or (now_utc - timedelta(days=365)),
            end_date=end_date or now_utc,
            batch_size=batch_size,
            status="QUEUED",
            total_instruments=total_inst,
            processed_instruments=0,
            failed_instruments=0,
            checkpoint_instrument_id=None,
            created_at=now_utc,
            updated_at=now_utc,
            created_by=created_by,
        )
        db.add(job)
        db.commit()
        db.refresh(job)

        logger.info(f"Created backfill job [{job_id}] for {exc} {timeframe} across {total_inst} instruments.")
        return job

    @classmethod
    def run_backfill_job(cls, job_id: str) -> None:
        """Execute or resume a backfill job in bounded batches."""
        db: Session = SessionLocal()
        try:
            job = db.query(UniverseJob).filter(UniverseJob.id == job_id).first()
            if not job:
                logger.error(f"Backfill job [{job_id}] not found.")
                return

            if job.status in ["COMPLETED", "CANCELLED"]:
                logger.info(f"Backfill job [{job_id}] already {job.status}. Skipping.")
                return

            job.status = "IN_PROGRESS"
            job.updated_at = datetime.now(timezone.utc)
            db.commit()

            # 1. Provider Readiness & Credential Verification
            try:
                provider = get_data_provider(job.provider)
            except Exception as e:
                job.status = "FAILED"
                job.error_message = f"Invalid provider '{job.provider}': {str(e)}"
                job.updated_at = datetime.now(timezone.utc)
                db.commit()
                return

            diag = provider.diagnose_connectivity()
            # If provider requires credentials and they are absent, fail safely with clear diagnostic
            if not diag.credentials_present and job.provider in ["samco", "breeze"]:
                job.status = "FAILED"
                job.error_message = (
                    f"Provider '{job.provider}' credentials absent in environment. "
                    f"Cannot run real backfill without valid credentials. Error: {diag.error_message}"
                )
                job.updated_at = datetime.now(timezone.utc)
                db.commit()
                logger.warning(f"Backfill job [{job_id}] aborted: {job.error_message}")
                return

            # 2. Query instruments honoring resumption checkpoint
            q = db.query(Instrument).filter(Instrument.is_active.is_(True))
            if job.exchange != "ALL":
                q = q.filter(Instrument.exchange_code == job.exchange)

            if job.checkpoint_instrument_id is not None:
                q = q.filter(Instrument.id > job.checkpoint_instrument_id)

            instruments_to_process = q.order_by(Instrument.id.asc()).limit(job.batch_size).all()

            if not instruments_to_process:
                job.status = "COMPLETED"
                job.updated_at = datetime.now(timezone.utc)
                db.commit()
                logger.info(f"Backfill job [{job_id}] finished: All instruments processed.")
                return

            # Rate throttling parameters per provider
            base_sleep = 0.15 if job.provider == "samco" else 0.50

            for inst in instruments_to_process:
                # Find or create per-instrument backfill status
                status_rec = (
                    db.query(InstrumentBackfillStatus)
                    .filter(
                        InstrumentBackfillStatus.instrument_id == inst.id,
                        InstrumentBackfillStatus.timeframe == job.timeframe,
                    )
                    .first()
                )
                if not status_rec:
                    status_rec = InstrumentBackfillStatus(
                        instrument_id=inst.id,
                        timeframe=job.timeframe,
                        requested_start=job.start_date,
                        requested_end=job.end_date,
                        provider_source=job.provider,
                        status="SYNCING",
                        retry_count=0,
                        updated_at=datetime.now(timezone.utc),
                    )
                    db.add(status_rec)
                    db.commit()

                # Attempt historical fetch with exponential backoff on HTTP 429
                success = False
                candles: List[CandleData] = []
                max_retries = 3

                for attempt in range(max_retries):
                    try:
                        time.sleep(base_sleep + random.uniform(0.01, 0.05))
                        candles = provider.get_historical_candles(
                            symbol=inst.symbol,
                            exchange=inst.exchange_code,
                            timeframe=job.timeframe,
                            start_date=job.start_date,
                            end_date=job.end_date,
                            limit=1000,
                        )
                        success = True
                        break
                    except Exception as fetch_err:
                        status_rec.retry_count += 1
                        status_rec.last_error = str(fetch_err)
                        err_str = str(fetch_err).lower()
                        if "429" in err_str or "rate limit" in err_str:
                            backoff = (2 ** attempt) + random.uniform(0.5, 1.5)
                            logger.warning(f"Rate limited (429) on {inst.symbol}. Backing off {backoff:.2f}s...")
                            time.sleep(backoff)
                        elif "not found" in err_str or "404" in err_str:
                            # Symbol doesn't exist on provider; no retry needed
                            logger.info(f"Instrument {inst.symbol}:{inst.exchange_code} not found on {job.provider}.")
                            break
                        else:
                            time.sleep(1.0)

                if success:
                    # Validate OHLCV invariants
                    valid_candles = cls.validate_ohlcv_invariants(candles)
                    if valid_candles:
                        timezone_name = inst.market_session.timezone if inst.market_session else "UTC"
                        upsert_candles(db, inst.id, job.timeframe, valid_candles, exchange_timezone=timezone_name)

                        status_rec.status = "SYNCED"
                        status_rec.total_candles_ingested = len(valid_candles)
                        status_rec.earliest_available_timestamp = valid_candles[0].timestamp
                        status_rec.last_backfilled_timestamp = valid_candles[-1].timestamp
                    else:
                        status_rec.status = "EMPTY"

                    status_rec.last_error = None
                    job.processed_instruments += 1
                else:
                    status_rec.status = "FAILED"
                    job.failed_instruments += 1

                status_rec.updated_at = datetime.now(timezone.utc)
                job.checkpoint_instrument_id = inst.id
                job.updated_at = datetime.now(timezone.utc)
                db.commit()

            # Check if all completed or remaining in next chunk
            if len(instruments_to_process) < job.batch_size:
                job.status = "COMPLETED"
            else:
                # Still remaining; keep in IN_PROGRESS for next batch resumption
                job.status = "IN_PROGRESS"

            job.updated_at = datetime.now(timezone.utc)
            db.commit()
            logger.info(
                f"Backfill job [{job_id}] batch completed. Processed: {job.processed_instruments}, "
                f"Failed: {job.failed_instruments}, Checkpoint: {job.checkpoint_instrument_id}"
            )

        except Exception as exc:
            db.rollback()
            logger.error(f"Backfill job [{job_id}] uncaught failure: {exc}", exc_info=True)
            job = db.query(UniverseJob).filter(UniverseJob.id == job_id).first()
            if job:
                job.status = "FAILED"
                job.error_message = str(exc)
                job.updated_at = datetime.now(timezone.utc)
                db.commit()
        finally:
            db.close()
