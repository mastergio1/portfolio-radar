"""Offline unit tests for CLI reporting.

These cover a property that matters more than formatting: a report built from
only some of the holdings must never look like a complete one. A stress run
with demo keys priced 5 of 15 positions and still printed `TOTAL` with weights
summing to 100%, which reads as a whole portfolio.
"""

from __future__ import annotations

import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Keep the cache out of ~/.cache during tests; see tests/__init__.py.
if not os.environ.get("PORTFOLIO_RADAR_CACHE"):
    os.environ["PORTFOLIO_RADAR_CACHE"] = tempfile.mkdtemp(prefix="pr-tests-")


from portfolio_radar import Bar, Position, PositionValue, Valuation  # noqa: E402
from portfolio_radar.cli import _print_portfolio  # noqa: E402


def _priced(symbol: str, qty: float, cost: float, close: float) -> PositionValue:
    bar = Bar(date=date(2024, 1, 3), open=close, high=close, low=close,
              close=close, volume=100)
    prev = Bar(date=date(2024, 1, 2), open=close, high=close, low=close,
               close=close, volume=100)
    return PositionValue(
        position=Position(symbol, qty, cost), last=bar, previous=prev,
        provider="twelvedata",
    )


def render(valuation: Valuation, explain: bool = False) -> tuple[str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        _print_portfolio(valuation, show_provider=False, explain=explain)
    return out.getvalue(), err.getvalue()


COMPLETE = Valuation(positions=[_priced("AAPL", 10, 100, 110)], failures=[])

PARTIAL = Valuation(
    positions=[_priced("AAPL", 10, 100, 110)],
    failures=[
        ("SPY", "no provider could serve 'SPY':\n  twelvedata: demo key only"),
        ("NVDA", "no provider could serve 'NVDA':\n  twelvedata: demo key only"),
    ],
)


class CompleteReportTest(unittest.TestCase):
    def test_labels_the_total_as_total(self) -> None:
        out, _ = render(COMPLETE)
        self.assertIn("TOTAL", out)
        self.assertNotIn("PARCIAL", out)

    def test_no_incompleteness_warning(self) -> None:
        out, _ = render(COMPLETE)
        self.assertNotIn("INCOMPLETAS", out)

    def test_no_failure_section(self) -> None:
        _, err = render(COMPLETE)
        self.assertEqual(err, "")


class PartialReportTest(unittest.TestCase):
    def test_total_is_relabelled_partial(self) -> None:
        out, _ = render(PARTIAL)
        self.assertIn("PARCIAL", out)

    def test_warns_that_figures_are_incomplete(self) -> None:
        out, _ = render(PARTIAL)
        self.assertIn("INCOMPLETAS", out)

    def test_states_how_many_of_how_many(self) -> None:
        out, _ = render(PARTIAL)
        self.assertIn("1 de 3", out, "must say 1 priced of 3 held")

    def test_warning_appears_next_to_the_numbers(self) -> None:
        """On stdout, not stderr, so a redirect cannot separate them."""
        out, _ = render(PARTIAL)
        self.assertIn("PARCIAL", out)
        self.assertIn("EXCLUYEN", out)

    def test_lists_the_affected_symbols(self) -> None:
        _, err = render(PARTIAL)
        self.assertIn("SPY", err)
        self.assertIn("NVDA", err)

    def test_summarises_the_actionable_cause(self) -> None:
        _, err = render(PARTIAL)
        self.assertIn("TWELVEDATA_API_KEY", err)

    def test_detail_is_hidden_by_default(self) -> None:
        _, err = render(PARTIAL, explain=False)
        self.assertIn("--explain", err)
        self.assertNotIn("Detalle por proveedor", err)

    def test_explain_shows_every_provider_reason(self) -> None:
        _, err = render(PARTIAL, explain=True)
        self.assertIn("Detalle por proveedor", err)
        self.assertIn("demo key only", err)

    def test_reasons_are_not_truncated_to_a_useless_first_line(self) -> None:
        """The first line is just 'no provider could serve X:' — no reason."""
        _, err = render(PARTIAL, explain=True)
        self.assertIn("twelvedata", err, "the per-provider reason must survive")


class NonKeyFailureTest(unittest.TestCase):
    """A failure unrelated to API keys must not suggest getting a key."""

    def test_no_key_advice_for_an_unknown_symbol(self) -> None:
        valuation = Valuation(
            positions=[_priced("AAPL", 10, 100, 110)],
            failures=[("ZZZZ", "no provider could serve 'ZZZZ':\n"
                               "  twelvedata: symbol not found")],
        )
        _, err = render(valuation)
        self.assertNotIn("TWELVEDATA_API_KEY", err)
        self.assertIn("ZZZZ", err)


if __name__ == "__main__":
    unittest.main(verbosity=2)
