"""Alpha Vantage market-data provider.

Alpha Vantage (https://www.alphavantage.co) offers a documented JSON API for
end-of-day OHLCV data with a free tier, and — unlike Stooq — permits
programmatic access from cloud/data-center networks.

The built-in ``demo`` key is limited to a handful of sample symbols (IBM,
MSFT). Supply your own free key via the ``ALPHAVANTAGE_API_KEY`` environment
variable or the ``api_key`` argument to query any symbol.
"""

from __future__ import annotations

import os
from datetime import date, datetime

import requests

from .models import Bar, MarketDataError, ProviderUnavailable

_ENDPOINT = "https://www.alphavantage.co/query"
_SERIES_KEY = "Time Series (Daily)"

_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)


class AlphaVantageClient:
    """Fetches real end-of-day data from Alpha Vantage."""

    name = "alphavantage"

    def __init__(
        self,
        api_key: str | None = None,
        session: requests.Session | None = None,
        timeout: float = 30.0,
    ) -> None:
        self.api_key = api_key or os.environ.get("ALPHAVANTAGE_API_KEY", "demo")
        self.timeout = timeout
        self.session = session or requests.Session()
        self.session.headers.setdefault("User-Agent", _USER_AGENT)

    def daily(
        self,
        symbol: str,
        start: date | None = None,
        end: date | None = None,
        full_history: bool = False,
    ) -> list[Bar]:
        """Return daily OHLCV bars for ``symbol`` (e.g. ``"IBM"``)."""
        params = {
            "function": "TIME_SERIES_DAILY",
            "symbol": symbol,
            "apikey": self.api_key,
        }
        # The demo key only honours exact sample query patterns, so only send
        # outputsize when actually asking for the extended history.
        if full_history:
            params["outputsize"] = "full"
        try:
            resp = self.session.get(_ENDPOINT, params=params, timeout=self.timeout)
        except requests.RequestException as exc:
            raise ProviderUnavailable(f"alphavantage request failed: {exc}") from exc

        try:
            payload = resp.json()
        except ValueError as exc:
            raise MarketDataError(
                f"alphavantage returned non-JSON for {symbol!r}: {resp.text[:120]!r}"
            ) from exc

        # Rate limits, demo-key restrictions and bad keys all come back as a
        # 200 with an explanatory field rather than an HTTP error status.
        for field in ("Note", "Information", "Error Message"):
            if field in payload:
                raise ProviderUnavailable(
                    f"alphavantage unavailable for {symbol!r}: {payload[field]}"
                )

        series = payload.get(_SERIES_KEY)
        if not series:
            raise MarketDataError(
                f"alphavantage response missing {_SERIES_KEY!r} for {symbol!r}"
            )

        bars = [
            Bar(
                date=datetime.strptime(day, "%Y-%m-%d").date(),
                open=float(row["1. open"]),
                high=float(row["2. high"]),
                low=float(row["3. low"]),
                close=float(row["4. close"]),
                volume=float(row["5. volume"]),
            )
            for day, row in series.items()
        ]
        bars.sort(key=lambda b: b.date)

        if start is not None:
            bars = [b for b in bars if b.date >= start]
        if end is not None:
            bars = [b for b in bars if b.date <= end]
        return bars
