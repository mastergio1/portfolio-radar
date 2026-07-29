"""Shared data model for market observations."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Bar:
    """A single end-of-day OHLCV observation."""

    date: date
    open: float
    high: float
    low: float
    close: float
    volume: float | None

    @property
    def is_valid(self) -> bool:
        """True when the OHLC relationships are internally consistent."""
        return (
            self.low <= self.open <= self.high
            and self.low <= self.close <= self.high
            and self.low <= self.high
        )


class MarketDataError(RuntimeError):
    """Base class for market-data retrieval failures."""


class ProviderUnavailable(MarketDataError):
    """A provider could not serve the request (blocked, rate-limited, no key).

    This signals "try another provider", as opposed to a genuine data error.
    """
