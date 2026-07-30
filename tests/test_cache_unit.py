"""Offline unit tests for the on-disk bar cache."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Keep the cache out of ~/.cache during tests; see tests/__init__.py.
if not os.environ.get("PORTFOLIO_RADAR_CACHE"):
    os.environ["PORTFOLIO_RADAR_CACHE"] = tempfile.mkdtemp(prefix="pr-tests-")


from portfolio_radar import Bar, BarCache, MarketData, ProviderUnavailable  # noqa: E402

BARS = [
    Bar(date=date(2024, 1, 2), open=1.0, high=2.0, low=0.5, close=1.5, volume=100),
    Bar(date=date(2024, 1, 3), open=1.5, high=2.5, low=1.0, close=2.0, volume=200),
    Bar(date=date(2024, 1, 4), open=2.0, high=3.0, low=1.5, close=2.5, volume=None),
]


class BarCacheTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.cache = BarCache(directory=self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_miss_on_empty_cache(self) -> None:
        self.assertIsNone(self.cache.get("AAPL"))

    def test_round_trip(self) -> None:
        self.cache.put("AAPL", BARS, "twelvedata")
        hit = self.cache.get("AAPL")
        self.assertIsNotNone(hit)
        bars, provider = hit
        self.assertEqual(bars, BARS)
        self.assertEqual(provider, "twelvedata")

    def test_preserves_none_volume(self) -> None:
        self.cache.put("AAPL", BARS, "twelvedata")
        bars, _ = self.cache.get("AAPL")
        self.assertIsNone(bars[-1].volume)

    def test_expires_after_ttl(self) -> None:
        stale = datetime.now() - timedelta(hours=13)
        self.cache.put("AAPL", BARS, "twelvedata", now=stale)
        self.assertIsNone(self.cache.get("AAPL"))

    def test_fresh_within_ttl(self) -> None:
        recent = datetime.now() - timedelta(hours=1)
        self.cache.put("AAPL", BARS, "twelvedata", now=recent)
        self.assertIsNotNone(self.cache.get("AAPL"))

    def test_filters_to_requested_window(self) -> None:
        self.cache.put("AAPL", BARS, "twelvedata")
        bars, _ = self.cache.get("AAPL", start=date(2024, 1, 3), end=date(2024, 1, 3))
        self.assertEqual([b.date for b in bars], [date(2024, 1, 3)])

    def test_miss_when_entry_starts_too_late(self) -> None:
        # Entry only covers from Jan 3; a request from Jan 1 needs a refetch.
        self.cache.put("AAPL", BARS, "twelvedata", start=date(2024, 1, 3))
        self.assertIsNone(self.cache.get("AAPL", start=date(2024, 1, 1)))

    def test_hit_when_entry_starts_earlier(self) -> None:
        self.cache.put("AAPL", BARS, "twelvedata", start=date(2024, 1, 1))
        self.assertIsNotNone(self.cache.get("AAPL", start=date(2024, 1, 3)))

    def test_unbounded_entry_serves_bounded_request(self) -> None:
        self.cache.put("AAPL", BARS, "twelvedata", start=None)
        self.assertIsNotNone(self.cache.get("AAPL", start=date(2024, 1, 3)))

    def test_bounded_entry_cannot_serve_unbounded_request(self) -> None:
        self.cache.put("AAPL", BARS, "twelvedata", start=date(2024, 1, 1))
        self.assertIsNone(self.cache.get("AAPL", start=None))

    def test_miss_when_window_selects_nothing(self) -> None:
        self.cache.put("AAPL", BARS, "twelvedata")
        self.assertIsNone(self.cache.get("AAPL", end=date(2020, 1, 1)))

    def test_symbols_with_slashes_stay_inside_the_directory(self) -> None:
        self.cache.put("BTC/USD", BARS, "twelvedata")
        path = self.cache.path_for("BTC/USD")
        self.assertEqual(path.parent, Path(self._tmp.name))
        self.assertNotIn("/", path.name)
        self.assertIsNotNone(self.cache.get("BTC/USD"))

    def test_symbol_lookup_is_case_insensitive(self) -> None:
        self.cache.put("aapl", BARS, "twelvedata")
        self.assertIsNotNone(self.cache.get("AAPL"))

    def test_corrupt_entry_is_a_miss_not_a_crash(self) -> None:
        self.cache.path_for("AAPL").write_text("{not json")
        self.assertIsNone(self.cache.get("AAPL"))

    def test_entry_missing_fields_is_a_miss(self) -> None:
        self.cache.path_for("AAPL").write_text('{"bars": []}')
        self.assertIsNone(self.cache.get("AAPL"))

    def test_entry_without_a_version_is_a_miss(self) -> None:
        """Guards against entries left by an older build being misread."""
        self.cache.put("AAPL", BARS, "twelvedata")
        path = self.cache.path_for("AAPL")
        payload = json.loads(path.read_text())
        del payload["version"]
        path.write_text(json.dumps(payload))
        self.assertIsNone(self.cache.get("AAPL"))

    def test_entry_with_a_future_version_is_a_miss(self) -> None:
        self.cache.put("AAPL", BARS, "twelvedata")
        path = self.cache.path_for("AAPL")
        payload = json.loads(path.read_text())
        payload["version"] = 999
        path.write_text(json.dumps(payload))
        self.assertIsNone(self.cache.get("AAPL"))

    def test_json_list_payload_is_a_miss(self) -> None:
        self.cache.path_for("AAPL").write_text("[]")
        self.assertIsNone(self.cache.get("AAPL"))

    def test_clear_removes_entries(self) -> None:
        self.cache.put("AAPL", BARS, "twelvedata")
        self.cache.put("MSFT", BARS, "twelvedata")
        self.assertEqual(self.cache.clear(), 2)
        self.assertIsNone(self.cache.get("AAPL"))

    def test_put_leaves_no_temp_files_behind(self) -> None:
        self.cache.put("AAPL", BARS, "twelvedata")
        leftovers = list(Path(self._tmp.name).glob("*.tmp"))
        self.assertEqual(leftovers, [], "temp files must be renamed into place")

    def test_concurrent_writers_use_distinct_temp_paths(self) -> None:
        """Two processes writing one symbol must not share a temp filename."""
        import os as _os
        from unittest import mock

        path = self.cache.path_for("AAPL")
        with mock.patch.object(_os, "getpid", return_value=111):
            self.cache.put("AAPL", BARS, "twelvedata")
        with mock.patch.object(_os, "getpid", return_value=222):
            self.cache.put("AAPL", BARS, "twelvedata")
        self.assertTrue(path.exists())
        self.assertEqual(list(Path(self._tmp.name).glob("*.tmp")), [])

    def test_put_survives_an_unwritable_directory(self) -> None:
        cache = BarCache(directory="/proc/nonexistent/nope")
        cache.put("AAPL", BARS, "twelvedata")  # must not raise
        self.assertIsNone(cache.get("AAPL"))


class _CountingProvider:
    name = "counting"

    def __init__(self, bars=BARS):
        self.bars = bars
        self.calls = 0

    def daily(self, symbol, start=None, end=None):
        self.calls += 1
        return self.bars


class MarketDataCachingTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.cache = BarCache(directory=self._tmp.name)
        self.provider = _CountingProvider()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _market(self):
        return MarketData([self.provider], cache=self.cache)

    def test_second_call_is_served_from_cache(self) -> None:
        market = self._market()
        market.daily("AAPL")
        bars, provider = market.daily("AAPL")
        self.assertEqual(self.provider.calls, 1, "provider should be hit once")
        self.assertEqual(bars, BARS)
        self.assertTrue(provider.endswith("+cache"))

    def test_refresh_bypasses_cache(self) -> None:
        market = self._market()
        market.daily("AAPL")
        _, provider = market.daily("AAPL", refresh=True)
        self.assertEqual(self.provider.calls, 2)
        self.assertEqual(provider, "counting")

    def test_cache_can_be_disabled(self) -> None:
        market = MarketData([self.provider], use_cache=False)
        market.daily("AAPL")
        market.daily("AAPL")
        self.assertEqual(self.provider.calls, 2)

    def test_cache_is_not_populated_on_failure(self) -> None:
        class Failing:
            name = "failing"

            def daily(self, symbol, start=None, end=None):
                raise ProviderUnavailable("nope")

        market = MarketData([Failing()], cache=self.cache)
        with self.assertRaises(Exception):
            market.daily("AAPL")
        self.assertIsNone(self.cache.get("AAPL"))


class CacheIsolationTest(unittest.TestCase):
    """The suite must never read or write the real user cache."""

    def test_cache_is_redirected_for_tests(self) -> None:
        from portfolio_radar.cache import default_cache_dir

        override = os.environ.get("PORTFOLIO_RADAR_CACHE")
        self.assertTrue(override, "tests/__init__.py must redirect the cache")
        self.assertEqual(default_cache_dir(), Path(override))

    def test_default_cache_is_not_the_home_directory(self) -> None:
        from portfolio_radar.cache import default_cache_dir

        real = Path("~/.cache/portfolio-radar").expanduser()
        self.assertNotEqual(default_cache_dir(), real)


class SymbolTranslationTest(unittest.TestCase):
    def test_share_class_uses_a_dash_for_stooq(self) -> None:
        self.assertEqual(MarketData.symbol_for("BRK.B", "stooq"), "brk-b.us")

    def test_plain_ticker_for_stooq(self) -> None:
        self.assertEqual(MarketData.symbol_for("AAPL", "stooq"), "aapl.us")

    def test_already_qualified_symbol_is_lowercased(self) -> None:
        self.assertEqual(MarketData.symbol_for("AAPL.US", "stooq"), "aapl.us")

    def test_index_passes_through(self) -> None:
        self.assertEqual(MarketData.symbol_for("^spx", "stooq"), "^spx")

    def test_pair_passes_through(self) -> None:
        self.assertEqual(MarketData.symbol_for("btc/usd", "twelvedata"), "BTC/USD")

    def test_us_suffix_stripped_for_other_providers(self) -> None:
        self.assertEqual(MarketData.symbol_for("aapl.us", "twelvedata"), "AAPL")


if __name__ == "__main__":
    unittest.main(verbosity=2)
