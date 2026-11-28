"""Automated Market-Close Scheduler Daemon for ECHO Intelligence.

Runs post-market sync (scheduled daily at 18:00 IST / 12:30 UTC after NSE cash market settlement)
to fetch finalized daily candles, evaluate mature prospective predictions, generate fresh forecasts,
and maintain persistence across restarts.
"""

import json
import logging
import os
import tempfile
import threading
import time
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
from typing import Dict, Any, Optional, List
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.db.session import SessionLocal
from backend.app.models.instrument import Instrument
from backend.app.market_data.historical_ingestion_service import HistoricalIngestionService

logger = logging.getLogger(__name__)


def get_default_state_file() -> Path:
    """Return portable configured state file path."""
    return settings.scheduler_state_path


class MarketCloseScheduler:
    """Daemon and on-demand runner for post-market closing data ingestion and pipeline triggers."""

    def __init__(
        self,
        target_hour_ist: int = 18,
        target_minute_ist: int = 0,
        state_file: Optional[Path] = None,
    ):
        self.target_hour_ist = target_hour_ist
        self.target_minute_ist = target_minute_ist
        self.state_file = Path(state_file) if state_file else get_default_state_file()
        self.is_running = False
        self._thread: Optional[threading.Thread] = None
        self.last_sync_timestamp: Optional[datetime] = None
        self.last_sync_result: Optional[Dict[str, Any]] = None

        self._load_state()

    def _load_state(self):
        """Load persistent execution state from disk across application restarts."""
        try:
            if self.state_file.exists():
                with open(self.state_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if data.get("last_sync_timestamp"):
                        self.last_sync_timestamp = datetime.fromisoformat(data["last_sync_timestamp"])
                    self.last_sync_result = data.get("last_sync_result")
                    logger.info(f"Loaded persistent scheduler state from {self.state_file}")
        except Exception as exc:
            logger.warning(f"Could not load scheduler state from {self.state_file}: {exc}")

    def _save_state(self, state_dict: Optional[Dict[str, Any]] = None):
        """Save persistent execution state to disk atomically."""
        try:
            if state_dict:
                if state_dict.get("last_sync_timestamp"):
                    ts = state_dict["last_sync_timestamp"]
                    if isinstance(ts, str):
                        self.last_sync_timestamp = datetime.fromisoformat(ts)
                    elif isinstance(ts, datetime):
                        self.last_sync_timestamp = ts
                else:
                    self.last_sync_timestamp = None
                self.last_sync_result = state_dict

            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "last_sync_timestamp": self.last_sync_timestamp.isoformat() if self.last_sync_timestamp else None,
                "last_sync_result": self.last_sync_result,
                "target_hour_ist": self.target_hour_ist,
                "target_minute_ist": self.target_minute_ist,
            }
            # Atomic write to temporary file followed by atomic replace
            temp_file = self.state_file.with_name(f"{self.state_file.name}.tmp")
            with open(temp_file, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp_file, self.state_file)
        except Exception as exc:
            logger.warning(f"Could not persist scheduler state to {self.state_file}: {exc}")

    @staticmethod
    def _to_ist_date(dt: datetime):
        ist_tz = ZoneInfo("Asia/Kolkata")
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(ist_tz).date()

    @staticmethod
    def _now_ist() -> datetime:
        return datetime.now(ZoneInfo("Asia/Kolkata"))

    def execute_post_market_sync(
        self,
        db: Optional[Session] = None,
        symbols: Optional[List[str]] = None,
        generate_predictions: bool = True,
        force: bool = False,
    ) -> Dict[str, Any]:
        """Execute complete post-market pipeline:
        1. Ingest finalized daily candles for active instruments.
        2. Evaluate mature prospective predictions whose horizon has elapsed.
        3. Generate prospective predictions for top opportunities.
        """
        # Duplicate suppression check
        now_ist = self._now_ist()
        if not force and self.last_sync_timestamp:
            if self._to_ist_date(self.last_sync_timestamp) == now_ist.date():
                logger.info(f"Sync already completed today ({self._to_ist_date(self.last_sync_timestamp)}). Suppressing duplicate run.")
                return {
                    "status": "SKIPPED",
                    "reason": "Already run today",
                    "last_sync_timestamp": self.last_sync_timestamp.isoformat(),
                }

        close_db = False
        if db is None:
            db = SessionLocal()
            close_db = True

        start_time = time.time()
        logger.info("Executing post-market close synchronization...")

        try:
            service = HistoricalIngestionService(db)
            now_utc = datetime.now(timezone.utc)
            start_date = (now_utc - timedelta(days=5)).strftime("%Y-%m-%d")

            # 1. Ingest finalized daily candles (excluding synthetic test fixtures & enforcing operational scope)
            q = db.query(Instrument).filter(
                Instrument.is_active == True,
                Instrument.is_synthetic == False,
            )
            if not settings.GLOBAL_MARKET_ENABLED:
                q = q.filter(Instrument.exchange_code.in_(settings.operational_exchanges_list))
            if symbols:
                q = q.filter(Instrument.symbol.in_([s.upper() for s in symbols]))
            active_instruments = q.all()
            total_active = len(active_instruments)
            synced_count = 0
            candles_added = 0
            errors = []

            for inst in active_instruments:
                try:
                    res = service.ingest_instrument_history(
                        instrument=inst,
                        start_date=start_date,
                    )
                    if res.get("status") == "SUCCESS":
                        synced_count += 1
                        candles_added += res.get("ingested", 0)
                except Exception as exc:
                    errors.append(f"{inst.symbol}: {str(exc)}")

            # 2. Automatically evaluate mature pending predictions
            eval_metrics = {"evaluated": 0, "expired": 0}
            try:
                from backend.app.services.evaluator_service import evaluate_pending_predictions
                eval_res = evaluate_pending_predictions(db=db, batch_size=100)
                eval_metrics["evaluated"] = eval_res.newly_evaluated_count
                eval_metrics["expired"] = eval_res.newly_expired_count
                logger.info(f"Post-market prediction evaluation: {eval_res.newly_evaluated_count} evaluated, {eval_res.newly_expired_count} expired.")
            except Exception as exc:
                logger.warning(f"Post-market prediction evaluation error: {exc}")

            # 3. Automatically generate prospective predictions if requested
            preds_generated = 0
            if generate_predictions:
                try:
                    from backend.app.services.prediction_service import (
                        batch_create_universe_predictions,
                        PredictionBatchCreateRequest,
                    )
                    # Generate prospective predictions for core liquid scrips on 1d horizon
                    gen_recs = batch_create_universe_predictions(
                        db=db,
                        request=PredictionBatchCreateRequest(
                            exchange="NSE",
                            horizon="1d",
                            max_instruments=10,
                            allow_duplicate=False,
                        ),
                        created_by="market_close_scheduler",
                    )
                    preds_generated = len(gen_recs)
                    logger.info(f"Post-market prospective predictions generated: {preds_generated} new forecasts.")
                except Exception as exc:
                    logger.warning(f"Post-market prospective prediction generation error: {exc}")

            duration = round(time.time() - start_time, 2)
            sync_result = {
                "timestamp": now_utc.isoformat(),
                "total_active_instruments": total_active,
                "successfully_synced": synced_count,
                "synced_instruments": synced_count,
                "candles_updated": candles_added,
                "predictions_evaluated": eval_metrics["evaluated"],
                "predictions_expired": eval_metrics["expired"],
                "predictions_generated": preds_generated,
                "errors_count": len(errors),
                "errors": errors,
                "duration_seconds": duration,
                "status": "COMPLETED" if len(errors) == 0 else "PARTIAL",
            }

            self.last_sync_timestamp = now_utc
            self.last_sync_result = sync_result
            self._save_state()

            logger.info(f"Post-market sync complete: {sync_result}")
            return sync_result

        finally:
            if close_db:
                db.close()

    def get_status(self) -> Dict[str, Any]:
        """Return the current scheduler state and last execution metrics."""
        res = self.last_sync_result or {}
        return {
            "is_running": self.is_running,
            "target_hour_ist": self.target_hour_ist,
            "target_minute_ist": self.target_minute_ist,
            "last_sync_timestamp": self.last_sync_timestamp.isoformat() if self.last_sync_timestamp else None,
            "status": res.get("status", "NEVER_RUN" if not self.last_sync_timestamp else "UNKNOWN"),
            "synced_instruments": res.get("synced_instruments", 0),
            "evaluated_predictions": res.get("evaluated_predictions", 0),
            "generated_predictions": res.get("generated_predictions", 0),
            "errors": res.get("errors", []),
            "last_sync_result": res,
        }

    def _check_missed_run(self, now_ist: Optional[datetime] = None) -> bool:
        """Check if today is a weekday past the target market-close time and sync was not performed."""
        if now_ist is None:
            now_ist = self._now_ist()

        is_weekday = now_ist.weekday() < 5
        already_synced_today = False
        if self.last_sync_timestamp:
            if self._to_ist_date(self.last_sync_timestamp) == now_ist.date():
                already_synced_today = True

        past_target = (
            now_ist.hour > self.target_hour_ist
            or (now_ist.hour == self.target_hour_ist and now_ist.minute >= self.target_minute_ist)
        )
        return is_weekday and past_target and not already_synced_today

    def _scheduler_loop(self):
        """Internal background loop checking for scheduled market close window and missed runs."""
        logger.info("Market-close scheduler daemon loop active.")
        while self.is_running:
            try:
                now_ist = self._now_ist()
                is_weekday = now_ist.weekday() < 5
                
                # Check duplicate suppression: has it already synced today in IST?
                already_synced_today = False
                if self.last_sync_timestamp:
                    if self._to_ist_date(self.last_sync_timestamp) == now_ist.date():
                        already_synced_today = True

                # Check on-time trigger (18:00 IST)
                is_target_time = (
                    now_ist.hour == self.target_hour_ist and 
                    now_ist.minute == self.target_minute_ist
                )

                # Check missed-run recovery
                is_missed_run = self._check_missed_run(now_ist=now_ist)

                if is_weekday and not already_synced_today:
                    if is_target_time or is_missed_run:
                        reason = "Scheduled Run" if is_target_time else "Missed-Run Recovery"
                        logger.info(f"Triggering post-market sync ({reason}) at IST {now_ist.strftime('%Y-%m-%d %H:%M:%S')}...")
                        self.execute_post_market_sync()

            except Exception as exc:
                logger.error(f"Scheduler daemon loop error: {exc}")

            # Sleep 30 seconds between checks
            time.sleep(30)

    def start_daemon(self):
        """Start the scheduler daemon thread in the background."""
        if self.is_running:
            logger.warning("MarketCloseScheduler daemon is already running.")
            return

        self.is_running = True
        self._thread = threading.Thread(target=self._scheduler_loop, daemon=True)
        self._thread.start()
        logger.info("MarketCloseScheduler background daemon started.")

    def stop_daemon(self):
        """Stop the background scheduler daemon."""
        self.is_running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        logger.info("MarketCloseScheduler background daemon stopped.")


_global_scheduler: Optional[MarketCloseScheduler] = None

def get_market_close_scheduler() -> MarketCloseScheduler:
    """Retrieve or create the singleton instance of MarketCloseScheduler."""
    global _global_scheduler
    if _global_scheduler is None:
        from backend.app.api.v1.endpoints.market_data import _scheduler
        _global_scheduler = _scheduler
    return _global_scheduler
