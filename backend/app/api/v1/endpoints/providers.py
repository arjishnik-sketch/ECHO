"""Market Data Providers Qualification & Diagnostic Endpoints."""

from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Query, Depends

from backend.app.core.config import settings
from backend.app.core.security import require_role
from backend.app.schemas.provider import (
    ProviderInfo,
    ProviderDiagnosticReport,
    ProviderQualificationSummary,
)
from backend.app.providers.factory import get_data_provider, _PROVIDERS

router = APIRouter()


@router.get(
    "/providers",
    response_model=List[ProviderInfo],
    summary="List Registered Market Data Providers",
    description="List all registered data providers, their capabilities, and data freshness policies.",
)
def list_providers() -> List[ProviderInfo]:
    infos = []
    for code in _PROVIDERS.keys():
        provider = get_data_provider(code)
        infos.append(provider.get_provider_info())
    return infos


@router.get(
    "/providers/qualification",
    response_model=ProviderQualificationSummary,
    summary="Indian Market Data Provider Qualification Report",
    description=(
        "Audit and diagnostic evaluation of free/zero-subscription Indian market data providers: "
        "Samco Trade API v3.2, ICICI Direct Breeze API, and Yahoo Finance research fallback."
    ),
)
def get_provider_qualification(
    _auth=Depends(require_role("viewer")),
) -> ProviderQualificationSummary:
    diagnostics = []
    for code in ["samco", "breeze", "yfinance"]:
        provider = get_data_provider(code)
        diag = provider.diagnose_connectivity()
        diagnostics.append(diag)

    recommendation = (
        "Samco Trade API v3.2 is qualified as the RECOMMENDED primary free provider for Indian equities (NSE & BSE) "
        "due to programmatic server-to-server JWT generation (POST /session/token) valid until 08:00 IST, "
        "downloadable ScripMaster CSV, and official BSE scrip support. "
        "ICICI Direct Breeze API is secondary due to severe daily manual browser login friction (apisession 24h redirect) "
        "and undocumented BSE cash-equity historical data. "
        "Yahoo Finance is maintained as the active production fallback with honest delayed_15m status."
    )

    blockers = [
        "1. Active Samco Demat/Trading account registration required to generate API Key & Secret.",
        "2. Static IP registration required in Samco API Developer Dashboard.",
        "3. Automated daily token refresh cron/task before market open (09:15 IST) required before bulk universe indexing.",
        "4. BSE historical data depth benchmark: must run empirical coverage checks across liquid BSE-only scrips before switching master index away from NSE-primary.",
    ]

    return ProviderQualificationSummary(
        active_provider=settings.ECHO_DATA_PROVIDER,
        evaluated_at=datetime.now(timezone.utc),
        providers=diagnostics,
        recommendation=recommendation,
        blockers_for_indexing=blockers,
    )


@router.get(
    "/providers/diagnostic",
    response_model=ProviderDiagnosticReport,
    summary="Diagnose Single Provider Connectivity",
    description="Execute read-only connectivity and entitlement diagnosis for a specific data provider.",
)
def diagnose_provider(
    provider_code: Optional[str] = Query(None, description="Provider code ('samco', 'breeze', 'yfinance')"),
    _auth=Depends(require_role("analyst")),
) -> ProviderDiagnosticReport:
    provider = get_data_provider(provider_code)
    return provider.diagnose_connectivity()
