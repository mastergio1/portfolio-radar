"""Integration test against live market data.

This test is *not* mocked: it pulls real end-of-day OHLCV through
:class:`MarketData`, walking the provider chain until one serves the request.
Caching is disabled throughout, so it can never be satisfied by data a
previous run left on disk.

Run it directly::

    python -m tests.test_real_data

or via unittest::

    python -m unittest tests.test_real_data -v

Symbols default to ones the providers' built-in ``demo`` keys cover, so the
test works with no credentials. Set ``TWELVEDATA_API_KEY`` (free) and
``RADAR_TEST_SYMBOLS`` to exercise any other tickers.
"""

from __future__ import annotations

import os
import tempfile
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Keep the cache out of ~/.cache during tests; see tests/__init__.py.
if not os.environ.get("PORTFOLIO_RADAR_CACHE"):
    os.environ["PORTFOLIO_RADAR_CACHE"] = tempfile.mkdtemp(prefix="pr-tests-")


from portfolio_radar import (  # noqa: E402
    Bar,
    MarketData,
    MarketDataError,
    ProviderUnavailable,
    TiingoClient,
)

# Defaults span equities, an ETF, crypto and forex, and are chosen to be
# reachable with the providers' built-in demo keys (no credentials needed).
SYMBOLS = os.environ.get(
    "RADAR_TEST_SYMBOLS", "AAPL,IBM,QQQ,BTC/USD,EUR/USD"
).split(",")

# Markets can be closed for long weekends/holidays, so "fresh" allows slack.
MAX_STALENESS = timedelta(days=7)

# Providers timestamp bars in the exchange's timezone, which for 24h markets
# (forex, crypto) can already be on tomorrow's date relative to local time.
MAX_LOOKAHEAD = timedelta(days=1)


class RealMarketDataTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        # Caching off: this test exists to prove live fetching works, so it
        # must never be satisfied by a previous run's data on disk.
        cls.market = MarketData(use_cache=False)
        cls.fetched: dict[str, tuple[list[Bar], str]] = {}
        for symbol in SYMBOLS:
            cls.fetched[symbol] = cls.market.daily(
                symbol, start=date.today() - timedelta(days=30)
            )

    def test_returns_bars_for_every_symbol(self) -> None:
        for symbol, (bars, provider) in self.fetched.items():
            with self.subTest(symbol=symbol):
                self.assertGreater(len(bars), 0, f"no bars for {symbol}")
                self.assertIn(provider, {"stooq", "twelvedata", "alphavantage"})

    def test_data_is_recent(self) -> None:
        for symbol, (bars, _) in self.fetched.items():
            with self.subTest(symbol=symbol):
                latest = max(b.date for b in bars)
                self.assertGreaterEqual(
                    latest,
                    date.today() - MAX_STALENESS,
                    f"{symbol}: latest bar {latest} is stale",
                )
                self.assertLessEqual(
                    latest,
                    date.today() + MAX_LOOKAHEAD,
                    f"{symbol}: bar dated implausibly far in the future",
                )

    def test_bars_are_internally_consistent(self) -> None:
        for symbol, (bars, _) in self.fetched.items():
            for bar in bars:
                with self.subTest(symbol=symbol, day=bar.date):
                    self.assertTrue(bar.is_valid, f"OHLC inconsistency: {bar}")
                    self.assertGreater(bar.close, 0.0)
                    if bar.volume is not None:
                        self.assertGreaterEqual(bar.volume, 0.0)

    def test_dates_are_sorted_and_unique(self) -> None:
        for symbol, (bars, _) in self.fetched.items():
            with self.subTest(symbol=symbol):
                dates = [b.date for b in bars]
                self.assertEqual(dates, sorted(dates), "dates must be ascending")
                self.assertEqual(len(dates), len(set(dates)), "dates must be unique")

    def test_date_range_is_respected(self) -> None:
        cutoff = date.today() - timedelta(days=30)
        for symbol, (bars, _) in self.fetched.items():
            with self.subTest(symbol=symbol):
                self.assertTrue(
                    all(b.date >= cutoff for b in bars),
                    f"{symbol}: bars returned before requested start",
                )

    def test_prices_move_but_stay_plausible(self) -> None:
        """Real series vary day to day without absurd single-day jumps."""
        for symbol, (bars, _) in self.fetched.items():
            if len(bars) < 3:
                continue
            closes = [b.close for b in bars]
            with self.subTest(symbol=symbol):
                self.assertGreater(
                    len(set(closes)), 1, f"{symbol}: closes are all identical"
                )
                for prev, curr in zip(bars, bars[1:]):
                    move = abs(curr.close - prev.close) / prev.close
                    self.assertLess(
                        move, 0.5, f"{symbol}: implausible {move:.0%} move on {curr.date}"
                    )


