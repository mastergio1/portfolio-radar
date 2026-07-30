"""Offline unit tests for holdings loading and portfolio valuation."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Keep the cache out of ~/.cache during tests; see tests/__init__.py.
if not os.environ.get("PORTFOLIO_RADAR_CACHE"):
    os.environ["PORTFOLIO_RADAR_CACHE"] = tempfile.mkdtemp(prefix="pr-tests-")


from portfolio_radar import (  # noqa: E402
    Bar,
    MarketData,
    Portfolio,
    PortfolioError,
    Position,
)

def bar(day: int, close: float) -> Bar:
    return Bar(
        date=date(2024, 1, day), open=close, high=close, low=close,
        close=close, volume=1000,
    )


class _StubProvider:
    """Serves canned bars per symbol; unknown symbols fail like a real one."""

    name = "stub"

    def __init__(self, series: dict[str, list[Bar]]):
        self.series = series

    def daily(self, symbol, start=None, end=None):
        return self.series.get(symbol.upper(), [])


def market_with(series: dict[str, list[Bar]]) -> MarketData:
    return MarketData([_StubProvider(series)], use_cache=False)


class HoldingsLoadingTest(unittest.TestCase):
    def _write(self, name: str, text: str) -> Path:
        path = Path(self._tmp.name) / name
        path.write_text(text)
        return path

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_loads_csv(self) -> None:
        path = self._write(
            "h.csv", "symbol,quantity,cost_basis\nAAPL,10,150.25\nMSFT,5,300\n"
        )
        portfolio = Portfolio.load(path)
        self.assertEqual(
            portfolio.positions,
            [
                Position("AAPL", 10.0, 150.25),
                Position("MSFT", 5.0, 300.0),
            ],
        )

    def test_accepts_column_aliases(self) -> None:
        path = self._write("h.csv", "ticker,shares,price\naapl,10,150.25\n")
        self.assertEqual(Portfolio.load(path).positions[0], Position("AAPL", 10.0, 150.25))

    def test_tolerates_thousands_separators_and_dollar_sign(self) -> None:
        path = self._write("h.csv", "symbol,quantity,cost_basis\nBTC/USD,1,\"$42,000\"\n")
        self.assertEqual(Portfolio.load(path).positions[0].cost_basis, 42000.0)

    def test_ignores_blank_lines(self) -> None:
        path = self._write("h.csv", "symbol,quantity,cost_basis\n\nAAPL,10,150\n\n")
        self.assertEqual(len(Portfolio.load(path).positions), 1)

    def test_loads_json_list(self) -> None:
        path = self._write(
            "h.json", '[{"symbol":"AAPL","quantity":10,"cost_basis":150.25}]'
        )
        self.assertEqual(Portfolio.load(path).positions[0], Position("AAPL", 10.0, 150.25))

    def test_loads_json_object(self) -> None:
        path = self._write(
            "h.json", '{"positions":[{"symbol":"AAPL","quantity":2,"cost_basis":1}]}'
        )
        self.assertEqual(len(Portfolio.load(path).positions), 1)

    def test_missing_file(self) -> None:
        with self.assertRaises(PortfolioError):
            Portfolio.load(Path(self._tmp.name) / "nope.csv")

    def test_missing_column(self) -> None:
        path = self._write("h.csv", "symbol,quantity\nAAPL,10\n")
        with self.assertRaises(PortfolioError):
            Portfolio.load(path)

    def test_non_numeric_quantity(self) -> None:
        path = self._write("h.csv", "symbol,quantity,cost_basis\nAAPL,many,150\n")
        with self.assertRaises(PortfolioError):
            Portfolio.load(path)

    def test_negative_quantity_rejected(self) -> None:
        path = self._write("h.csv", "symbol,quantity,cost_basis\nAAPL,-5,150\n")
        with self.assertRaises(PortfolioError):
            Portfolio.load(path)

    def test_empty_portfolio_rejected(self) -> None:
        path = self._write("h.csv", "symbol,quantity,cost_basis\n")
        with self.assertRaises(PortfolioError):
            Portfolio.load(path)

    def test_invalid_json(self) -> None:
        path = self._write("h.json", "{not json")
        with self.assertRaises(PortfolioError):
            Portfolio.load(path)


class ValuationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.portfolio = Portfolio([
            Position("AAPL", 10.0, 100.0),   # cost 1000
            Position("MSFT", 5.0, 200.0),    # cost 1000
        ])
        self.market = market_with({
            "AAPL": [bar(2, 100.0), bar(3, 110.0)],  # value 1100, day +100
            "MSFT": [bar(2, 200.0), bar(3, 190.0)],  # value  950, day  -50
        })

    def test_position_level_numbers(self) -> None:
        valuation = self.portfolio.value(self.market)
        aapl = next(p for p in valuation.positions if p.symbol == "AAPL")
        self.assertEqual(aapl.market_value, 1100.0)
        self.assertEqual(aapl.cost, 1000.0)
        self.assertEqual(aapl.pnl, 100.0)
        self.assertAlmostEqual(aapl.pnl_pct, 10.0)
        self.assertAlmostEqual(aapl.day_change, 100.0)
        self.assertAlmostEqual(aapl.day_change_pct, 10.0)

    def test_loss_is_negative(self) -> None:
        valuation = self.portfolio.value(self.market)
        msft = next(p for p in valuation.positions if p.symbol == "MSFT")
        self.assertEqual(msft.pnl, -50.0)
        self.assertAlmostEqual(msft.pnl_pct, -5.0)
        self.assertAlmostEqual(msft.day_change, -50.0)

    def test_totals(self) -> None:
        valuation = self.portfolio.value(self.market)
        self.assertEqual(valuation.market_value, 2050.0)
        self.assertEqual(valuation.cost, 2000.0)
        self.assertEqual(valuation.pnl, 50.0)
        self.assertAlmostEqual(valuation.pnl_pct, 2.5)
        self.assertAlmostEqual(valuation.day_change, 50.0)

    def test_day_change_pct_is_relative_to_yesterday(self) -> None:
        valuation = self.portfolio.value(self.market)
        # Yesterday: 10*100 + 5*200 = 2000; today 2050 -> +2.5%
        self.assertAlmostEqual(valuation.day_change_pct, 2.5)

    def test_weights_sum_to_one_hundred(self) -> None:
        valuation = self.portfolio.value(self.market)
        total = sum(valuation.weight(p) for p in valuation.positions)
        self.assertAlmostEqual(total, 100.0)

    def test_single_bar_has_no_day_change(self) -> None:
        portfolio = Portfolio([Position("AAPL", 1.0, 50.0)])
        valuation = portfolio.value(market_with({"AAPL": [bar(3, 60.0)]}))
        position = valuation.positions[0]
        self.assertIsNone(position.day_change)
        self.assertIsNone(position.day_change_pct)
        self.assertEqual(valuation.day_change, 0.0, "unknown day moves count as zero")

    def test_unpriceable_symbol_is_collected_not_raised(self) -> None:
        portfolio = Portfolio([
            Position("AAPL", 10.0, 100.0),
            Position("NOPE", 1.0, 1.0),
        ])
        valuation = portfolio.value(self.market)
        self.assertEqual([p.symbol for p in valuation.positions], ["AAPL"])
        self.assertEqual(len(valuation.failures), 1)
        self.assertEqual(valuation.failures[0][0], "NOPE")

    def test_totals_ignore_failed_positions(self) -> None:
        portfolio = Portfolio([
            Position("AAPL", 10.0, 100.0),
            Position("NOPE", 1.0, 999.0),
        ])
        valuation = portfolio.value(self.market)
        self.assertEqual(valuation.cost, 1000.0, "failed position must not count")

    def test_zero_cost_position_has_no_pnl_pct(self) -> None:
        portfolio = Portfolio([Position("AAPL", 10.0, 0.0)])
        valuation = portfolio.value(self.market)
        self.assertIsNone(valuation.positions[0].pnl_pct)

    def test_movers_are_ranked_by_day_move(self) -> None:
        valuation = self.portfolio.value(self.market)
        ranked = [p.symbol for p in valuation.by_day_change()]
        self.assertEqual(ranked, ["AAPL", "MSFT"])

    def test_fractional_quantities(self) -> None:
        portfolio = Portfolio([Position("BTC/USD", 0.25, 40000.0)])
        market = market_with({"BTC/USD": [bar(2, 60000.0), bar(3, 64000.0)]})
        position = portfolio.value(market).positions[0]
        self.assertEqual(position.market_value, 16000.0)
        self.assertEqual(position.cost, 10000.0)


class EmptyValuationTest(unittest.TestCase):
    def test_all_failures_yields_zero_totals(self) -> None:
        portfolio = Portfolio([Position("NOPE", 1.0, 1.0)])
        valuation = portfolio.value(market_with({}))
        self.assertEqual(valuation.positions, [])
        self.assertEqual(valuation.market_value, 0.0)
        self.assertIsNone(valuation.pnl_pct)
        self.assertIsNone(valuation.day_change_pct)
        self.assertEqual(len(valuation.failures), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
