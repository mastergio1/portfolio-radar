"""Command-line entry point for portfolio-radar.

    python -m portfolio_radar portfolio holdings.csv
    python -m portfolio_radar quote AAPL MSFT --days 30
    python -m portfolio_radar cache --clear
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import date, timedelta

from .alphavantage import AlphaVantageClient
from .cache import BarCache
from .market import MarketData
from .models import MarketDataError
from .portfolio import Portfolio, PortfolioError, Valuation
from .stooq import StooqClient
from .tiingo import TiingoClient
from .twelvedata import TwelveDataClient

_PROVIDERS = {
    "stooq": StooqClient,
    "twelvedata": TwelveDataClient,
    "tiingo": TiingoClient,
    "alphavantage": AlphaVantageClient,
}


def _build_market(provider: str | None, no_cache: bool) -> MarketData:
    providers = [_PROVIDERS[provider]()] if provider else None
    return MarketData(providers=providers, use_cache=not no_cache)


def _money(value: float) -> str:
    return f"{value:>14,.2f}"


def _signed(value: float | None, width: int = 12) -> str:
    if value is None:
        return " " * (width - 1) + "-"
    return f"{value:>+{width},.2f}"


def _pct(value: float | None, width: int = 8) -> str:
    if value is None:
        return " " * (width - 1) + "-"
    return f"{value:>+{width - 1}.2f}%"


def _print_portfolio(valuation: Valuation, show_provider: bool,
                     explain: bool = False) -> None:
    header = (
        f"{'SYMBOL':<10}{'QTY':>10}{'COST':>12}{'LAST':>12}"
        f"{'VALUE':>15}{'P&L':>13}{'P&L%':>9}{'DAY':>13}{'DAY%':>9}{'WEIGHT':>9}"
    )
    print(header)
    print("-" * len(header))

    for pos in valuation.positions:
        print(
            f"{pos.symbol:<10}"
            f"{pos.position.quantity:>10,.4g}"
            f"{pos.position.cost_basis:>12,.2f}"
            f"{pos.last.close:>12,.2f}"
            f"{_money(pos.market_value)}"
            f"{_signed(pos.pnl, 13)}"
            f"{_pct(pos.pnl_pct, 9)}"
            f"{_signed(pos.day_change, 13)}"
            f"{_pct(pos.day_change_pct, 9)}"
            f"{_pct(valuation.weight(pos), 9)}"
        )

    print("-" * len(header))
    # A total computed from only some of the holdings is not the portfolio's
    # value. Label it so it can never be mistaken for one.
    partial = bool(valuation.failures)
    label = "PARCIAL" if partial else "TOTAL"
    print(
        f"{label:<10}{'':>10}{valuation.cost:>12,.2f}{'':>12}"
        f"{_money(valuation.market_value)}"
        f"{_signed(valuation.pnl, 13)}"
        f"{_pct(valuation.pnl_pct, 9)}"
        f"{_signed(valuation.day_change, 13)}"
        f"{_pct(valuation.day_change_pct, 9)}"
        f"{_pct(100.0 if valuation.positions else None, 9)}"
    )

    if partial:
        priced = len(valuation.positions)
        total = priced + len(valuation.failures)
        print(
            f"\n*** CIFRAS INCOMPLETAS: {priced} de {total} posiciones valoradas. ***\n"
            f"*** Los totales y pesos de arriba EXCLUYEN las que fallaron.    ***"
        )

    if valuation.positions:
        as_of = max(p.last.date for p in valuation.positions)
        print(f"\nPrecios al {as_of}.")
        if show_provider:
            sources = sorted({p.provider for p in valuation.positions})
            print(f"Fuentes: {', '.join(sources)}")

    if valuation.failures:
        _print_failures(valuation, explain=explain)


# Signatures that identify why a provider refused, mapped to the fix.
_MISSING_KEY_HINTS = ("demo", "requires an api key", "api key")


def _print_failures(valuation: Valuation, explain: bool) -> None:
    """Report failures cause-first.

    Repeating four provider messages per symbol buries the one thing the user
    can act on. Summarise the dominant cause, then offer the detail behind a
    flag.
    """
    failures = valuation.failures
    symbols = [symbol for symbol, _ in failures]
    print(
        f"\nNo se pudo valorar {len(failures)} de "
        f"{len(failures) + len(valuation.positions)} posiciones.",
        file=sys.stderr,
    )

    key_bound = [
        symbol for symbol, reason in failures
        if any(hint in reason.lower() for hint in _MISSING_KEY_HINTS)
    ]

    if len(key_bound) == len(failures):
        print(
            "\nCausa: los proveedores no cubren estos símbolos sin clave de API.\n"
            "Las claves 'demo' incorporadas solo sirven unos pocos símbolos de\n"
            "muestra. Una clave gratuita resuelve todos de una vez:\n"
            "\n"
            "  export TWELVEDATA_API_KEY=tu_clave   https://twelvedata.com/pricing\n"
            "\n"
            "Es gratuita y cubre acciones, ETFs, índices, divisas y cripto.",
            file=sys.stderr,
        )

    print(f"\nSímbolos afectados: {', '.join(symbols)}", file=sys.stderr)

    if explain:
        print("\nDetalle por proveedor:", file=sys.stderr)
        for symbol, reason in failures:
            print(f"\n  {symbol}:", file=sys.stderr)
            for line in reason.splitlines()[1:] or reason.splitlines()[:1]:
                print(f"    {line.strip()}", file=sys.stderr)
    else:
        print("\nDetalle completo por proveedor: --explain", file=sys.stderr)


def _cmd_portfolio(args) -> int:
    try:
        portfolio = Portfolio.load(args.holdings)
    except PortfolioError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    market = _build_market(args.provider, args.no_cache)
    valuation = portfolio.value(market, refresh=args.refresh)

    if not valuation.positions:
        print("error: no se pudo valorar ninguna posición", file=sys.stderr)
        for symbol, reason in valuation.failures:
            print(f"  {symbol}: {reason.splitlines()[0]}", file=sys.stderr)
        return 1

    _print_portfolio(valuation, show_provider=args.show_provider,
                     explain=args.explain)

    if args.movers:
        ranked = [p for p in valuation.by_day_change() if p.day_change_pct is not None]
        if ranked:
            print("\nMayor movimiento del día:")
            for pos in ranked[: args.movers]:
                print(f"  {pos.symbol:<10}{_pct(pos.day_change_pct)}"
                      f"{_signed(pos.day_change, 13)}")
            if len(ranked) > args.movers:
                print("  ...")
                for pos in ranked[-args.movers:]:
                    print(f"  {pos.symbol:<10}{_pct(pos.day_change_pct)}"
                          f"{_signed(pos.day_change, 13)}")

    return 1 if valuation.failures else 0


def _cmd_quote(args) -> int:
    market = _build_market(args.provider, args.no_cache)
    start = date.today() - timedelta(days=args.days)
    failures = 0

    for symbol in args.symbols:
        try:
            bars, provider = market.daily(symbol, start=start, refresh=args.refresh)
        except MarketDataError as exc:
            failures += 1
            print(f"{symbol}: FAILED\n  {exc}", file=sys.stderr)
            continue

        first, last = bars[0], bars[-1]
        change = (last.close - first.close) / first.close * 100
        print(
            f"{symbol:10s} {provider:20s} {len(bars):3d} bars  "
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


# Symbols each provider can serve on its free/demo tier, used to prove that a
# provider is genuinely returning data rather than merely answering.
_PROBE_SYMBOLS = {
    "twelvedata": "AAPL",
    "tiingo": "AAPL",
    "alphavantage": "IBM",
    "stooq": "aapl.us",
}

_KEY_ENV = {
    "twelvedata": "TWELVEDATA_API_KEY",
    "tiingo": "TIINGO_API_KEY",
    "alphavantage": "ALPHAVANTAGE_API_KEY",
}


def _key_state(name: str) -> str:
    env = _KEY_ENV.get(name)
    if env is None:
        return "n/a"
    value = os.environ.get(env, "")
    if not value:
        # Alpha Vantage and Twelve Data fall back to a built-in demo key.
        return "demo" if name in ("twelvedata", "alphavantage") else "missing"
    return "set"


def _cmd_doctor(args) -> int:
    """Probe every provider with a real request and report what works."""
    from .models import MarketDataError as _MDE

    print(f"{'PROVIDER':<14}{'KEY':<10}{'STATUS':<10}DETAIL")
    print("-" * 78)

    working = 0
    for name in ("twelvedata", "tiingo", "alphavantage", "stooq"):
        client = _PROVIDERS[name]()
        symbol = _PROBE_SYMBOLS[name]
        key = _key_state(name)
        start = date.today() - timedelta(days=10)
        try:
            bars = client.daily(symbol, start=start)
        except _MDE as exc:
            reason = str(exc).splitlines()[0]
            status = "SKIPPED" if key == "missing" else "FAILED"
            print(f"{name:<14}{key:<10}{status:<10}{reason[:44]}")
            continue
        except Exception as exc:  # noqa: BLE001 - a probe must never crash
            print(f"{name:<14}{key:<10}{'ERROR':<10}{type(exc).__name__}: {exc}"[:78])
            continue

        if not bars:
            print(f"{name:<14}{key:<10}{'EMPTY':<10}responded but returned no bars")
            continue

        working += 1
        last = bars[-1]
        print(
            f"{name:<14}{key:<10}{'OK':<10}"
            f"{symbol} {last.date} close {last.close:,.2f} ({len(bars)} bars)"
        )

    print("-" * 78)
    print(f"{working} de 4 proveedores sirviendo datos.")

    if _key_state("tiingo") == "missing":
        print(
            "\nTiingo no está verificado porque falta su clave. Es el único\n"
            "proveedor con precios ajustados por splits y dividendos.\n"
            "  1. Consigue una clave gratuita en https://www.tiingo.com\n"
            "  2. export TIINGO_API_KEY=tu_clave\n"
            "  3. Vuelve a ejecutar: python -m portfolio_radar doctor"
        )

    # Zero working providers is the only genuinely broken state.
    return 0 if working else 1


def _cmd_cache(args) -> int:
    cache = BarCache()
    if args.clear:
        removed = cache.clear()
        print(f"Borradas {removed} entradas de {cache.directory}")
        return 0

    try:
        entries = sorted(cache.directory.glob("*.json"))
    except OSError:
        entries = []
    print(f"Directorio: {cache.directory}")
    print(f"Entradas:   {len(entries)}")
    for entry in entries:
        print(f"  {entry.stem}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="portfolio-radar", description="Portfolio tracking on real market data."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--provider",
        choices=sorted(_PROVIDERS),
        help="force one provider instead of the fallback chain",
    )
    common.add_argument(
        "--refresh", action="store_true", help="ignore cached data and refetch"
    )
    common.add_argument(
        "--no-cache", action="store_true", help="neither read nor write the cache"
    )

    p_portfolio = subparsers.add_parser(
        "portfolio", parents=[common], help="value a holdings file"
    )
    p_portfolio.add_argument("holdings", help="path to a .csv or .json holdings file")
    p_portfolio.add_argument(
        "--movers", type=int, default=0, metavar="N",
        help="also list the N biggest daily movers at each end",
    )
    p_portfolio.add_argument(
        "--show-provider", action="store_true", help="report which sources were used"
    )
    p_portfolio.add_argument(
        "--explain", action="store_true",
        help="show every provider's reason for each failed position",
    )
    p_portfolio.set_defaults(func=_cmd_portfolio)

    p_quote = subparsers.add_parser(
        "quote", parents=[common], help="fetch bars for individual symbols"
    )
    p_quote.add_argument("symbols", nargs="+", help="tickers, e.g. AAPL MSFT BTC/USD")
    p_quote.add_argument(
        "--days", type=int, default=30, help="look-back window (default: 30)"
    )
    p_quote.add_argument(
        "--verbose", action="store_true", help="print every bar, not just the latest"
    )
    p_quote.set_defaults(func=_cmd_quote)

    p_doctor = subparsers.add_parser(
        "doctor", help="probe every provider and report which ones work"
    )
    p_doctor.set_defaults(func=_cmd_doctor)

    p_cache = subparsers.add_parser("cache", help="inspect or clear the cache")
    p_cache.add_argument("--clear", action="store_true", help="delete all entries")
    p_cache.set_defaults(func=_cmd_cache)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
