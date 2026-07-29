"""Stooq market-data client for portfolio-radar.

Stooq (https://stooq.com) publishes free end-of-day OHLCV data as CSV via
``/q/d/l/``.  The download endpoints sit behind a JavaScript proof-of-work
anti-bot challenge: the first response to a fresh session is a small HTML page
that asks the browser to find an integer ``n`` such that
``SHA-256(c + n)`` (hex) starts with ``d`` leading zeros, then POST ``c`` and
``n`` to ``/__verify``.  A successful verify sets an ``auth`` cookie that
unlocks subsequent requests in the same session.

This client reproduces that flow in pure Python so callers get real Stooq data
without a headless browser.  It also surfaces a distinct error when Stooq
answers a verified request with "Access denied" — which is what Stooq returns
for download requests coming from blocked networks (e.g. data-center / cloud
egress IPs) even after the challenge has been solved.
"""

from __future__ import annotations

import csv
import hashlib
import io
import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Iterable

import requests

STOOQ_ORIGIN = "https://stooq.com"

# A realistic desktop User-Agent; Stooq serves the challenge regardless, but a
# browser-like UA avoids other heuristics rejecting the request outright.
_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

# Patterns to pull the challenge parameters out of the interstitial HTML.
_CHALLENGE_MARKER = "crypto.subtle"
_CHALLENGE_C = re.compile(r'c="([^"]+)"')
_CHALLENGE_D = re.compile(r",d=(\d+)")

# Phrases Stooq uses to deny an otherwise-verified request (EN / PL sites).
_ACCESS_DENIED = ("Access denied", "Odmowa dostępu")


class StooqError(RuntimeError):
    """Base class for all Stooq client errors."""


class StooqChallengeError(StooqError):
    """The anti-bot proof-of-work challenge could not be solved/cleared."""


class StooqAccessDenied(StooqError):
    """Stooq denied the request after the challenge was cleared.

    This is typically an IP/network-level block on Stooq's side (data-center
    or cloud egress addresses are commonly blocked for bulk downloads), not a
    problem with the symbol or the request itself.
    """


@dataclass(frozen=True)
class Bar:
    """A single end-of-day OHLCV observation."""

    date: date
    open: float
    high: float
    low: float
    close: float
    volume: float | None

    @property
    def is_valid(self) -> bool:
        """True when the OHLC relationships are internally consistent."""
        return (
            self.low <= self.open <= self.high
            and self.low <= self.close <= self.high
            and self.low <= self.high
        )


def _solve_proof_of_work(c: str, difficulty: int, max_iterations: int) -> int:
    """Find ``n`` such that hex(SHA-256(c + str(n))) starts with ``difficulty`` zeros."""
    prefix = "0" * difficulty
    for n in range(max_iterations):
        digest = hashlib.sha256(f"{c}{n}".encode()).hexdigest()
        if digest.startswith(prefix):
            return n
    raise StooqChallengeError(
        f"proof-of-work not solved within {max_iterations} iterations "
        f"(difficulty={difficulty})"
    )


class StooqClient:
    """Fetches real end-of-day data from Stooq, clearing the PoW challenge."""

    def __init__(
        self,
        origin: str = STOOQ_ORIGIN,
        session: requests.Session | None = None,
        timeout: float = 30.0,
        max_pow_iterations: int = 5_000_000,
    ) -> None:
        self.origin = origin.rstrip("/")
        self.timeout = timeout
        self.max_pow_iterations = max_pow_iterations
        self.session = session or requests.Session()
        self.session.headers.setdefault("User-Agent", _USER_AGENT)

    # -- low level ---------------------------------------------------------

    def _clear_challenge(self, html: str, referer: str) -> None:
        """Solve the PoW in ``html`` and POST the answer to ``/__verify``."""
        c_match = _CHALLENGE_C.search(html)
        d_match = _CHALLENGE_D.search(html)
        if not c_match or not d_match:
            raise StooqChallengeError("challenge page present but unparseable")
        c = c_match.group(1)
        difficulty = int(d_match.group(1))
        n = _solve_proof_of_work(c, difficulty, self.max_pow_iterations)
        resp = self.session.post(
            f"{self.origin}/__verify",
            data={"c": c, "n": n},
            headers={"Referer": referer},
            timeout=self.timeout,
        )
        if resp.status_code != 200 or resp.text.strip().lower() != "ok":
            raise StooqChallengeError(
                f"verify rejected proof-of-work (status={resp.status_code}, "
                f"body={resp.text[:80]!r})"
            )

    def _get_text(self, path: str) -> str:
        """GET ``path`` from Stooq, transparently clearing the challenge once."""
        url = f"{self.origin}{path}"
        resp = self.session.get(url, timeout=self.timeout)
        if _CHALLENGE_MARKER in resp.text:
            self._clear_challenge(resp.text, referer=url)
            resp = self.session.get(url, timeout=self.timeout)
            if _CHALLENGE_MARKER in resp.text:
                raise StooqChallengeError("still challenged after verify")

        body = resp.text
        stripped = body.strip()
        if any(stripped.startswith(msg) for msg in _ACCESS_DENIED):
            raise StooqAccessDenied(
                "Stooq denied the request after clearing the challenge "
                f"(url={url}); this is usually an IP/network-level block."
            )
        # The CSV endpoint always answers with text/CSV. An HTML page here means
        # Stooq served a block/interstitial decoy (e.g. "page does not exist")
        # instead of data — which blocked networks also receive.
        if stripped.startswith("<"):
            raise StooqAccessDenied(
                "Stooq returned an HTML error/interstitial page instead of CSV "
                f"(url={url}); this is usually an IP/network-level block."
            )
        return body

    # -- public API --------------------------------------------------------

    def daily(
        self,
        symbol: str,
        start: date | None = None,
        end: date | None = None,
    ) -> list[Bar]:
        """Return daily OHLCV bars for ``symbol`` (e.g. ``"aapl.us"``).

        ``start`` / ``end`` optionally restrict the date range.
        """
        path = f"/q/d/l/?s={symbol}&i=d"
        if start is not None:
            path += f"&d1={start:%Y%m%d}"
        if end is not None:
            path += f"&d2={end:%Y%m%d}"
        return list(self._parse_daily_csv(self._get_text(path), symbol))

    @staticmethod
    def _parse_daily_csv(text: str, symbol: str) -> Iterable[Bar]:
        reader = csv.DictReader(io.StringIO(text))
        if reader.fieldnames is None or "Date" not in reader.fieldnames:
            head = text.strip().splitlines()[:1]
            raise StooqError(
                f"unexpected response for {symbol!r}: {head!r}"
            )
        for row in reader:
            raw_date = row.get("Date", "").strip()
            if not raw_date or raw_date == "N/D":
                continue
            volume = row.get("Volume", "").strip()
            yield Bar(
                date=datetime.strptime(raw_date, "%Y-%m-%d").date(),
                open=float(row["Open"]),
                high=float(row["High"]),
                low=float(row["Low"]),
                close=float(row["Close"]),
                volume=float(volume) if volume not in ("", "N/D") else None,
            )
