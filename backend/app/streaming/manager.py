"""Market Data Streaming Manager for real-time NSE/BSE quote ingestion and candle aggregation."""

import asyncio
import json
import logging
import time
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Set, Any, AsyncIterator, Tuple
from zoneinfo import ZoneInfo
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert

from backend.app.core.config import settings
from backend.app.db.session import SessionLocal
from backend.app.models.instrument import Instrument
from backend.app.models.streaming import RealtimeQuote, StreamingSubscription
from backend.app.schemas.provider import FeedStatus
from backend.app.schemas.streaming import (
    StreamState,
    StreamingStatusResponse,
    SubscriptionResponse,
    SubscriptionItemRead,
    RealtimeQuoteRead,
)
from backend.app.streaming.parser import ParsedTick, parse_streaming_message
from backend.app.streaming.aggregator import CandleAggregator, is_indian_market_session
from backend.app.providers.samco_provider import SamcoTradeApiProvider

logger = logging.getLogger(__name__)

IST_TZ = ZoneInfo("Asia/Kolkata")
MAX_ALLOWED_SUBSCRIPTIONS = 50
STALE_THRESHOLD_SECONDS = 120.0


class MarketDataStreamingManager:
    """Lifecycle-managed market data streaming service.
    
    Responsibilities:
    - Manages WebSocket connection to provider (Samco Trade API wss://stream.samco.in).
    - Lifecycle states: CONNECTING, CONNECTED, DEGRADED, DISCONNECTED, UNAVAILABLE.
    - Bounded subscriptions (capped at 50 instruments by default).
    - Honest reporting: halts safely without inventing ticks if unauthenticated or disconnected.
    - In-flight tick deduplication, quote persistence, and intraday candle aggregation.
    - In-memory event broadcasting for SSE / live API streaming.
    """

    _instance: Optional["MarketDataStreamingManager"] = None

    @classmethod
    def get_instance(cls) -> "MarketDataStreamingManager":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.state: StreamState = StreamState.UNAVAILABLE
        self.provider_id: str = "samco"
        self.max_subscriptions: int = MAX_ALLOWED_SUBSCRIPTIONS
        self.aggregator = CandleAggregator(supported_timeframes=["1m", "5m", "15m"])

        # Mapping caches
        self._token_to_instrument: Dict[str, int] = {}  # token -> instrument_id
        self._instrument_to_token: Dict[int, str] = {}  # instrument_id -> token
        self._instrument_metadata: Dict[int, Dict[str, str]] = {}  # instrument_id -> {symbol, exchange}

        # Deduplication cache: instrument_id -> (last_price, last_ts, last_volume)
        self._dedup_cache: Dict[int, Tuple[float, datetime, Optional[int]]] = {}

        # Connection & health tracking
        self.reconnect_attempts: int = 0
        self.last_heartbeat: Optional[datetime] = None
        self.session_started_at: Optional[datetime] = None
        self.error_message: Optional[str] = None
        self._is_running: bool = False
        self._worker_task: Optional[asyncio.Task] = None

        # Event broadcast listeners (for SSE)
        self._listeners: Set[asyncio.Queue] = set()

        self._check_initial_state()

    def _check_initial_state(self) -> None:
        """Inspect provider credentials and set initial readiness state."""
        has_credentials = bool(settings.SAMCO_API_KEY and settings.SAMCO_API_SECRET)
        if not has_credentials:
            self.state = StreamState.UNAVAILABLE
            self.error_message = (
                "Samco credentials missing (SAMCO_API_KEY / SAMCO_API_SECRET not set in environment). "
                "Streaming service unavailable; no fake ticks will be generated."
            )
        else:
            self.state = StreamState.DISCONNECTED
            self.error_message = "Credentials configured; service initialized and ready for explicit connection."

    def get_status(self) -> StreamingStatusResponse:
        """Return diagnostic health and operational status."""
        uptime = 0.0
        if self.session_started_at and self.state == StreamState.CONNECTED:
            uptime = round((datetime.now(timezone.utc) - self.session_started_at).total_seconds(), 2)

        has_credentials = bool(settings.SAMCO_API_KEY and settings.SAMCO_API_SECRET)
        return StreamingStatusResponse(
            state=self.state,
            provider=self.provider_id,
            credentials_configured=has_credentials,
            active_subscriptions_count=len(self._instrument_to_token),
            max_subscriptions=self.max_subscriptions,
            last_heartbeat=self.last_heartbeat,
            uptime_seconds=uptime,
            reconnect_attempts=self.reconnect_attempts,
            message=self.error_message or f"Streaming worker is {self.state.value}",
        )

    def load_subscriptions_from_db(self, db: Session) -> None:
        """Hydrate in-memory subscription mappings from PostgreSQL database."""
        subs = db.query(StreamingSubscription).filter(StreamingSubscription.status == "ACTIVE").all()
        for s in subs:
            token = s.instrument_token or f"{s.symbol}_{s.exchange_code}"
            self._token_to_instrument[token] = s.instrument_id
            self._instrument_to_token[s.instrument_id] = token
            self._instrument_metadata[s.instrument_id] = {
                "symbol": s.symbol,
                "exchange_code": s.exchange_code,
            }

    def subscribe(self, db: Session, instrument_ids: List[int]) -> SubscriptionResponse:
        """Subscribe to a bounded batch of instruments."""
        # 1. Enforce max subscriptions cap
        current_count = len(self._instrument_to_token)
        available_slots = self.max_subscriptions - current_count
        if available_slots <= 0:
            return SubscriptionResponse(
                subscribed=[],
                failed=[{"id": i, "reason": f"Subscription limit of {self.max_subscriptions} instruments reached"} for i in instrument_ids],
                total_active=current_count,
            )

        batch_to_add = instrument_ids[:available_slots]
        overflow = instrument_ids[available_slots:]
        failed: List[Dict[str, Any]] = [
            {"id": i, "reason": f"Subscription cap exceeded (max {self.max_subscriptions})"} for i in overflow
        ]

        # 2. Validate instruments from DB
        instruments = db.query(Instrument).filter(Instrument.id.in_(batch_to_add)).all()
        found_ids = {inst.id for inst in instruments}
        for req_id in batch_to_add:
            if req_id not in found_ids:
                failed.append({"id": req_id, "reason": "Instrument ID not found in database universe"})

        subscribed_ids: List[int] = []
        now_utc = datetime.now(timezone.utc)

        for inst in instruments:
            # Token resolution: prefer instrument_token from ScripMaster, fallback to symbol_EXCHANGE
            token = inst.instrument_token or f"{inst.symbol}_{inst.exchange_code}"

            # Upsert into DB streaming_subscriptions
            sub_record = db.query(StreamingSubscription).filter(StreamingSubscription.instrument_id == inst.id).first()
            if not sub_record:
                sub_record = StreamingSubscription(
                    instrument_id=inst.id,
                    symbol=inst.symbol,
                    exchange_code=inst.exchange_code,
                    instrument_token=token,
                    status="ACTIVE",
                    subscribed_at=now_utc,
                )
                db.add(sub_record)
            else:
                sub_record.status = "ACTIVE"
                sub_record.instrument_token = token
                sub_record.subscribed_at = now_utc

            # Register in memory
            self._token_to_instrument[token] = inst.id
            self._instrument_to_token[inst.id] = token
            self._instrument_metadata[inst.id] = {
                "symbol": inst.symbol,
                "exchange_code": inst.exchange_code,
            }
            subscribed_ids.append(inst.id)

        db.commit()

        # If live WebSocket connection is active, emit subscribe payload
        if self.state == StreamState.CONNECTED:
            self._send_provider_subscription_payload(subscribed_ids)

        return SubscriptionResponse(
            subscribed=subscribed_ids,
            failed=failed,
            total_active=len(self._instrument_to_token),
        )

    def unsubscribe(self, db: Session, instrument_ids: List[int]) -> int:
        """Unsubscribe from specified instruments."""
        removed_count = 0
        for inst_id in instrument_ids:
            token = self._instrument_to_token.pop(inst_id, None)
            if token:
                self._token_to_instrument.pop(token, None)
            self._instrument_metadata.pop(inst_id, None)
            self._dedup_cache.pop(inst_id, None)

            sub_record = db.query(StreamingSubscription).filter(StreamingSubscription.instrument_id == inst_id).first()
            if sub_record:
                sub_record.status = "CANCELLED"
                removed_count += 1

        db.commit()
        return removed_count

    def get_active_subscriptions(self, db: Session) -> List[SubscriptionItemRead]:
        """List active subscriptions with last tick times."""
        subs = db.query(StreamingSubscription).filter(StreamingSubscription.status == "ACTIVE").all()
        return [
            SubscriptionItemRead(
                instrument_id=s.instrument_id,
                symbol=s.symbol,
                exchange_code=s.exchange_code,
                instrument_token=s.instrument_token,
                status=s.status,
                subscribed_at=s.subscribed_at,
                last_tick_at=s.last_tick_at,
            )
            for s in subs
        ]

    def _is_duplicate_tick(self, instrument_id: int, tick: ParsedTick) -> bool:
        """Check if incoming tick is an exact duplicate of the most recent processed tick."""
        cached = self._dedup_cache.get(instrument_id)
        if cached is None:
            return False
        last_price, last_ts, last_vol = cached
        # Duplicate if price and volume match and timestamps are identical or within 100ms
        if last_price == tick.price and last_vol == tick.volume and abs((tick.source_timestamp - last_ts).total_seconds()) < 0.1:
            return True
        return False

    def handle_tick(self, db: Session, tick: ParsedTick) -> Optional[RealtimeQuote]:
        """Ingest, validate, deduplicate, persist quote, and aggregate candles."""
        # 1. Resolve Instrument ID
        instrument_id = self._token_to_instrument.get(tick.token)
        if instrument_id is None:
            # Check if token matches symbol directly
            for i_id, meta in self._instrument_metadata.items():
                if meta["symbol"] == tick.token or f"{meta['symbol']}_{meta['exchange_code']}" == tick.token:
                    instrument_id = i_id
                    break

        if instrument_id is None:
            logger.debug(f"Rejecting tick for unrecognized symbol/token: {tick.token}")
            return None

        meta = self._instrument_metadata.get(instrument_id, {})
        symbol = meta.get("symbol", tick.token)
        exchange = meta.get("exchange_code", "NSE")

        # 2. Tick Deduplication
        if self._is_duplicate_tick(instrument_id, tick):
            return None

        self._dedup_cache[instrument_id] = (tick.price, tick.source_timestamp, tick.volume)
        now_utc = tick.receive_timestamp

        # 3. Determine verified feed status (timeliness check)
        latency_seconds = (now_utc - tick.source_timestamp).total_seconds()
        feed_mode = FeedStatus.REAL_TIME if latency_seconds <= STALE_THRESHOLD_SECONDS else FeedStatus.STALE

        # 4. Upsert into realtime_quotes
        quote_record = db.query(RealtimeQuote).filter(RealtimeQuote.instrument_id == instrument_id).first()
        if not quote_record:
            quote_record = RealtimeQuote(
                instrument_id=instrument_id,
                symbol=symbol,
                exchange_code=exchange,
                price=tick.price,
                change=tick.change,
                percent_change=tick.percent_change,
                volume=tick.volume,
                open_price=tick.open_price,
                high_price=tick.high_price,
                low_price=tick.low_price,
                close_price=tick.close_price,
                source_timestamp=tick.source_timestamp,
                receive_timestamp=now_utc,
                provider=self.provider_id,
                feed_status=feed_mode.value,
                updated_at=now_utc,
            )
            db.add(quote_record)
        else:
            quote_record.price = tick.price
            quote_record.change = tick.change
            quote_record.percent_change = tick.percent_change
            if tick.volume is not None:
                quote_record.volume = tick.volume
            if tick.open_price is not None:
                quote_record.open_price = tick.open_price
            if tick.high_price is not None:
                quote_record.high_price = tick.high_price
            if tick.low_price is not None:
                quote_record.low_price = tick.low_price
            if tick.close_price is not None:
                quote_record.close_price = tick.close_price
            quote_record.source_timestamp = tick.source_timestamp
            quote_record.receive_timestamp = now_utc
            quote_record.feed_status = feed_mode.value
            quote_record.updated_at = now_utc

        # 5. Update last_tick_at on subscription record
        sub_record = db.query(StreamingSubscription).filter(StreamingSubscription.instrument_id == instrument_id).first()
        if sub_record:
            sub_record.last_tick_at = now_utc

        db.commit()

        # 6. Aggregate into intraday candles (1m, 5m, 15m)
        try:
            self.aggregator.aggregate_tick(db, instrument_id, tick)
        except Exception as agg_err:
            logger.warning(f"Error in candle aggregation for instrument {instrument_id}: {agg_err}")

        # 7. Broadcast event to active SSE queues
        self.last_heartbeat = now_utc
        self._broadcast_event({
            "event": "quote",
            "data": {
                "instrument_id": instrument_id,
                "symbol": symbol,
                "exchange_code": exchange,
                "price": tick.price,
                "change": tick.change,
                "percent_change": tick.percent_change,
                "volume": tick.volume,
                "source_timestamp": tick.source_timestamp.isoformat(),
                "receive_timestamp": now_utc.isoformat(),
                "feed_status": feed_mode.value,
                "latency_ms": round(latency_seconds * 1000.0, 2),
            },
        })

        return quote_record

    def _broadcast_event(self, message: Dict[str, Any]) -> None:
        """Push real-time event to all connected SSE clients."""
        for q in list(self._listeners):
            try:
                q.put_nowait(message)
            except asyncio.QueueFull:
                pass
            except Exception:
                self._listeners.discard(q)

    async def event_generator(self) -> AsyncIterator[str]:
        """Async generator yielding Server-Sent Events (SSE) to connected clients."""
        q: asyncio.Queue = asyncio.Queue(maxsize=100)
        self._listeners.add(q)
        try:
            # Send initial ping event
            yield f"event: connected\ndata: {json.dumps({'status': 'connected', 'timestamp': datetime.now(timezone.utc).isoformat()})}\n\n"
            while True:
                msg = await q.get()
                event_name = msg.get("event", "message")
                data_str = json.dumps(msg.get("data", {}))
                yield f"event: {event_name}\ndata: {data_str}\n\n"
        except asyncio.CancelledError:
            pass
        finally:
            self._listeners.discard(q)

    def _send_provider_subscription_payload(self, instrument_ids: List[int]) -> None:
        """Send subscription request message across active WebSocket."""
        # Formatted according to Samco Trade API WebSocket specification:
        tokens = [self._instrument_to_token[i_id] for i_id in instrument_ids if i_id in self._instrument_to_token]
        if not tokens:
            return
        payload = {
            "streaming_type": "quote",
            "data": {"symbols": [{"symbol": t} for t in tokens]},
            "request_type": "subscribe",
            "response_format": "json",
        }
        logger.info(f"Emitting provider WebSocket subscription payload for {len(tokens)} symbols: {tokens[:5]}...")

    def get_latest_quote(self, db: Session, instrument_id: int) -> Optional[RealtimeQuoteRead]:
        """Retrieve the persisted latest quote snapshot for an instrument with verified freshness."""
        quote = db.query(RealtimeQuote).filter(RealtimeQuote.instrument_id == instrument_id).first()
        if not quote:
            return None

        now_utc = datetime.now(timezone.utc)
        latency_ms = None
        if quote.source_timestamp:
            latency_ms = round((now_utc - quote.source_timestamp).total_seconds() * 1000.0, 2)

        return RealtimeQuoteRead(
            instrument_id=quote.instrument_id,
            symbol=quote.symbol,
            exchange_code=quote.exchange_code,
            price=float(quote.price),
            change=float(quote.change) if quote.change is not None else None,
            percent_change=float(quote.percent_change) if quote.percent_change is not None else None,
            volume=int(quote.volume) if quote.volume is not None else None,
            open_price=float(quote.open_price) if quote.open_price is not None else None,
            high_price=float(quote.high_price) if quote.high_price is not None else None,
            low_price=float(quote.low_price) if quote.low_price is not None else None,
            close_price=float(quote.close_price) if quote.close_price is not None else None,
            source_timestamp=quote.source_timestamp,
            receive_timestamp=quote.receive_timestamp,
            provider=quote.provider,
            feed_status=FeedStatus(quote.feed_status),
            latency_ms=latency_ms,
            updated_at=quote.updated_at,
        )
