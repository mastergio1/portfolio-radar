"""On-disk cache for end-of-day bars.

End-of-day data only changes once a day, but the free tiers this project runs
on are tight — Twelve Data allows roughly eight requests a minute — so a
portfolio of a dozen symbols can exhaust the per-minute allowance in a single
run. Caching closes turn repeated runs into zero-request operations and keeps
a realistic portfolio inside the quota.

Entries are plain JSON under ``~/.cache/portfolio-radar`` (override with
``PORTFOLIO_RADAR_CACHE``), so they are trivial to inspect or delete.
"""

from __future__ import annotations

import json
import os
import re
from datetime import date, datetime, timedelta
from pathlib import Path

from .models import Bar

_DEFAULT_TTL_HOURS = 12.0

# Bumped whenever the entry layout changes. Entries written without a matching
# version are ignored rather than misread, which also discards anything left
# behind by an older build.
_FORMAT_VERSION = 1

# Symbols like BTC/USD or ^SPX must not escape the cache directory.
_UNSAFE = re.compile(r"[^A-Za-z0-9._-]")


def default_cache_dir() -> Path:
    """Return the cache directory, honouring the usual environment overrides."""
    override = os.environ.get("PORTFOLIO_RADAR_CACHE")
    if override:
        return Path(override).expanduser()
    base = os.environ.get("XDG_CACHE_HOME") or "~/.cache"
    return Path(base).expanduser() / "portfolio-radar"


class BarCache:
    """Caches per-symbol bar lists on disk with a time-to-live."""

    def __init__(
        self,
        directory: Path | str | None = None,
        ttl_hours: float = _DEFAULT_TTL_HOURS,
    ) -> None:
        self.directory = Path(directory) if directory else default_cache_dir()
        self.ttl = timedelta(hours=ttl_hours)

    # -- paths -------------------------------------------------------------

    def path_for(self, symbol: str) -> Path:
        safe = _UNSAFE.sub("_", symbol.upper())
        return self.directory / f"{safe}.json"

    # -- read/write --------------------------------------------------------

    def get(
        self,
        symbol: str,
        start: date | None = None,
        end: date | None = None,
        now: datetime | None = None,
    ) -> tuple[list[Bar], str] | None:
        """Return ``(bars, provider)`` if a fresh, wide-enough entry exists."""
        path = self.path_for(symbol)
        try:
            raw = json.loads(path.read_text())
        except (OSError, ValueError):
            return None

        if not isinstance(raw, dict) or raw.get("version") != _FORMAT_VERSION:
            return None

        try:
            fetched_at = datetime.fromisoformat(raw["fetched_at"])
            cached_start = raw["start"]
            provider = raw["provider"]
            rows = raw["bars"]
        except (KeyError, TypeError, ValueError):
            return None

        if (now or datetime.now()) - fetched_at > self.ttl:
            return None

        # The entry must cover at least the requested window. An entry fetched
        # without a start covers everything the provider had.
        if cached_start is not None:
            if start is None:
                return None
            if date.fromisoformat(cached_start) > start:
                return None

        try:
            bars = [self._bar_from(row) for row in rows]
        except (KeyError, TypeError, ValueError):
            return None

        if start is not None:
            bars = [b for b in bars if b.date >= start]
        if end is not None:
            bars = [b for b in bars if b.date <= end]
        if not bars:
            return None
        return bars, provider

    def put(
        self,
        symbol: str,
        bars: list[Bar],
        provider: str,
        start: date | None = None,
        now: datetime | None = None,
    ) -> None:
        """Store ``bars`` for ``symbol``. Cache failures are never fatal."""
        payload = {
            "version": _FORMAT_VERSION,
            "symbol": symbol,
            "provider": provider,
            "fetched_at": (now or datetime.now()).isoformat(),
            "start": start.isoformat() if start else None,
            "bars": [self._bar_to(b) for b in bars],
        }
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            path = self.path_for(symbol)
            # Write via a temp file so a crash cannot leave a torn entry. The
            # pid keeps two concurrent runs from clobbering each other's temp.
            tmp = path.with_suffix(f".{os.getpid()}.tmp")
            tmp.write_text(json.dumps(payload))
            tmp.replace(path)
        except OSError:
            pass

    def clear(self) -> int:
        """Delete every cached entry. Returns how many files were removed."""
        removed = 0
        try:
            entries = list(self.directory.glob("*.json"))
        except OSError:
            return 0
        for entry in entries:
            try:
                entry.unlink()
                removed += 1
            except OSError:
                pass
        return removed

    # -- serialisation -----------------------------------------------------

    @staticmethod
    def _bar_to(bar: Bar) -> dict:
        return {
            "date": bar.date.isoformat(),
            "open": bar.open,
            "high": bar.high,
            "low": bar.low,
            "close": bar.close,
            "volume": bar.volume,
        }

    @staticmethod
    def _bar_from(row: dict) -> Bar:
        return Bar(
            date=date.fromisoformat(row["date"]),
            open=float(row["open"]),
            high=float(row["high"]),
            low=float(row["low"]),
            close=float(row["close"]),
            volume=float(row["volume"]) if row.get("volume") is not None else None,
        )
