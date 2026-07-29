"""Offline unit tests for the Tiingo provider.

Tiingo has no demo key, so the success path is exercised against its
documented payload shape rather than the live service.
"""

from __future__ import annotations

import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from portfolio_radar import Bar, MarketDataError, ProviderUnavailable  # noqa: E402
from portfolio_radar.tiingo import TiingoClient  # noqa: E402


class _FakeResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code
        self.text = str(payload)

    def json(self):
        if self._payload is None:
            raise ValueError("no json")
        return self._payload


class _FakeSession:
    def __init__(self, payload, status_code=200):
        self.payload = payload
        self.status_code = status_code
        self.last_params = None
        self.last_url = None
        self.headers = {}

    def get(self, url, params=None, timeout=None):
        self.last_url = url
        self.last_params = params
        return _FakeResponse(self.payload, self.status_code)


# Documented Tiingo shape: ascending, ISO timestamps, raw + adjusted fields.
SAMPLE = [
    {
        "date": "2024-01-02T00:00:00.000Z",
        "open": 187.15, "high": 188.44, "low": 183.885, "close": 185.64,
        "volume": 82488700,
        "adjOpen": 93.57, "adjHigh": 94.22, "adjLow": 91.94, "adjClose": 92.82,
        "adjVolume": 164977400,
    },
    {
        "date": "2024-01-03T00:00:00.000Z",
        "open": 184.22, "high": 185.88, "low": 183.43, "close": 184.25,
        "volume": 58414500,
        "adjOpen": 92.11, "adjHigh": 92.94, "adjLow": 91.71, "adjClose": 92.12,
        "adjVolume": 116829000,
    },
]


class TiingoParsingTest(unittest.TestCase):
    def _client(self, payload=SAMPLE, status_code=200, **kwargs):
        session = _FakeSession(payload, status_code)
        kwargs.setdefault("api_key", "test-key")
        return TiingoClient(session=session, **kwargs), session

    def test_parses_iso_timestamps(self) -> None:
        client, _ = self._client()
        self.assertEqual(
            [b.date for b in client.daily("AAPL")],
            [date(2024, 1, 2), date(2024, 1, 3)],
        )

    def test_raw_field_mapping(self) -> None:
        client, _ = self._client()
        self.assertEqual(
            client.daily("AAPL")[0],
            Bar(date=date(2024, 1, 2), open=187.15, high=188.44,
                low=183.885, close=185.64, volume=82488700.0),
        )

    def test_adjusted_field_mapping(self) -> None:
        client, _ = self._client()
        bar = client.daily("AAPL", adjusted=True)[0]
        self.assertEqual(bar.close, 92.82)
        self.assertEqual(bar.open, 93.57)
        self.assertEqual(bar.volume, 164977400.0)

    def test_adjusted_can_be_set_on_the_client(self) -> None:
        client, _ = self._client(adjusted=True)
        self.assertEqual(client.daily("AAPL")[0].close, 92.82)

    def test_bars_are_internally_consistent(self) -> None:
        client, _ = self._client()
        for adjusted in (False, True):
            for bar in client.daily("AAPL", adjusted=adjusted):
                self.assertTrue(bar.is_valid, bar)

    def test_sorts_ascending_even_if_payload_is_reversed(self) -> None:
        client, _ = self._client(list(reversed(SAMPLE)))
        self.assertEqual(
            [b.date for b in client.daily("AAPL")],
            [date(2024, 1, 2), date(2024, 1, 3)],
        )

    def test_symbol_is_lowercased_in_url(self) -> None:
        client, session = self._client()
        client.daily("AAPL")
        self.assertTrue(session.last_url.endswith("/daily/aapl/prices"))

    def test_dates_are_sent_as_iso(self) -> None:
        client, session = self._client()
        client.daily("AAPL", start=date(2024, 1, 1), end=date(2024, 1, 31))
        self.assertEqual(session.last_params["startDate"], "2024-01-01")
        self.assertEqual(session.last_params["endDate"], "2024-01-31")


class TiingoErrorTest(unittest.TestCase):
    def _client(self, payload, status_code, api_key="test-key"):
        return TiingoClient(api_key=api_key, session=_FakeSession(payload, status_code))

    def test_missing_key_is_provider_unavailable_without_a_request(self) -> None:
        session = _FakeSession(SAMPLE)
        client = TiingoClient(api_key="", session=session)
        with self.assertRaises(ProviderUnavailable):
            client.daily("AAPL")
        self.assertIsNone(session.last_url, "should not hit the network")

    def test_invalid_token_is_provider_unavailable(self) -> None:
        client = self._client({"detail": "Invalid token."}, 403)
        with self.assertRaises(ProviderUnavailable) as ctx:
            client.daily("AAPL")
        self.assertIn("Invalid token", str(ctx.exception))

    def test_rate_limit_is_provider_unavailable(self) -> None:
        client = self._client({"detail": "too many requests"}, 429)
        with self.assertRaises(ProviderUnavailable):
            client.daily("AAPL")

    def test_unknown_ticker_is_data_error(self) -> None:
        client = self._client({"detail": "Ticker not found"}, 404)
        with self.assertRaises(MarketDataError) as ctx:
            client.daily("NOPE")
        self.assertNotIsInstance(ctx.exception, ProviderUnavailable)

    def test_empty_list_is_data_error(self) -> None:
        client = self._client([], 200)
        with self.assertRaises(MarketDataError):
            client.daily("AAPL")

    def test_non_list_payload_is_data_error(self) -> None:
        client = self._client({"unexpected": True}, 200)
        with self.assertRaises(MarketDataError):
            client.daily("AAPL")


if __name__ == "__main__":
    unittest.main(verbosity=2)
