"""Market sessions management service."""

import logging
from typing import List
from sqlalchemy.orm import Session
from backend.app.models.market import MarketSession
from backend.app.models.data_source import DataSource

logger = logging.getLogger(__name__)

DEFAULT_DATA_SOURCES = [
    {
        "code": "yfinance",
        "name": "Yahoo Finance",
        "provider_type": "historical_delayed",
        "base_url": "https://query1.finance.yahoo.com",
        "is_active": True,
        "notes": "Personal research only. Delayed 15m for non-subscribers.",
    }
]

DEFAULT_MARKET_SESSIONS = [
    {
        "code": "NSE",
        "name": "National Stock Exchange of India",
        "country": "India",
        "timezone": "Asia/Kolkata",
        "currency": "INR",
        "open_time": "09:15",
        "close_time": "15:30",
        "is_active": True,
    },
    {
        "code": "BSE",
        "name": "Bombay Stock Exchange",
        "country": "India",
        "timezone": "Asia/Kolkata",
        "currency": "INR",
        "open_time": "09:15",
        "close_time": "15:30",
        "is_active": True,
    },
    {
        "code": "NASDAQ",
        "name": "Nasdaq Stock Market",
        "country": "United States",
        "timezone": "America/New_York",
        "currency": "USD",
        "open_time": "09:30",
        "close_time": "16:00",
        "is_active": True,
    },
    {
        "code": "NYSE",
        "name": "New York Stock Exchange",
        "country": "United States",
        "timezone": "America/New_York",
        "currency": "USD",
        "open_time": "09:30",
        "close_time": "16:00",
        "is_active": True,
    },
]


def seed_reference_data(db: Session) -> None:
    """Ensure baseline market sessions and data sources exist in database."""
    # 1. Data Sources
    for ds_data in DEFAULT_DATA_SOURCES:
        existing_ds = db.query(DataSource).filter(DataSource.code == ds_data["code"]).first()
        if not existing_ds:
            db.add(DataSource(**ds_data))
    
    # 2. Market Sessions
    for ms_data in DEFAULT_MARKET_SESSIONS:
        existing_ms = db.query(MarketSession).filter(MarketSession.code == ms_data["code"]).first()
        if not existing_ms:
            db.add(MarketSession(**ms_data))

    db.commit()


def get_all_markets(db: Session) -> List[MarketSession]:
    """Retrieve all supported market exchanges."""
    seed_reference_data(db)
    return db.query(MarketSession).order_by(MarketSession.code.asc()).all()
