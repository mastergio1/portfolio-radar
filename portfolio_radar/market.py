"""Provider-agnostic market-data access with automatic fallback.

portfolio-radar does not depend on any single upstream. Providers are tried in
order; one that reports :class:`ProviderUnavailable` (network block, rate
limit, missing key) hands off to the next, so a blocked Stooq degrades to
Alpha Vantage instead of taking the whole tool down.
"""

from __future__ import annotations

from datetime import date

from .alphavantage import AlphaVantageClient
from .models import Bar, MarketDataError, ProviderUnavailable
from .stooq import StooqClient
from .tiingo import TiingoClient
from .twelvedata import TwelveDataClient


class MarketData:
    """Fetches end-of-day bars from the first provider that can serve them."""

    def __init__(self, providers: list | None = None) -> None:
        # Stooq first: no API key and no request quota when reachable.
        # Then the keyed providers, widest free quota first. Each one that has
        # no key configured reports ProviderUnavailable and is skipped.
        self.providers = providers if providers is not None else [
            StooqClient(),
            TwelveDataClient(),
            TiingoClient(),
            AlphaVantageClient(),
        ]

    def daily(
        self,
        symbol: str,
        start: date | None = None,
        end: date | None = None,
    ) -> tuple[list[Bar], str]:
        """Return ``(bars, provider_name)`` for ``symbol``.

        Raises :class:`MarketDataError` listing each provider's reason if none
        of them could serve the request.
        """
        reasons = []
        for provider in self.providers:
            ticker = self.symbol_for(symbol, provider.name)
            try:
                bars = provider.daily(ticker, start=start, end=end)
            except ProviderUnavailable as exc:
                reasons.append(f"{provider.name}: {exc}")
                continue
            if bars:
                return bars, provider.name
            reasons.append(f"{provider.name}: returned no bars for {ticker!r}")

        raise MarketDataError(
            f"no provider could serve {symbol!r}:\n  " + "\n  ".join(reasons)
        )

    @staticmethod
    def symbol_for(symbol: str, provider_name: str) -> str:
        """Translate a plain ticker into a provider's symbol convention.

        Stooq suffixes US tickers with ``.us``; Alpha Vantage uses the bare
        ticker. Symbols that already carry a suffix are passed through.
        """
        # Pairs like BTC/USD are provider-specific already; pass them through.
        if "/" in symbol:
            return symbol.upper()
        if provider_name == "stooq":
            return symbol if "." in symbol or symbol.startswith("^") else f"{symbol.lower()}.us"
        if "." in symbol and symbol.lower().endswith(".us"):
            return symbol[: -len(".us")].upper()
        return symbol.upper()
