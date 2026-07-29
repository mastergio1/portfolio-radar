"""Twelve Data market-data provider.

Twelve Data (https://twelvedata.com) exposes a documented JSON API covering
equities, ETFs, indices, forex and crypto across international exchanges. Its
free tier is considerably more generous than Alpha Vantage's (hundreds of
requests per day rather than dozens), and it permits access from cloud
networks.

The built-in ``demo`` key serves only a few sample symbols. Supply a free key
via the ``TWELVEDATA_API_KEY`` environment variable or the ``api_key``
argument for full coverage.
"""

from __future__ import annotations

import os
from datetime import date, datetime

import requests

from .models import Bar, MarketDataError, ProviderUnavailable

_ENDPOINT = "https://api.twelvedata.com/time_series"

_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)


class TwelveDataClient:
    """Fetches real end-of-day data from Twelve Data."""

    name = "twelvedata"

    def __init__(
        self,
        api_key: str | None = None,
        session: requests.Session | None = None,
        timeout: float = 30.0,
    ) -> None:
        self.api_key = api_key or os.environ.get("TWELVEDATA_API_KEY", "demo")
        self.timeout = timeout
        self.session = session or requests.Session()
        self.session.headers.setdefault("User-Agent", _USER_AGENT)

    def daily(
        self,
        symbol: str,
        start: date | None = None,
        end: date | None = None,
        outputsize: int = 500,
    ) -> list[Bar]:
        """Return daily OHLCV bars for ``symbol`` (e.g. ``"AAPL"``, ``"BTC/USD"``)."""
        params = {
            "symbol": symbol,
            "interval": "1day",
            "outputsize": str(outputsize),
            "apikey": self.api_key,
        }
        if start is not None:
            params["start_date"] = start.isoformat()
        if end is not None:
            params["end_date"] = end.isoformat()

        try:
            resp = self.session.get(_ENDPOINT, params=params, timeout=self.timeout)
        except requests.RequestException as exc:
            raise ProviderUnavailable(f"twelvedata request failed: {exc}") from exc

        try:
            payload = resp.json()
        except ValueError as exc:
            raise MarketDataError(
                f"twelvedata returned non-JSON for {symbol!r}: {resp.text[:120]!r}"
            ) from exc

        # Errors (bad/demo key, quota, unknown symbol) arrive as a JSON body
        # with status "error" and an HTTP-style code, not an HTTP error status.
        if payload.get("status") == "error" or "code" in payload:
            message = payload.get("message", "unknown error")
            code = payload.get("code")
            if code in (401, 403, 429):
                raise ProviderUnavailable(
                    f"twelvedata unavailable for {symbol!r}: {message}"
                )
            raise MarketDataError(f"twelvedata error for {symbol!r}: {message}")

        values = payload.get("values")
        if not values:
            raise MarketDataError(
                f"twelvedata response missing 'values' for {symbol!r}"
            )

        bars = [
            Bar(
                date=datetime.strptime(row["datetime"][:10], "%Y-%m-%d").date(),
                open=float(row["open"]),
                high=float(row["high"]),
                low=float(row["low"]),
                close=float(row["close"]),
                # Forex and some indices carry no volume.
                volume=float(row["volume"]) if row.get("volume") else None,
            )
            for row in values
        ]
        # Twelve Data returns newest-first.
        bars.sort(key=lambda b: b.date)

        if start is not None:
            bars = [b for b in bars if b.date >= start]
        if end is not None:
            bars = [b for b in bars if b.date <= end]
        return bars
