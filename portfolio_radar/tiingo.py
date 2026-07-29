"""Tiingo market-data provider.

Tiingo (https://www.tiingo.com) serves end-of-day equity and ETF data via a
documented JSON API with a comfortable free tier, and permits access from
cloud networks. It requires an API key — there is no demo key — supplied via
the ``TIINGO_API_KEY`` environment variable or the ``api_key`` argument.

Tiingo is the only provider here that also returns split/dividend-adjusted
prices, which is what you generally want for portfolio performance over long
windows. Pass ``adjusted=True`` (or construct with ``adjusted=True``) to use
them.
"""

from __future__ import annotations

import os
from datetime import date, datetime

import requests

from .models import Bar, MarketDataError, ProviderUnavailable

_BASE = "https://api.tiingo.com/tiingo/daily"

_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)


class TiingoClient:
    """Fetches real end-of-day data from Tiingo."""

    name = "tiingo"

    def __init__(
        self,
        api_key: str | None = None,
        session: requests.Session | None = None,
        timeout: float = 30.0,
        adjusted: bool = False,
    ) -> None:
        self.api_key = api_key or os.environ.get("TIINGO_API_KEY", "")
        self.timeout = timeout
        self.adjusted = adjusted
        self.session = session or requests.Session()
        self.session.headers.setdefault("User-Agent", _USER_AGENT)

    def daily(
        self,
        symbol: str,
        start: date | None = None,
        end: date | None = None,
        adjusted: bool | None = None,
    ) -> list[Bar]:
        """Return daily OHLCV bars for ``symbol`` (e.g. ``"AAPL"``)."""
        if not self.api_key:
            raise ProviderUnavailable(
                "tiingo requires an API key; set TIINGO_API_KEY "
                "(free key at https://www.tiingo.com)"
            )

        use_adjusted = self.adjusted if adjusted is None else adjusted
        params = {"token": self.api_key, "format": "json"}
        if start is not None:
            params["startDate"] = start.isoformat()
        if end is not None:
            params["endDate"] = end.isoformat()

        url = f"{_BASE}/{symbol.lower()}/prices"
        try:
            resp = self.session.get(url, params=params, timeout=self.timeout)
        except requests.RequestException as exc:
            raise ProviderUnavailable(f"tiingo request failed: {exc}") from exc

        # Missing/invalid key and quota exhaustion mean "try another provider";
        # an unknown ticker is a genuine data error.
        if resp.status_code in (401, 403, 429):
            raise ProviderUnavailable(
                f"tiingo unavailable for {symbol!r}: "
                f"HTTP {resp.status_code} {self._detail(resp)}"
            )
        if resp.status_code != 200:
            raise MarketDataError(
                f"tiingo error for {symbol!r}: "
                f"HTTP {resp.status_code} {self._detail(resp)}"
            )

        try:
            rows = resp.json()
        except ValueError as exc:
            raise MarketDataError(
                f"tiingo returned non-JSON for {symbol!r}: {resp.text[:120]!r}"
            ) from exc

        if not isinstance(rows, list):
            raise MarketDataError(
                f"tiingo returned unexpected payload for {symbol!r}: {rows!r:.120}"
            )
        if not rows:
            raise MarketDataError(f"tiingo returned no rows for {symbol!r}")

        prefix = "adj" if use_adjusted else ""
        bars = [self._to_bar(row, prefix, symbol) for row in rows]
        bars.sort(key=lambda b: b.date)
        return bars

    @staticmethod
    def _detail(resp: requests.Response) -> str:
        try:
            return str(resp.json().get("detail", resp.text[:120]))
        except ValueError:
            return resp.text[:120]

    @staticmethod
    def _to_bar(row: dict, prefix: str, symbol: str) -> Bar:
        def field(name: str) -> float:
            # Adjusted keys are adjOpen/adjHigh/...; raw keys are open/high/...
            key = f"{prefix}{name.capitalize()}" if prefix else name
            if key not in row:
                raise MarketDataError(
                    f"tiingo row for {symbol!r} missing {key!r}"
                )
            return float(row[key])

        volume_key = "adjVolume" if prefix else "volume"
        volume = row.get(volume_key)
        return Bar(
            # Tiingo dates are ISO timestamps, e.g. 2024-01-02T00:00:00.000Z.
            date=datetime.strptime(row["date"][:10], "%Y-%m-%d").date(),
            open=field("open"),
            high=field("high"),
            low=field("low"),
            close=field("close"),
            volume=float(volume) if volume is not None else None,
        )
