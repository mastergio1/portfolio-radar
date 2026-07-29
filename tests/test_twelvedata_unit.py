"""Offline unit tests for the Twelve Data provider."""

from __future__ import annotations

import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from portfolio_radar import Bar, MarketDataError, ProviderUnavailable  # noqa: E402
from portfolio_radar.twelvedata import TwelveDataClient  # noqa: E402


class _FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def json(self):
        return self._payload


class _FakeSession:
    def __init__(self, payload):
        self.payload = payload
        self.last_params = None
        self.headers = {}

    def get(self, url, params=None, timeout=None):
        self.last_params = params
        return _FakeResponse(self.payload)


# Twelve Data returns newest-first.
SAMPLE = {
    "meta": {"symbol": "AAPL"},
    "values": [
        {"datetime": "2024-01-04", "open": "182.15", "high": "183.09",
         "low": "180.88", "close": "181.91", "volume": "71983600"},
        {"datetime": "2024-01-03", "open": "184.22", "high": "185.88",
         "low": "183.43", "close": "184.25", "volume": "58414500"},
        {"datetime": "2024-01-02", "open": "187.15", "high": "188.44",
         "low": "183.88", "close": "185.64", "volume": "82488700"},
    ],
}


class TwelveDataParsingTest(unittest.TestCase):
    def _client(self, payload=SAMPLE):
        session = _FakeSession(payload)
        return TwelveDataClient(api_key="test", session=session), session

    def test_sorts_ascending(self) -> None:
        client, _ = self._client()
        bars = client.daily("AAPL")
        self.assertEqual(
            [b.date for b in bars],
            [date(2024, 1, 2), date(2024, 1, 3), date(2024, 1, 4)],
        )

    def test_field_mapping(self) -> None:
        client, _ = self._client()
        self.assertEqual(
            client.daily("AAPL")[0],
            Bar(date=date(2024, 1, 2), open=187.15, high=188.44,
                low=183.88, close=185.64, volume=82488700.0),
        )

    def test_bars_are_internally_consistent(self) -> None:
        client, _ = self._client()
        for bar in client.daily("AAPL"):
            self.assertTrue(bar.is_valid, bar)

    def test_missing_volume_becomes_none(self) -> None:
        payload = {"values": [
            {"datetime": "2024-01-02", "open": "1.10", "high": "1.12",
             "low": "1.09", "close": "1.11"},
        ]}
        client, _ = self._client(payload)
        self.assertIsNone(client.daily("EUR/USD")[0].volume)

    def test_datetime_with_time_component(self) -> None:
        payload = {"values": [
            {"datetime": "2024-01-02 09:30:00", "open": "1", "high": "2",
             "low": "0.5", "close": "1.5", "volume": "10"},
        ]}
        client, _ = self._client(payload)
        self.assertEqual(client.daily("X")[0].date, date(2024, 1, 2))

    def test_date_filtering(self) -> None:
        client, _ = self._client()
        bars = client.daily("AAPL", start=date(2024, 1, 3), end=date(2024, 1, 3))
        self.assertEqual([b.date for b in bars], [date(2024, 1, 3)])

    def test_auth_error_is_provider_unavailable(self) -> None:
        client, _ = self._client({"code": 401, "message": "demo key", "status": "error"})
        with self.assertRaises(ProviderUnavailable):
            client.daily("MSFT")

    def test_quota_error_is_provider_unavailable(self) -> None:
        client, _ = self._client({"code": 429, "message": "limit", "status": "error"})
        with self.assertRaises(ProviderUnavailable):
            client.daily("MSFT")

    def test_unknown_symbol_is_data_error(self) -> None:
        client, _ = self._client({"code": 404, "message": "not found", "status": "error"})
        with self.assertRaises(MarketDataError) as ctx:
            client.daily("NOPE")
        self.assertNotIsInstance(ctx.exception, ProviderUnavailable)

    def test_start_and_end_are_sent(self) -> None:
        client, session = self._client()
        client.daily("AAPL", start=date(2024, 1, 1), end=date(2024, 1, 31))
        self.assertEqual(session.last_params["start_date"], "2024-01-01")
        self.assertEqual(session.last_params["end_date"], "2024-01-31")


if __name__ == "__main__":
    unittest.main(verbosity=2)
