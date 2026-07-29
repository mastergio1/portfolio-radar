"""Portfolio holdings and valuation.

A portfolio is a list of :class:`Position` records — what you own and what you
paid — loaded from a CSV or JSON file. Valuing it against live market data
gives per-position and total profit/loss plus the day's move.

The holdings file is deliberately plain so it stays editable by hand or in a
spreadsheet:

.. code-block:: text

    symbol,quantity,cost_basis
    AAPL,10,150.25
    MSFT,5,300.00
    BTC/USD,0.25,42000

``cost_basis`` is the price paid **per unit**. All positions are assumed to be
in one currency; mixing currencies would need FX conversion, which this does
not do.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from .market import MarketData
from .models import Bar, MarketDataError

# Accepted column spellings, so a hand-written file is forgiving.
_SYMBOL_KEYS = ("symbol", "ticker")
_QUANTITY_KEYS = ("quantity", "qty", "shares", "units")
_COST_KEYS = ("cost_basis", "cost", "price", "buy_price", "avg_price")

# Enough history to have a previous close even across a long weekend.
_LOOKBACK = timedelta(days=10)


class PortfolioError(RuntimeError):
    """The holdings file is missing, malformed, or empty."""


@dataclass(frozen=True)
class Position:
    """A holding: how much of ``symbol`` you own and what you paid per unit."""

    symbol: str
    quantity: float
    cost_basis: float

    @property
    def cost(self) -> float:
        return self.quantity * self.cost_basis


@dataclass(frozen=True)
class PositionValue:
    """A position priced against the latest available bar."""

    position: Position
    last: Bar
    previous: Bar | None
    provider: str

    @property
    def symbol(self) -> str:
        return self.position.symbol

    @property
    def market_value(self) -> float:
        return self.position.quantity * self.last.close

    @property
    def cost(self) -> float:
        return self.position.cost

    @property
    def pnl(self) -> float:
        return self.market_value - self.cost

    @property
    def pnl_pct(self) -> float | None:
        if self.cost == 0:
            return None
        return self.pnl / self.cost * 100

    @property
    def day_change(self) -> float | None:
        """Value gained or lost since the previous close."""
        if self.previous is None:
            return None
        return (self.last.close - self.previous.close) * self.position.quantity

    @property
    def day_change_pct(self) -> float | None:
        if self.previous is None or self.previous.close == 0:
            return None
        return (self.last.close - self.previous.close) / self.previous.close * 100

    @property
    def weight_basis(self) -> float:
        return self.market_value


@dataclass(frozen=True)
class Valuation:
    """The whole portfolio priced, plus whatever could not be priced."""

    positions: list[PositionValue]
    failures: list[tuple[str, str]]

    @property
    def market_value(self) -> float:
        return sum(p.market_value for p in self.positions)

    @property
    def cost(self) -> float:
        return sum(p.cost for p in self.positions)

    @property
    def pnl(self) -> float:
        return self.market_value - self.cost

    @property
    def pnl_pct(self) -> float | None:
        if self.cost == 0:
            return None
        return self.pnl / self.cost * 100

    @property
    def day_change(self) -> float:
        return sum(p.day_change or 0.0 for p in self.positions)

    @property
    def day_change_pct(self) -> float | None:
        """Day move as a share of yesterday's portfolio value."""
        previous_value = self.market_value - self.day_change
        if previous_value == 0:
            return None
        return self.day_change / previous_value * 100

    def weight(self, position: PositionValue) -> float | None:
        """``position``'s share of total market value, as a percentage."""
        total = self.market_value
        if total == 0:
            return None
        return position.market_value / total * 100

    def by_day_change(self) -> list[PositionValue]:
        """Positions ordered by the day's move, biggest gain first."""
        return sorted(
            self.positions,
            key=lambda p: p.day_change_pct if p.day_change_pct is not None else 0.0,
            reverse=True,
        )


class Portfolio:
    """A set of positions, loadable from CSV or JSON."""

    def __init__(self, positions: list[Position]) -> None:
        if not positions:
            raise PortfolioError("portfolio has no positions")
        self.positions = positions

    # -- loading -----------------------------------------------------------

    @classmethod
    def load(cls, path: Path | str) -> Portfolio:
        """Load holdings from ``path``; format follows the file extension."""
        path = Path(path)
        if not path.exists():
            raise PortfolioError(f"holdings file not found: {path}")
        try:
            text = path.read_text()
        except OSError as exc:
            raise PortfolioError(f"cannot read {path}: {exc}") from exc

        if path.suffix.lower() == ".json":
            return cls(cls._parse_json(text, path))
        return cls(cls._parse_csv(text, path))

    @staticmethod
    def _first(row: dict, keys: tuple[str, ...], path: Path) -> str:
        normalised = {
            (k or "").strip().lower(): v for k, v in row.items() if k is not None
        }
        for key in keys:
            value = normalised.get(key)
            if value not in (None, ""):
                return str(value)
        raise PortfolioError(
            f"{path}: row {row!r} is missing one of {'/'.join(keys)}"
        )

    @classmethod
    def _row_to_position(cls, row: dict, path: Path) -> Position:
        symbol = cls._first(row, _SYMBOL_KEYS, path).strip().upper()
        quantity_raw = cls._first(row, _QUANTITY_KEYS, path)
        cost_raw = cls._first(row, _COST_KEYS, path)
        try:
            quantity = float(str(quantity_raw).replace(",", ""))
            cost_basis = float(str(cost_raw).replace(",", "").lstrip("$"))
        except ValueError as exc:
            raise PortfolioError(
                f"{path}: cannot read numbers from {row!r} ({exc})"
            ) from exc
        if quantity <= 0:
            raise PortfolioError(f"{path}: quantity must be positive for {symbol}")
        if cost_basis < 0:
            raise PortfolioError(f"{path}: cost cannot be negative for {symbol}")
        return Position(symbol=symbol, quantity=quantity, cost_basis=cost_basis)

    @classmethod
    def _parse_csv(cls, text: str, path: Path) -> list[Position]:
        reader = csv.DictReader(line for line in text.splitlines() if line.strip())
        if reader.fieldnames is None:
            raise PortfolioError(f"{path}: file is empty")
        return [cls._row_to_position(row, path) for row in reader]

    @classmethod
    def _parse_json(cls, text: str, path: Path) -> list[Position]:
        try:
            payload = json.loads(text)
        except ValueError as exc:
            raise PortfolioError(f"{path}: invalid JSON ({exc})") from exc
        rows = payload.get("positions") if isinstance(payload, dict) else payload
        if not isinstance(rows, list):
            raise PortfolioError(
                f"{path}: expected a list of positions or {{'positions': [...]}}"
            )
        return [cls._row_to_position(row, path) for row in rows]

    # -- valuation ---------------------------------------------------------

    def value(
        self,
        market: MarketData | None = None,
        refresh: bool = False,
        today: date | None = None,
    ) -> Valuation:
        """Price every position, collecting rather than raising on failures."""
        market = market or MarketData()
        start = (today or date.today()) - _LOOKBACK
        priced: list[PositionValue] = []
        failures: list[tuple[str, str]] = []

        for position in self.positions:
            try:
                bars, provider = market.daily(
                    position.symbol, start=start, refresh=refresh
                )
            except MarketDataError as exc:
                failures.append((position.symbol, str(exc)))
                continue
            priced.append(
                PositionValue(
                    position=position,
                    last=bars[-1],
                    previous=bars[-2] if len(bars) >= 2 else None,
                    provider=provider,
                )
            )

        return Valuation(positions=priced, failures=failures)
