"""Provider-agnostic market-data access with automatic fallback and caching.

portfolio-radar does not depend on any single upstream. Providers are tried in
order; one that reports :class:`ProviderUnavailable` (rate limit, missing key,
refused download) hands off to the next, so one dead source does not take the
whole tool down.

Results are cached on disk by default, which is what keeps a realistic
portfolio inside the providers' free per-minute allowances.
"""

from __future__ import annotations

from datetime import date

from .alphavantage import AlphaVantageClient
from .cache import BarCache
from .models import Bar, MarketDataError, ProviderUnavailable
from .stooq import StooqClient
from .tiingo import TiingoClient
from .twelvedata import TwelveDataClient


def default_providers() -> list:
    """Providers in preference order.

    Twelve Data leads on coverage and free quota. Stooq comes last despite
    needing no key: as of 2026-07-29 it refuses downloads outright, so trying
    it first cost roughly 1.2s per symbol for a guaranteed failure.
    """
    return [
        TwelveDataClient(),
        TiingoClient(),
        AlphaVantageClient(),
        StooqClient(),
    ]


class MarketData:
    """Fetches end-of-day bars from the first provider that can serve them."""

    def __init__(
        self,
        providers: list | None = None,
        cache: BarCache | None = None,
        use_cache: bool = True,
    ) -> None:
        self.providers = providers if providers is not None else default_providers()
        # Pass use_cache=False (or cache=None with use_cache=False) for tests
        # and for callers that must hit the network every time.
        if cache is not None:
            self.cache = cache
        else:
            self.cache = BarCache() if use_cache else None

    def daily(
        self,
        symbol: str,
        start: date | None = None,
        end: date | None = None,
        refresh: bool = False,
    ) -> tuple[list[Bar], str]:
        """Return ``(bars, provider_name)`` for ``symbol``.

        ``provider_name`` is suffixed with ``+cache`` when the data came from
        disk. Pass ``refresh=True`` to bypass a cached entry.

        Raises :class:`MarketDataError` listing each provider's reason if none
        of them could serve the request.
        """
        if self.cache is not None and not refresh:
            hit = self.cache.get(symbol, start=start, end=end)
            if hit is not None:
                bars, provider = hit
                return bars, f"{provider}+cache"

        reasons = []
        for provider in self.providers:
            ticker = self.symbol_for(symbol, provider.name)
            try:
                bars = provider.daily(ticker, start=start, end=end)
            except ProviderUnavailable as exc:
                reasons.append(f"{provider.name}: {exc}")
                continue
            if bars:
                if self.cache is not None:
                    self.cache.put(symbol, bars, provider.name, start=start)
                return bars, provider.name
            reasons.append(f"{provider.name}: returned no bars for {ticker!r}")

        raise MarketDataError(
            f"no provider could serve {symbol!r}:\n  " + "\n  ".join(reasons)
        )

    @staticmethod
    def symbol_for(symbol: str, provider_name: str) -> str:
        """Translate a plain ticker into a provider's symbol convention."""
        # Pairs like BTC/USD are provider-specific already; pass them through.
        if "/" in symbol:
            return symbol.upper()

        if provider_name == "stooq":
            # Stooq spells share classes with a dash (BRK.B -> brk-b.us) and
            # takes indices verbatim.
            if symbol.startswith("^"):
                return symbol
            lower = symbol.lower()
            if lower.endswith(".us"):
                return lower
            return f"{lower.replace('.', '-')}.us"

        if symbol.lower().endswith(".us"):
            return symbol[: -len(".us")].upper()
        return symbol.upper()
