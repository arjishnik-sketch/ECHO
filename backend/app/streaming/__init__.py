"""Streaming and real-time market data package."""

from backend.app.streaming.parser import ParsedTick, parse_streaming_message
from backend.app.streaming.aggregator import CandleAggregator, is_indian_market_session
from backend.app.streaming.manager import MarketDataStreamingManager

__all__ = [
    "ParsedTick",
    "parse_streaming_message",
    "CandleAggregator",
    "is_indian_market_session",
    "MarketDataStreamingManager",
]
