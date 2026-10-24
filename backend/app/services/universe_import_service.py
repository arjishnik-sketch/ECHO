"""Instrument Master Ingestion Service for ECHO Intelligence.

Reads the official Samco ScripMaster CSV, validates structure, filters strictly for
NSE/BSE cash equities, normalizes symbols and metadata, and idempotently upserts records
into PostgreSQL while preserving existing internal instrument IDs.
"""

import csv
import io
import logging
import uuid
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List
import httpx
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert

from backend.app.models.instrument import Instrument
from backend.app.models.universe import UniverseImportRun

logger = logging.getLogger(__name__)

DEFAULT_SCRIPMASTER_URL = "https://developers.stocknote.com/doc/ScripMaster.csv"

MANDATORY_SCRIPMASTER_COLUMNS = [
    "exchange",
    "exchangeSegment",
    "symbolCode",
    "tradingSymbol",
    "name",
    "instrument",
]


class UniverseImportService:
    """Service to ingest, validate, and synchronize instrument master."""

    @staticmethod
    def _parse_and_validate_reader(file_obj: io.TextIOBase) -> tuple[csv.DictReader, List[str]]:
        """Validate header presence and return DictReader."""
        reader = csv.DictReader(file_obj)
        fieldnames = [f.strip() for f in (reader.fieldnames or [])]
        missing = [col for col in MANDATORY_SCRIPMASTER_COLUMNS if col not in fieldnames]
        if missing:
            raise ValueError(f"Invalid ScripMaster schema: missing required columns {missing}")
        return reader, fieldnames

    @classmethod
    def import_scrip_master(
        cls,
        db: Session,
        source: Optional[str] = None,
        target_exchange: Optional[str] = "ALL",
        max_records: Optional[int] = None,
        created_by: str = "system",
    ) -> UniverseImportRun:
        """Execute instrument-master ingestion from URL or local CSV file.
        
        Args:
            db: PostgreSQL Session
            source: URL or local file path. Defaults to DEFAULT_SCRIPMASTER_URL.
            target_exchange: Filter for 'NSE', 'BSE', or 'ALL'.
            max_records: Bounded test limit (optional).
            created_by: Caller username or role.
        """
        source_path = (source or DEFAULT_SCRIPMASTER_URL).strip()
        target_exc = (target_exchange or "ALL").upper()
        run_id = f"imp_{uuid.uuid4().hex[:12]}"
        started_at = datetime.now(timezone.utc)

        logger.info(f"Starting Universe Import Run [{run_id}] from {source_path} (Exchange: {target_exc})")

        run_record = UniverseImportRun(
            id=run_id,
            source=source_path,
            exchange=target_exc,
            total_rows=0,
            accepted_rows=0,
            skipped_rows=0,
            rejection_summary={},
            status="IN_PROGRESS",
            started_at=started_at,
            created_by=created_by,
        )
        db.add(run_record)
        db.commit()

        rejection_counts: Dict[str, int] = {
            "non_cash_market_segment": 0,
            "non_equity_instrument": 0,
            "unsupported_exchange": 0,
            "missing_identifier": 0,
        }

        records_to_upsert: List[Dict[str, Any]] = []
        total_rows = 0

        try:
            # 1. Fetch from URL or read from local disk
            if source_path.startswith("http://") or source_path.startswith("https://"):
                with httpx.Client(follow_redirects=True, timeout=60.0) as client:
                    resp = client.get(source_path)
                    if resp.status_code != 200:
                        raise ValueError(f"HTTP {resp.status_code} fetching ScripMaster from {source_path}")
                    stream = io.StringIO(resp.text)
            else:
                stream = open(source_path, "r", encoding="utf-8-sig")

            try:
                reader, _ = cls._parse_and_validate_reader(stream)

                for row in reader:
                    total_rows += 1

                    # Clean row fields
                    ex = (row.get("exchange") or "").strip().upper()
                    seg = (row.get("exchangeSegment") or "").strip().lower()
                    inst_type = (row.get("instrument") or "").strip().upper()
                    token = (row.get("symbolCode") or "").strip()
                    trading_sym = (row.get("tradingSymbol") or "").strip()
                    company_name = (row.get("name") or "").strip()

                    # Filter: Only Cash Market Segments
                    if seg not in ["nse_cm", "bse_cm"]:
                        rejection_counts["non_cash_market_segment"] += 1
                        continue

                    # Filter: Only Cash Equities (EQ)
                    if inst_type != "EQ":
                        rejection_counts["non_equity_instrument"] += 1
                        continue

                    # Filter: Exchange scope
                    if target_exc != "ALL" and ex != target_exc:
                        rejection_counts["unsupported_exchange"] += 1
                        continue

                    if not trading_sym or not ex:
                        rejection_counts["missing_identifier"] += 1
                        continue

                    # Normalize Clean Symbol (strip exchange series suffixes like -EQ, -SM, -BE, -BZ)
                    clean_sym = trading_sym
                    if "-" in clean_sym:
                        clean_sym = clean_sym.split("-")[0].strip().upper()
                    clean_sym = clean_sym.upper()

                    # Provider ticker mapping
                    provider_ticker = f"{clean_sym}.NS" if ex == "NSE" else f"{clean_sym}.BO"

                    # Numeric parsers with fallback
                    lot_size = 1
                    try:
                        lot_val = row.get("lotSize")
                        if lot_val and float(lot_val) > 0:
                            lot_size = int(float(lot_val))
                    except Exception:
                        pass

                    tick_size = 0.05
                    try:
                        tick_val = row.get("tickSize")
                        if tick_val and float(tick_val) > 0:
                            tick_size = float(tick_val)
                    except Exception:
                        pass

                    records_to_upsert.append({
                        "symbol": clean_sym,
                        "exchange_code": ex,
                        "provider_ticker": provider_ticker,
                        "name": company_name or clean_sym,
                        "asset_type": "equity",
                        "currency": "INR",
                        "is_active": True,
                        "instrument_token": token,
                        "trading_symbol": trading_sym,
                        "lot_size": lot_size,
                        "tick_size": tick_size,
                        "exchange_segment": seg,
                        "listing_status": "ACTIVE",
                        "updated_at": datetime.now(timezone.utc),
                    })

                    if max_records and len(records_to_upsert) >= max_records:
                        break

            finally:
                if not (source_path.startswith("http://") or source_path.startswith("https://")):
                    stream.close()

            # 2. Batch Upsert into PostgreSQL ensuring idempotency & ID preservation
            accepted_count = 0
            if records_to_upsert:
                # Deduplicate within current batch by (symbol, exchange_code) to keep latest record
                deduped_map: Dict[tuple, Dict[str, Any]] = {}
                for rec in records_to_upsert:
                    key = (rec["symbol"], rec["exchange_code"])
                    deduped_map[key] = rec
                unique_records = list(deduped_map.values())

                chunk_size = 500
                for i in range(0, len(unique_records), chunk_size):
                    chunk = unique_records[i : i + chunk_size]
                    stmt = insert(Instrument).values(chunk)
                    stmt = stmt.on_conflict_do_update(
                        constraint="uq_instrument_symbol_exchange",
                        set_={
                            "provider_ticker": stmt.excluded.provider_ticker,
                            "name": stmt.excluded.name,
                            "instrument_token": stmt.excluded.instrument_token,
                            "trading_symbol": stmt.excluded.trading_symbol,
                            "lot_size": stmt.excluded.lot_size,
                            "tick_size": stmt.excluded.tick_size,
                            "exchange_segment": stmt.excluded.exchange_segment,
                            "listing_status": stmt.excluded.listing_status,
                            "is_active": stmt.excluded.is_active,
                            "updated_at": stmt.excluded.updated_at,
                        },
                    )
                    db.execute(stmt)
                    db.commit()
                    accepted_count += len(chunk)

            # 3. Finalize import run audit
            skipped_count = total_rows - accepted_count
            completed_at = datetime.now(timezone.utc)

            run_record.total_rows = total_rows
            run_record.accepted_rows = accepted_count
            run_record.skipped_rows = skipped_count
            run_record.rejection_summary = rejection_counts
            run_record.status = "COMPLETED"
            run_record.completed_at = completed_at
            db.commit()

            logger.info(
                f"Universe Import [{run_id}] completed: {accepted_count} accepted, {skipped_count} skipped "
                f"out of {total_rows} total rows."
            )
            return run_record

        except Exception as exc:
            db.rollback()
            logger.error(f"Universe Import [{run_id}] failed: {exc}", exc_info=True)
            run_record.status = "FAILED"
            run_record.error_message = str(exc)
            run_record.completed_at = datetime.now(timezone.utc)
            db.commit()
            raise
