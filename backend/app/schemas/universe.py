"""Universe indexing and historical backfill request/response schemas."""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, ConfigDict


class UniverseImportRunRead(BaseModel):
    """Import run audit record."""

    id: str
    source: str
    exchange: str
    total_rows: int
    accepted_rows: int
    skipped_rows: int
    rejection_summary: Optional[Dict[str, int]] = None
    status: str
    error_message: Optional[str] = None
    started_at: datetime
    completed_at: Optional[datetime] = None
    created_by: str

    model_config = ConfigDict(from_attributes=True)


class UniverseJobRead(BaseModel):
    """Universe background job status and progress checkpoint."""

    id: str
    job_type: str
    provider: str
    exchange: str
    timeframe: str
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    batch_size: int
    status: str
    total_instruments: int
    processed_instruments: int
    failed_instruments: int
    checkpoint_instrument_id: Optional[int] = None
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    created_by: str

    model_config = ConfigDict(from_attributes=True)


class UniverseJobListResponse(BaseModel):
    """List of recent universe jobs."""

    total: int
    items: List[UniverseJobRead]


class UniverseStatusResponse(BaseModel):
    """Aggregate universe status, exchange distribution, and backfill progress."""

    total_instruments: int
    nse_instruments: int
    bse_instruments: int
    global_instruments: int
    active_instruments: int
    indexed_count: int = Field(..., description="Instruments with synced historical candles")
    pending_count: int = Field(..., description="Instruments awaiting backfill")
    failed_count: int = Field(..., description="Instruments with failed backfill attempts")
    empty_count: int = Field(..., description="Instruments where provider returned zero data")
    latest_import_run: Optional[UniverseImportRunRead] = None
    latest_backfill_job: Optional[UniverseJobRead] = None
    active_provider: str
    provider_readiness: Dict[str, Any]


class UniverseImportRequest(BaseModel):
    """Payload to trigger instrument master import."""

    source: Optional[str] = Field(None, description="Custom URL or local path to ScripMaster.csv")
    exchange: str = Field("ALL", description="Target exchange filter ('ALL', 'NSE', 'BSE')")
    max_records: Optional[int] = Field(None, ge=1, le=20000, description="Optional bound for testing")


class UniverseBackfillRequest(BaseModel):
    """Payload to queue bounded historical candle backfill job."""

    exchange: str = Field("NSE", description="Target exchange ('NSE', 'BSE', 'ALL')")
    timeframe: str = Field("1d", description="Candle timeframe ('1d', '1h', etc.)")
    provider: str = Field("samco", description="Market data provider code ('samco', 'yfinance', etc.)")
    start_date: Optional[datetime] = Field(None, description="Requested start timestamp")
    end_date: Optional[datetime] = Field(None, description="Requested end timestamp")
    batch_size: int = Field(50, ge=1, le=500, description="Batch size per run chunk")