class TiingoLiveTest(unittest.TestCase):
    """Closes the one provider gap: Tiingo has no demo key.

    Without TIINGO_API_KEY these skip, and the Tiingo client stays verified
    only against its documented payload shape. Set the key and this exercises
    the real service, including the adjusted-price path no other provider has.
    """

    @classmethod
    def setUpClass(cls) -> None:
        if not os.environ.get("TIINGO_API_KEY"):
            raise unittest.SkipTest(
                "TIINGO_API_KEY not set — free key at https://www.tiingo.com"
            )
        cls.client = TiingoClient()
        cls.start = date.today() - timedelta(days=30)

        # Fail once, clearly, on a rejected key rather than letting every test
        # below fail for a reason that has nothing to do with what it asserts.
        try:
            cls.client.daily("AAPL", start=cls.start)
        except ProviderUnavailable as exc:
            raise AssertionError(
                f"TIINGO_API_KEY is set but Tiingo rejected it: {exc}"
            ) from exc

    def test_returns_recent_bars(self) -> None:
        bars = self.client.daily("AAPL", start=self.start)
        self.assertGreater(len(bars), 0)
        latest = max(b.date for b in bars)
        self.assertGreaterEqual(latest, date.today() - MAX_STALENESS)

    def test_bars_are_consistent_and_ordered(self) -> None:
        bars = self.client.daily("AAPL", start=self.start)
        dates = [b.date for b in bars]
        self.assertEqual(dates, sorted(dates))
        for bar in bars:
            self.assertTrue(bar.is_valid, f"OHLC inconsistency: {bar}")
            self.assertGreater(bar.close, 0.0)

    def test_adjusted_prices_are_served(self) -> None:
        """The reason Tiingo is in the chain at all."""
        raw = self.client.daily("AAPL", start=self.start, adjusted=False)
        adjusted = self.client.daily("AAPL", start=self.start, adjusted=True)
        self.assertEqual(len(raw), len(adjusted))
        for bar in adjusted:
            self.assertTrue(bar.is_valid, f"adjusted OHLC inconsistency: {bar}")
            self.assertGreater(bar.close, 0.0)

    def test_unknown_ticker_is_a_data_error_not_a_provider_failure(self) -> None:
        with self.assertRaises(MarketDataError) as ctx:
            self.client.daily("ZZZZNOTAREALTICKER")
        self.assertNotIsInstance(ctx.exception, ProviderUnavailable)


def _main() -> int:
    print("Fetching REAL end-of-day market data ...\n")
    market = MarketData(use_cache=False)
    for symbol in SYMBOLS:
        try:
            bars, provider = market.daily(
                symbol, start=date.today() - timedelta(days=10)
            )
        except Exception as exc:  # noqa: BLE001 - surface the full reason
            print(f"  {symbol:6s} FAILED via all providers:\n    {exc}\n")
            continue
        last = bars[-1]
        vol = f"{last.volume:,.0f}" if last.volume is not None else "n/a"
        print(
            f"  {symbol:6s} via {provider:13s} {len(bars):2d} bars | "
            f"last {last.date}  O={last.open} H={last.high} "
            f"L={last.low} C={last.close} V={vol}"
        )

    print("\nRunning assertion suite:\n")
    loader = unittest.TestLoader()
    suite = unittest.TestSuite([
        loader.loadTestsFromTestCase(RealMarketDataTest),
        loader.loadTestsFromTestCase(TiingoLiveTest),
    ])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(_main())
