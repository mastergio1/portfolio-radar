"""Command-line entry point for portfolio-radar.

    python -m portfolio_radar AAPL MSFT --days 30
    python -m portfolio_radar AAPL --provider stooq   # force a single source

Run it from a network Stooq serves (e.g. your own machine) and ``stooq`` needs
no API key or quota. From cloud/data-center networks Stooq denies downloads, so
the default provider chain falls through to Twelve Data or Alpha Vantage.
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta

from .alphavantage import AlphaVantageClient
from .market import MarketData
from .models import MarketDataError
from .stooq import StooqClient
from .tiingo import TiingoClient
from .twelvedata import TwelveDataClient

_PROVIDERS = {
    "stooq": StooqClient,
    "twelvedata": TwelveDataClient,
    "tiingo": TiingoClient,
    "alphavantage": AlphaVantageClient,
}


def _build_market(provider: str | None) -> MarketData:
    if provider is None:
        return MarketData()
    return MarketData([_PROVIDERS[provider]()])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="portfolio-radar",
        description="Fetch real end-of-day market data.",
    )
    parser.add_argument("symbols", nargs="+", help="tickers, e.g. AAPL MSFT BTC/USD")
    parser.add_argument(
        "--days", type=int, default=30, help="look-back window (default: 30)"
    )
    parser.add_argument(
        "--provider",
        choices=sorted(_PROVIDERS),
        help="force one provider instead of the fallback chain",
    )
    parser.add_argument(
        "--verbose", action="store_true", help="print every bar, not just the latest"
    )
    args = parser.parse_args(argv)

    market = _build_market(args.provider)
    start = date.today() - timedelta(days=args.days)
    failures = 0

    for symbol in args.symbols:
        try:
            bars, provider = market.daily(symbol, start=start)
        except MarketDataError as exc:
            failures += 1
            print(f"{symbol}: FAILED\n  {exc}", file=sys.stderr)
            continue

        first, last = bars[0], bars[-1]
        change = (last.close - first.close) / first.close * 100
        print(
            f"{symbol:10s} {provider:13s} {len(bars):3d} bars  "
            f"{first.date} -> {last.date}  "
            f"close {last.close:,.2f}  ({change:+.2f}% over window)"
        )
        if args.verbose:
            for bar in bars:
                vol = f"{bar.volume:,.0f}" if bar.volume is not None else "n/a"
                print(
                    f"    {bar.date}  O={bar.open:<12,.4f} H={bar.high:<12,.4f} "
                    f"L={bar.low:<12,.4f} C={bar.close:<12,.4f} V={vol}"
                )

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
