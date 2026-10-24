"""Application exceptions and error definitions."""

from typing import Any, Optional


class EchoException(Exception):
    """Base exception for ECHO Intelligence."""

    def __init__(self, message: str, code: str = "INTERNAL_ERROR", status_code: int = 500, details: Optional[Any] = None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}


class ResourceNotFoundException(EchoException):
    """Raised when a requested resource is not found."""

    def __init__(self, resource_type: str, resource_id: Any):
        super().__init__(
            message=f"{resource_type} with identifier '{resource_id}' was not found.",
            code="RESOURCE_NOT_FOUND",
            status_code=404,
            details={"resource_type": resource_type, "resource_id": str(resource_id)},
        )


class ProviderUnavailableException(EchoException):
    """Raised when a market data provider is unreachable or limits are exceeded."""

    def __init__(self, provider_name: str, message: str, details: Optional[Any] = None):
        super().__init__(
            message=f"Data provider '{provider_name}' error: {message}",
            code="PROVIDER_UNAVAILABLE",
            status_code=503,
            details=details or {},
        )


class InvalidParameterException(EchoException):
    """Raised when request query or body contains invalid semantic parameters."""

    def __init__(self, parameter: str, reason: str):
        super().__init__(
            message=f"Invalid parameter '{parameter}': {reason}",
            code="INVALID_PARAMETER",
            status_code=400,
            details={"parameter": parameter, "reason": reason},
        )


class InsufficientHistoryException(EchoException):
    """Raised when an instrument has fewer historical bars than required for feature calculation."""

    def __init__(self, instrument_symbol: str, available_bars: int, required_bars: int):
        super().__init__(
            message=(
                f"Insufficient historical data for '{instrument_symbol}': available {available_bars} bars, "
                f"minimum {required_bars} bars required."
            ),
            code="INSUFFICIENT_HISTORY",
            status_code=422,
            details={
                "instrument": instrument_symbol,
                "available_bars": available_bars,
                "required_bars": required_bars,
            },
        )


class InvalidCandleDataException(EchoException):
    """Raised when OHLCV candle records fail validation checks."""

    def __init__(self, reason: str, details: Optional[Any] = None):
        super().__init__(
            message=f"Invalid candle data: {reason}",
            code="INVALID_CANDLE_DATA",
            status_code=422,
            details=details or {},
        )

