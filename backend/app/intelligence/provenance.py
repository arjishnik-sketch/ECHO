"""Comprehensive Data Provenance and Lineage Architecture for ECHO Intelligence.

Establishes strict traceability, cryptographic payload hashing (SHA-256),
explicit quality and verification statuses, and point-in-time audit trails
across all data ingested into or calculated by analytical pipelines.
"""

import hashlib
import json
from datetime import datetime, timezone
from enum import Enum
from typing import Dict, List, Optional, Any, Union
from pydantic import BaseModel, ConfigDict, Field
from zoneinfo import ZoneInfo


class DataQualityStatus(str, Enum):
    """Explicit machine-readable data quality states."""
    VERIFIED = "VERIFIED"
    VERIFIED_COMPLETE = "VERIFIED_COMPLETE"
    VERIFIED_PARTIAL = "VERIFIED_PARTIAL"
    PROVISIONAL = "PROVISIONAL"
    DERIVED = "DERIVED"
    UNVERIFIED = "UNVERIFIED"
    STALE = "STALE"
    SYNTHETIC = "SYNTHETIC"
    FIXTURE = "FIXTURE"
    PARTIAL = "PARTIAL"
    UNAVAILABLE = "UNAVAILABLE"
    NO_VERIFIED_RECORDS = "NO_VERIFIED_RECORDS"
    BLOCKED_EXTERNAL_DEPENDENCY = "BLOCKED_EXTERNAL_DEPENDENCY"
    REJECTED = "REJECTED"


class VerificationStatus(str, Enum):
    """Operational verification states."""
    VERIFIED = "VERIFIED"
    PROVISIONAL = "PROVISIONAL"
    UNVERIFIED = "UNVERIFIED"
    FAILED = "FAILED"


def sha256_bytes(data: bytes) -> str:
    """Compute SHA-256 hash over raw binary payload."""
    h = hashlib.sha256()
    h.update(data)
    return h.hexdigest()


def sha256_canonical_json(data: Any) -> str:
    """Compute deterministic SHA-256 hash over JSON-serializable structure with sorted keys."""
    raw = json.dumps(data, sort_keys=True, default=str).encode("utf-8")
    return sha256_bytes(raw)


class ProvenanceRecord(BaseModel):
    """Standardized metadata model for tracking original external source lineage."""
    record_id: str = Field(description="Unique identifier of this provenance audit record")
    instrument_id: Optional[int] = Field(default=None, description="Database Instrument ID if mapped")
    symbol: Optional[str] = Field(default=None, description="Ticker symbol (e.g., RELIANCE)")
    exchange: Optional[str] = Field(default=None, description="Primary exchange (e.g., NSE, BSE)")
    provider_id: str = Field(description="Data provider code (e.g., nse_feed, bse_feed, yfinance, fixture_demo)")
    original_source_url: Optional[str] = Field(default=None, description="Original source document or page URL")
    source_document_id: Optional[str] = Field(default=None, description="External document reference ID")
    original_publication_timestamp: Optional[datetime] = Field(default=None, description="Official publication time (UTC)")
    source_timestamp: Optional[datetime] = Field(default=None, description="Timestamp asserted by provider (UTC)")
    retrieval_timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="Time retrieved from network (UTC)")
    effective_as_of_timestamp: Optional[datetime] = Field(default=None, description="Point-in-time point when data became effective (UTC)")
    ingestion_timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="Time ingested into local database/engine (UTC)")
    data_period: Optional[str] = Field(default=None, description="Reporting period (e.g., Q2-FY27, FY26)")
    currency: Optional[str] = Field(default="INR", description="Denomination currency")
    timezone_name: str = Field(default="UTC", description="Original exchange or provider timezone")
    quality_status: DataQualityStatus = Field(default=DataQualityStatus.UNVERIFIED, description="Data quality classification")
    verification_status: VerificationStatus = Field(default=VerificationStatus.UNVERIFIED, description="Verification gate status")
    original_payload_hash: Optional[str] = Field(default=None, description="SHA-256 of downloaded raw bytes")
    normalized_record_hash: Optional[str] = Field(default=None, description="SHA-256 of normalized structured dictionary")
    provider_response_metadata: Dict[str, Any] = Field(default_factory=dict, description="Diagnostic headers and status codes")

    model_config = ConfigDict(extra="ignore")

    def to_exchange_display_time(self, dt: Optional[datetime] = None, tz_name: Optional[str] = None) -> Optional[str]:
        """Format a UTC datetime in exchange-local time for user presentation."""
        target_dt = dt or self.original_publication_timestamp or self.retrieval_timestamp
        if not target_dt:
            return None
        tz = tz_name or self.timezone_name
        try:
            local_tz = ZoneInfo(tz if tz != "UTC" else "Asia/Kolkata")
            return target_dt.astimezone(local_tz).strftime("%Y-%m-%d %H:%M:%S %Z")
        except Exception:
            return target_dt.isoformat()


class LineageEnvelope(BaseModel):
    """Encapsulates output calculations with references to the exact upstream source records used."""
    output_id: str
    calculation_name: str
    calculation_timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    source_provenance_records: List[ProvenanceRecord] = Field(default_factory=list)
    quality_status: DataQualityStatus = Field(default=DataQualityStatus.VERIFIED)
    output_hash: str
    audit_notes: List[str] = Field(default_factory=list)

    model_config = ConfigDict(extra="ignore")
