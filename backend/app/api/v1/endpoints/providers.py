"""Market Data Providers Qualification & Diagnostic Endpoints."""

from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Query, Depends, HTTPException, status

from backend.app.core.config import settings
from backend.app.core.security import require_role
from backend.app.schemas.provider import (
    ProviderInfo,
    ProviderDiagnosticReport,
    ProviderQualificationSummary,
    ActiveProviderStatus,
    ProviderSelectRequest,
    FeedStatus,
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


@router.get(
    "/providers/active",
    response_model=ActiveProviderStatus,
    summary="Get Active Provider Operational State",
    description="Inspect currently configured and active market data provider and its verified feed mode.",
)
def get_active_provider_status(
    _auth=Depends(require_role("viewer")),
) -> ActiveProviderStatus:
    active_code = settings.ECHO_DATA_PROVIDER.lower()
    provider = get_data_provider(active_code)
    diag = provider.diagnose_connectivity()

    is_live = (diag.feed_status == FeedStatus.REAL_TIME)
    if active_code == "samco" and not diag.credentials_present:
        msg = (
            "Samco Trade API configured but credentials missing in environment. "
            "Feed mode is UNAVAILABLE; safe fallback to Yahoo Finance enabled."
        )
    elif active_code == "yfinance":
        msg = "Yahoo Finance active. Providing research and historical daily data with 15-minute exchange delay."
    else:
        msg = f"{diag.name} active with feed mode {diag.feed_status.value}."

    return ActiveProviderStatus(
        active_provider=active_code,
        selected_provider=active_code,
        name=diag.name,
        feed_status=diag.feed_status,
        credentials_present=diag.credentials_present,
        authenticated=diag.authenticated,
        is_live_capable=is_live,
        message=msg,
    )


@router.post(
    "/providers/select",
    response_model=ActiveProviderStatus,
    summary="Switch Active Market Data Provider",
    description="Switch active data provider and return operational capability diagnosis.",
)
def select_provider(
    payload: ProviderSelectRequest,
    _auth=Depends(require_role("analyst")),
) -> ActiveProviderStatus:
    target_code = payload.provider.lower().strip()
    if target_code not in _PROVIDERS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown data provider '{target_code}'. Available providers: {list(_PROVIDERS.keys())}",
        )

    provider = get_data_provider(target_code)
    diag = provider.diagnose_connectivity()

    # Update runtime settings
    settings.ECHO_DATA_PROVIDER = target_code

    is_live = (diag.feed_status == FeedStatus.REAL_TIME)
    if target_code == "samco" and not diag.credentials_present:
        msg = (
            "Samco Trade API selected but credentials (SAMCO_API_KEY / SAMCO_API_SECRET) are missing. "
            "Feed status is UNAVAILABLE. Market queries will fall back cleanly to Yahoo Finance without simulated ticks."
        )
    elif target_code == "yfinance":
        msg = "Yahoo Finance selected. Providing research and historical daily data with 15-minute exchange delay."
    else:
        msg = f"{diag.name} selected with feed status {diag.feed_status.value}."

    return ActiveProviderStatus(
        active_provider=settings.ECHO_DATA_PROVIDER,
        selected_provider=target_code,
        name=diag.name,
        feed_status=diag.feed_status,
        credentials_present=diag.credentials_present,
        authenticated=diag.authenticated,
        is_live_capable=is_live,
        message=msg,
    )
