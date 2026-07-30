"""Offline unit tests for the Stooq client internals.

These do not touch the network. They verify the pieces that must be exactly
right for the real-data integration to work: the proof-of-work solver (must
match the browser's SHA-256 check), the daily-CSV parser (must handle Stooq's
real end-of-day CSV layout), and transport-failure handling (must degrade the
provider rather than escape into the caller's fallback chain).
"""

from __future__ import annotations

import hashlib
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Keep the cache out of ~/.cache during tests; see tests/__init__.py.
if not os.environ.get("PORTFOLIO_RADAR_CACHE"):
    os.environ["PORTFOLIO_RADAR_CACHE"] = tempfile.mkdtemp(prefix="pr-tests-")


from portfolio_radar import MarketData, ProviderUnavailable  # noqa: E402
from portfolio_radar.stooq import Bar, StooqClient, _solve_proof_of_work  # noqa: E402

# A representative slice of Stooq's real daily CSV format for aapl.us.
SAMPLE_CSV = (
    "Date,Open,High,Low,Close,Volume\n"
    "2024-01-02,187.15,188.44,183.885,185.64,82488700\n"
    "2024-01-03,184.22,185.88,183.43,184.25,58414500\n"
    "2024-01-04,182.15,183.0872,180.88,181.91,71983600\n"
)


class ProofOfWorkTest(unittest.TestCase):
    def test_solution_matches_browser_check(self) -> None:
        c = "AAAAAtest-challenge-token"
        difficulty = 3
        n = _solve_proof_of_work(c, difficulty, max_iterations=5_000_000)
        digest = hashlib.sha256(f"{c}{n}".encode()).hexdigest()
        self.assertTrue(digest.startswith("0" * difficulty))

    def test_finds_smallest_solution(self) -> None:
        c = "another-token"
        difficulty = 2
        n = _solve_proof_of_work(c, difficulty, max_iterations=5_000_000)
        for smaller in range(n):
            digest = hashlib.sha256(f"{c}{smaller}".encode()).hexdigest()
            self.assertFalse(digest.startswith("0" * difficulty))


class DailyCsvParsingTest(unittest.TestCase):
    def test_parses_all_rows(self) -> None:
        bars = list(StooqClient._parse_daily_csv(SAMPLE_CSV, "aapl.us"))
        self.assertEqual(len(bars), 3)

    def test_field_mapping(self) -> None:
        first = next(iter(StooqClient._parse_daily_csv(SAMPLE_CSV, "aapl.us")))
        self.assertEqual(
            first,
            Bar(
                date=date(2024, 1, 2),
                open=187.15,
                high=188.44,
                low=183.885,
                close=185.64,
                volume=82488700.0,
            ),
        )

    def test_bars_are_internally_consistent(self) -> None:
        for bar in StooqClient._parse_daily_csv(SAMPLE_CSV, "aapl.us"):
            self.assertTrue(bar.is_valid, bar)

    def test_missing_volume_is_none(self) -> None:
        csv_text = (
            "Date,Open,High,Low,Close,Volume\n"
            "2024-01-02,10,11,9,10.5,\n"
        )
        bar = next(iter(StooqClient._parse_daily_csv(csv_text, "x.us")))
        self.assertIsNone(bar.volume)


class TransportFailureTest(unittest.TestCase):
    """A network failure must degrade the provider, not escape the chain.

    Stooq once let requests' exceptions propagate raw, so a refused connection
    crashed MarketData.daily instead of falling through to the next provider.
    """

    class _ExplodingSession:
        def __init__(self, exc):
            self.exc = exc
            self.headers = {}

        def get(self, *args, **kwargs):
            raise self.exc

        def post(self, *args, **kwargs):
            raise self.exc

    def _client(self, exc):
        return StooqClient(session=self._ExplodingSession(exc))

    def test_connection_error_is_provider_unavailable(self) -> None:
        client = self._client(requests.ConnectionError("refused"))
        with self.assertRaises(ProviderUnavailable):
            client.daily("aapl.us")

    def test_timeout_is_provider_unavailable(self) -> None:
        client = self._client(requests.Timeout("too slow"))
        with self.assertRaises(ProviderUnavailable):
            client.daily("aapl.us")

    def test_chain_falls_through_a_stooq_outage(self) -> None:
        """The end-to-end property the raw exception used to break."""
        bars = [Bar(date=date(2024, 1, 2), open=1, high=2, low=0.5,
                    close=1.5, volume=10)]

        class _Working:
            name = "working"

            def daily(self, symbol, start=None, end=None):
                return bars

        broken = StooqClient(session=self._ExplodingSession(
            requests.ConnectionError("refused")
        ))
        market = MarketData([broken, _Working()], use_cache=False)
        result, provider = market.daily("AAPL")
        self.assertEqual(provider, "working")
        self.assertEqual(result, bars)


if __name__ == "__main__":
    unittest.main(verbosity=2)
