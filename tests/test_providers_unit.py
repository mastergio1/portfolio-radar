"""Offline unit tests for the Alpha Vantage provider and the fallback chain."""

from __future__ import annotations

import os
import tempfile
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Keep the cache out of ~/.cache during tests; see tests/__init__.py.
if not os.environ.get("PORTFOLIO_RADAR_CACHE"):
    os.environ["PORTFOLIO_RADAR_CACHE"] = tempfile.mkdtemp(prefix="pr-tests-")


from portfolio_radar import (  # noqa: E402
    AlphaVantageClient,
    Bar,
    MarketData,
    MarketDataError,
    ProviderUnavailable,
)


class _FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def json(self):
        return self._payload


class _FakeSession:
    """Stands in for requests.Session, returning a canned payload."""

    def __init__(self, payload):
        self.payload = payload
        self.last_params = None
        self.headers = {}

    def get(self, url, params=None, timeout=None):
        self.last_params = params
        return _FakeResponse(self.payload)

    def setdefault(self, *_args):  # pragma: no cover - headers shim
        pass


SAMPLE_PAYLOAD = {
    "Meta Data": {"2. Symbol": "IBM"},
    "Time Series (Daily)": {
        # Deliberately unsorted to prove the client sorts ascending.
        "2024-01-04": {
            "1. open": "182.15", "2. high": "183.09", "3. low": "180.88",
            "4. close": "181.91", "5. volume": "71983600",
        },
        "2024-01-02": {
            "1. open": "187.15", "2. high": "188.44", "3. low": "183.88",
            "4. close": "185.64", "5. volume": "82488700",
        },
        "2024-01-03": {
            "1. open": "184.22", "2. high": "185.88", "3. low": "183.43",
            "4. close": "184.25", "5. volume": "58414500",
        },
    },
}


class AlphaVantageParsingTest(unittest.TestCase):
    def _client(self, payload=SAMPLE_PAYLOAD):
        session = _FakeSession(payload)
        client = AlphaVantageClient(api_key="test", session=session)
        return client, session

    def test_parses_and_sorts_bars(self) -> None:
        client, _ = self._client()
        bars = client.daily("IBM")
        self.assertEqual([b.date for b in bars],
                         [date(2024, 1, 2), date(2024, 1, 3), date(2024, 1, 4)])

    def test_field_mapping(self) -> None:
        client, _ = self._client()
        first = client.daily("IBM")[0]
        self.assertEqual(
            first,
            Bar(date=date(2024, 1, 2), open=187.15, high=188.44,
                low=183.88, close=185.64, volume=82488700.0),
        )

    def test_date_filtering(self) -> None:
        client, _ = self._client()
        bars = client.daily("IBM", start=date(2024, 1, 3), end=date(2024, 1, 3))
        self.assertEqual([b.date for b in bars], [date(2024, 1, 3)])

    def test_rate_limit_note_is_provider_unavailable(self) -> None:
        client, _ = self._client({"Note": "call frequency limit reached"})
        with self.assertRaises(ProviderUnavailable):
            client.daily("IBM")

    def test_demo_key_restriction_is_provider_unavailable(self) -> None:
        client, _ = self._client({"Information": "The **demo** API key ..."})
        with self.assertRaises(ProviderUnavailable):
            client.daily("AAPL")

    def test_outputsize_omitted_unless_full_history(self) -> None:
        client, session = self._client()
        client.daily("IBM")
        self.assertNotIn("outputsize", session.last_params)
        client.daily("IBM", full_history=True)
        self.assertEqual(session.last_params["outputsize"], "full")


class _StubProvider:
    def __init__(self, name, bars=None, error=None):
        self.name = name
        self._bars = bars or []
        self._error = error
        self.calls = []

    def daily(self, symbol, start=None, end=None):
        self.calls.append(symbol)
        if self._error:
            raise self._error
        return self._bars


ONE_BAR = [Bar(date=date(2024, 1, 2), open=1, high=2, low=0.5, close=1.5, volume=10)]


class FallbackChainTest(unittest.TestCase):
    def test_uses_first_available_provider(self) -> None:
        first = _StubProvider("stooq", bars=ONE_BAR)
        second = _StubProvider("alphavantage", bars=ONE_BAR)
        bars, provider = MarketData([first, second], use_cache=False).daily("IBM")
        self.assertEqual(provider, "stooq")
        self.assertEqual(bars, ONE_BAR)
        self.assertEqual(second.calls, [], "second provider should not be called")

    def test_falls_back_when_provider_unavailable(self) -> None:
        first = _StubProvider("stooq", error=ProviderUnavailable("blocked"))
        second = _StubProvider("alphavantage", bars=ONE_BAR)
        bars, provider = MarketData([first, second], use_cache=False).daily("IBM")
        self.assertEqual(provider, "alphavantage")
        self.assertEqual(bars, ONE_BAR)

    def test_falls_back_on_empty_result(self) -> None:
        first = _StubProvider("stooq", bars=[])
        second = _StubProvider("alphavantage", bars=ONE_BAR)
        _, provider = MarketData([first, second], use_cache=False).daily("IBM")
        self.assertEqual(provider, "alphavantage")

    def test_raises_with_every_reason_when_all_fail(self) -> None:
        first = _StubProvider("stooq", error=ProviderUnavailable("blocked"))
        second = _StubProvider("alphavantage", error=ProviderUnavailable("no key"))
        with self.assertRaises(MarketDataError) as ctx:
            MarketData([first, second], use_cache=False).daily("IBM")
        message = str(ctx.exception)
        self.assertIn("blocked", message)
        self.assertIn("no key", message)


class SymbolTranslationTest(unittest.TestCase):
    def test_stooq_suffixes_us_tickers(self) -> None:
        self.assertEqual(MarketData.symbol_for("IBM", "stooq"), "ibm.us")

    def test_stooq_passes_through_qualified_symbols(self) -> None:
        self.assertEqual(MarketData.symbol_for("aapl.us", "stooq"), "aapl.us")
        self.assertEqual(MarketData.symbol_for("^spx", "stooq"), "^spx")

    def test_alphavantage_strips_us_suffix(self) -> None:
        self.assertEqual(MarketData.symbol_for("aapl.us", "alphavantage"), "AAPL")
        self.assertEqual(MarketData.symbol_for("ibm", "alphavantage"), "IBM")


if __name__ == "__main__":
    unittest.main(verbosity=2)
