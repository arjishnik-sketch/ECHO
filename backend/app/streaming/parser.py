"""WebSocket tick message parser for Samco Trade API."""

import json
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import List, Optional, Union, Dict, Any
from zoneinfo import ZoneInfo

logger = logging.getLogger(__name__)

IST_TZ = ZoneInfo("Asia/Kolkata")


@dataclass
class ParsedTick:
    """Normalized tick structure with UTC timestamps."""

    token: str
    price: float
    source_timestamp: datetime
    receive_timestamp: datetime
    volume: Optional[int] = None
    open_price: Optional[float] = None
    high_price: Optional[float] = None
    low_price: Optional[float] = None
    close_price: Optional[float] = None
    change: Optional[float] = None
    percent_change: Optional[float] = None


def parse_timestamp_to_utc(ts_val: Any) -> datetime:
    """Parse various exchange timestamp representations into UTC datetime."""
    now_utc = datetime.now(timezone.utc)
    if not ts_val:
        return now_utc

    # 1. Epoch integer/float (seconds or ms)
    if isinstance(ts_val, (int, float)):
        # If milliseconds (e.g. > 1e11)
        if ts_val > 1e11:
            ts_val = ts_val / 1000.0
        return datetime.fromtimestamp(ts_val, tz=timezone.utc)

    # 2. String parsing
    if isinstance(ts_val, str):
        clean_str = ts_val.strip()
        # ISO format
        try:
            dt = datetime.fromisoformat(clean_str.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=IST_TZ)
            return dt.astimezone(timezone.utc)
        except Exception:
            pass

        # "YYYY-MM-DD HH:MM:SS"
        for fmt in ("%Y-%m-%d %H:%M:%S", "%d-%m-%Y %H:%M:%S", "%Y/%m/%d %H:%M:%S"):
            try:
                dt = datetime.strptime(clean_str, fmt)
                dt = dt.replace(tzinfo=IST_TZ)
                return dt.astimezone(timezone.utc)
            except Exception:
                continue

    return now_utc


def parse_single_tick_dict(item: Dict[str, Any], receive_ts: Optional[datetime] = None) -> Optional[ParsedTick]:
    """Parse and validate an individual tick dictionary."""
    if not isinstance(item, dict):
        return None

    # Identify instrument token / symbol
    token = (
        item.get("symbol")
        or item.get("symbolCode")
        or item.get("token")
        or item.get("tradingSymbol")
    )
    if not token or not isinstance(token, str):
        return None
    token = token.strip()

    # Identify price (LTP)
    price_raw = (
        item.get("lastTradedPrice")
        or item.get("ltp")
        or item.get("price")
        or item.get("lastPrice")
    )
    if price_raw is None:
        return None

    try:
        price = float(price_raw)
    except (ValueError, TypeError):
        return None

    if price <= 0.0:
        logger.warning(f"Rejecting tick with non-positive price {price} for token {token}")
        return None

    now_utc = receive_ts or datetime.now(timezone.utc)

    # Parse source timestamp
    source_ts_raw = (
        item.get("lastTradedTime")
        or item.get("ltt")
        or item.get("timestamp")
        or item.get("feedTime")
    )
    source_ts = parse_timestamp_to_utc(source_ts_raw)

    # Volume
    vol_raw = item.get("totalTradedVolume") or item.get("volume") or item.get("ttv")
    volume = None
    if vol_raw is not None:
        try:
            volume = int(float(vol_raw))
            if volume < 0:
                volume = 0
        except (ValueError, TypeError):
            pass

    # OHLC if present
    def safe_float(key_names: List[str]) -> Optional[float]:
        for k in key_names:
            v = item.get(k)
            if v is not None:
                try:
                    fv = float(v)
                    if fv > 0:
                        return fv
                except (ValueError, TypeError):
                    pass
        return None

    open_p = safe_float(["openPrice", "open", "openValue"])
    high_p = safe_float(["highPrice", "high", "highValue"])
    low_p = safe_float(["lowPrice", "low", "lowValue"])
    close_p = safe_float(["closePrice", "close", "previousClose", "prevClose"])

    # Change and percentage change
    change_raw = item.get("changeValue") or item.get("change")
    change = float(change_raw) if change_raw is not None else None
    pct_raw = item.get("changePercentage") or item.get("percentChange") or item.get("pChange")
    percent_change = float(pct_raw) if pct_raw is not None else None

    # Calculate change if not provided but close is known
    if change is None and close_p and close_p > 0:
        change = round(price - close_p, 4)
        if percent_change is None:
            percent_change = round((change / close_p) * 100.0, 4)

    return ParsedTick(
        token=token,
        price=price,
        source_timestamp=source_ts,
        receive_timestamp=now_utc,
        volume=volume,
        open_price=open_p,
        high_price=high_p,
        low_price=low_p,
        close_price=close_p,
        change=change,
        percent_change=percent_change,
    )


def parse_streaming_message(raw_data: Union[str, bytes, dict, list]) -> List[ParsedTick]:
    """Parse incoming WebSocket message into list of validated ParsedTick objects."""
    receive_ts = datetime.now(timezone.utc)
    if isinstance(raw_data, (bytes, bytearray)):
        try:
            raw_data = raw_data.decode("utf-8")
        except Exception:
            return []

    if isinstance(raw_data, str):
        raw_data = raw_data.strip()
        if not raw_data:
            return []
        try:
            payload = json.loads(raw_data)
        except json.JSONDecodeError:
            logger.warning(f"Malformed WebSocket JSON received: {raw_data[:100]}")
            return []
    else:
        payload = raw_data

    ticks: List[ParsedTick] = []

    if isinstance(payload, list):
        for item in payload:
            t = parse_single_tick_dict(item, receive_ts)
            if t:
                ticks.append(t)
    elif isinstance(payload, dict):
        # Could be single tick dict, or wrapped under "data", "response", or "ticks"
        sub_list = payload.get("data") or payload.get("response") or payload.get("ticks")
        if isinstance(sub_list, list):
            for item in sub_list:
                t = parse_single_tick_dict(item, receive_ts)
                if t:
                    ticks.append(t)
        else:
            t = parse_single_tick_dict(payload, receive_ts)
            if t:
                ticks.append(t)

    return ticks
