"""Instruments management service."""

import logging
from typing import List, Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import or_

from backend.app.models.instrument import Instrument
from backend.app.models.data_source import DataSource
from backend.app.models.market import MarketSession
from backend.app.schemas.instrument import InstrumentCreate
from backend.app.core.errors import ResourceNotFoundException
from backend.app.providers.factory import get_data_provider

logger = logging.getLogger(__name__)

INITIAL_SEED_INSTRUMENTS = [
    # Indian Equities & Benchmarks (NSE)
    {
        "symbol": "RELIANCE",
        "exchange_code": "NSE",
        "provider_ticker": "RELIANCE.NS",
        "name": "Reliance Industries Limited",
        "asset_type": "equity",
        "currency": "INR",
    },
    {
        "symbol": "TCS",
        "exchange_code": "NSE",
        "provider_ticker": "TCS.NS",
        "name": "Tata Consultancy Services Limited",
        "asset_type": "equity",
        "currency": "INR",
    },
    {
        "symbol": "INFY",
        "exchange_code": "NSE",
        "provider_ticker": "INFY.NS",
        "name": "Infosys Limited",
        "asset_type": "equity",
        "currency": "INR",
    },
    {
        "symbol": "HDFCBANK",
        "exchange_code": "NSE",
        "provider_ticker": "HDFCBANK.NS",
        "name": "HDFC Bank Limited",
        "asset_type": "equity",
        "currency": "INR",
    },
    {
        "symbol": "NIFTY50",
        "exchange_code": "NSE",
        "provider_ticker": "^NSEI",
        "name": "NIFTY 50 Index",
        "asset_type": "index",
        "currency": "INR",
    },
    # Global Equities & Benchmarks (US)
    {
        "symbol": "AAPL",
        "exchange_code": "NASDAQ",
        "provider_ticker": "AAPL",
        "name": "Apple Inc.",
        "asset_type": "equity",
        "currency": "USD",
    },
    {
        "symbol": "MSFT",
        "exchange_code": "NASDAQ",
        "provider_ticker": "MSFT",
        "name": "Microsoft Corporation",
        "asset_type": "equity",
        "currency": "USD",
    },
    {
        "symbol": "SPY",
        "exchange_code": "NYSE",
        "provider_ticker": "SPY",
        "name": "SPDR S&P 500 ETF Trust",
        "asset_type": "etf",
        "currency": "USD",
    },
    {
        "symbol": "QQQ",
        "exchange_code": "NASDAQ",
        "provider_ticker": "QQQ",
        "name": "Invesco QQQ Trust",
        "asset_type": "etf",
        "currency": "USD",
    },
]


def ensure_seed_universe(db: Session) -> None:
    """Populate baseline instruments if table is empty."""
    count = db.query(Instrument).count()
    if count == 0:
        ds = db.query(DataSource).filter(DataSource.code == "yfinance").first()
        ds_id = ds.id if ds else None

        for item in INITIAL_SEED_INSTRUMENTS:
            inst = Instrument(
                symbol=item["symbol"],
                exchange_code=item["exchange_code"],
                provider_ticker=item["provider_ticker"],
                name=item["name"],
                asset_type=item["asset_type"],
                currency=item["currency"],
                data_source_id=ds_id,
                is_active=True,
            )
            db.add(inst)
        db.commit()


def get_instruments(
    db: Session,
    market: Optional[str] = None,
    query: Optional[str] = None,
    is_active: Optional[bool] = None,
    include_synthetic: bool = False,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[int, List[Instrument]]:
    """Retrieve paginated instruments with optional filters."""
    ensure_seed_universe(db)
    q = db.query(Instrument)

    if not include_synthetic:
        q = q.filter(Instrument.is_synthetic.is_(False))
    if market:
        q = q.filter(Instrument.exchange_code == market.upper())
    if is_active is not None:
        q = q.filter(Instrument.is_active == is_active)
    if query:
        search_filter = f"%{query}%"
        q = q.filter(
            or_(
                Instrument.symbol.ilike(search_filter),
                Instrument.name.ilike(search_filter),
                Instrument.provider_ticker.ilike(search_filter),
            )
        )

    total = q.count()
    items = q.order_by(Instrument.id.asc()).offset(offset).limit(limit).all()
    return total, items


def get_instrument_by_id(db: Session, instrument_id: int) -> Instrument:
    """Fetch instrument by ID or raise ResourceNotFoundException."""
    inst = db.query(Instrument).filter(Instrument.id == instrument_id).first()
    if not inst:
        raise ResourceNotFoundException("Instrument", instrument_id)
    return inst


def get_or_create_instrument(db: Session, item: InstrumentCreate) -> Instrument:
    """Find instrument by symbol and exchange or create it."""
    inst = (
        db.query(Instrument)
        .filter(
            Instrument.symbol == item.symbol.upper(),
            Instrument.exchange_code == item.exchange_code.upper(),
        )
        .first()
    )
    if inst:
        return inst

    inst = Instrument(
        symbol=item.symbol.upper(),
        exchange_code=item.exchange_code.upper(),
        provider_ticker=item.provider_ticker,
        name=item.name,
        asset_type=item.asset_type,
        currency=item.currency,
        data_source_id=item.data_source_id,
        is_active=item.is_active,
    )
    db.add(inst)
    db.commit()
    db.refresh(inst)
    return inst
