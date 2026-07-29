"""Real-data integration test for the Stooq client.

This test talks to the live Stooq service (it is *not* mocked) and validates
that portfolio-radar can pull genuine end-of-day data, clearing Stooq's
proof-of-work anti-bot challenge along the way.

Run it directly::

    python -m tests.test_stooq_real

or via unittest::

    python -m unittest tests.test_stooq_real -v

If the network egress is blocked by Stooq (``StooqAccessDenied``), the test is
reported as *skipped* with a clear reason rather than a hard failure, since
that reflects an environment/network limitation rather than a code defect.
"""

from __future__ import annotations

import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from portfolio_radar import Bar, StooqAccessDenied, StooqClient  # noqa: E402

SYMBOLS = ["aapl.us", "msft.us", "spy.us"]


class StooqRealDataTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = StooqClient()

    def _fetch(self, symbol: str) -> list[Bar]:
        start = date.today() - timedelta(days=30)
        try:
            return self.client.daily(symbol, start=start)
        except StooqAccessDenied as exc:
            self.skipTest(f"Stooq blocked this network for {symbol}: {exc}")

    def test_returns_recent_bars(self) -> None:
        bars = self._fetch("aapl.us")
        self.assertGreater(len(bars), 0, "expected at least one bar")
        # Data should be reasonably fresh (within the last ~2 weeks of trading).
        latest = max(b.date for b in bars)
        self.assertGreaterEqual(
            latest,
            date.today() - timedelta(days=14),
            f"latest bar {latest} is unexpectedly stale",
        )

    def test_bars_are_internally_consistent(self) -> None:
        bars = self._fetch("msft.us")
        self.assertTrue(bars, "expected data for msft.us")
        for bar in bars:
            self.assertTrue(
                bar.is_valid,
                f"OHLC inconsistency on {bar.date}: {bar}",
            )
            self.assertGreater(bar.close, 0.0)

    def test_dates_are_sorted_ascending(self) -> None:
        bars = self._fetch("spy.us")
        dates = [b.date for b in bars]
        self.assertEqual(dates, sorted(dates), "dates should be ascending")
        self.assertEqual(len(dates), len(set(dates)), "dates should be unique")


def _main() -> int:
    """Run the suite and print a human-readable summary of real data pulled."""
    print("Fetching REAL end-of-day data from Stooq ...\n")
    client = StooqClient()
    any_ok = False
    for symbol in SYMBOLS:
        try:
            bars = client.daily(symbol, start=date.today() - timedelta(days=15))
        except StooqAccessDenied as exc:
            print(f"  {symbol:8s}  BLOCKED  {exc}")
            continue
        except Exception as exc:  # noqa: BLE001 - surface any real failure
            print(f"  {symbol:8s}  ERROR    {type(exc).__name__}: {exc}")
            continue
        any_ok = True
        if bars:
            last = bars[-1]
            print(
                f"  {symbol:8s}  OK       {len(bars):3d} bars, "
                f"last {last.date} close={last.close}"
            )
        else:
            print(f"  {symbol:8s}  EMPTY    no bars returned")

    print()
    if not any_ok:
        print(
            "No real data retrieved. The Stooq proof-of-work challenge was "
            "handled, but downloads were denied at the network level."
        )
    print("Running assertion suite:\n")
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.TestLoader().loadTestsFromTestCase(StooqRealDataTest)
    )
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(_main())
