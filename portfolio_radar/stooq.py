"""Stooq market-data client for portfolio-radar.

Stooq (https://stooq.com) publishes free end-of-day OHLCV data as CSV via
``/q/d/l/``.  The download endpoints sit behind a JavaScript proof-of-work
anti-bot challenge: the first response to a fresh session is a small HTML page
that asks the browser to find an integer ``n`` such that
``SHA-256(c + n)`` (hex) starts with ``d`` leading zeros, then POST ``c`` and
``n`` to ``/__verify``.  A successful verify sets an ``auth`` cookie that
unlocks subsequent requests in the same session.

This client reproduces that flow in pure Python so callers get real Stooq data
without a headless browser.

Status as of 2026-07-29: the challenge handling works — ``/__verify`` returns
``ok`` and issues the ``auth`` cookie — but Stooq then answers the CSV endpoint
with ``Access denied``. That was reproduced from a cloud network, from a
residential connection via this client, and from a real browser with full
JavaScript on that same residential connection (which downloads an
``error.txt`` reading "Access denied"). So the refusal is Stooq's server-side
policy, not a client defect and not a network-level block; it may require a
registered account now. The client raises :class:`StooqAccessDenied` for it and
:class:`MarketData` falls back to another provider.

Stooq is kept first in the chain because it needs no key and no quota, and will
start working again for free if that policy is relaxed.
"""

from __future__ import annotations

import csv
import hashlib
import io
import re
from datetime import date, datetime
from typing import Iterable

import requests

from .models import Bar, MarketDataError, ProviderUnavailable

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


class StooqError(MarketDataError):
    """Base class for all Stooq client errors."""


class StooqChallengeError(StooqError):
    """The anti-bot proof-of-work challenge could not be solved/cleared."""


class StooqUnreachable(StooqError, ProviderUnavailable):
    """A transport-level failure reaching Stooq (refused, timed out, DNS).

    Distinct from :class:`StooqAccessDenied`, which is Stooq answering and
    refusing. Both are :class:`ProviderUnavailable` so the chain moves on.
    """


class StooqAccessDenied(StooqError, ProviderUnavailable):
    """Stooq denied the request even though the challenge was cleared.

    Not a problem with the symbol, the request, or the caller's network: as of
    2026-07-29 Stooq answers this endpoint with ``Access denied`` for a real
    browser on a residential connection too (see the module docstring). It is a
    :class:`ProviderUnavailable`, so callers fall back to another provider.
    """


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

    name = "stooq"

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
        try:
            resp = self.session.post(
                f"{self.origin}/__verify",
                data={"c": c, "n": n},
                headers={"Referer": referer},
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise StooqUnreachable(f"stooq verify failed: {exc}") from exc
        if resp.status_code != 200 or resp.text.strip().lower() != "ok":
            raise StooqChallengeError(
                f"verify rejected proof-of-work (status={resp.status_code}, "
                f"body={resp.text[:80]!r})"
            )

    def _get(self, url: str) -> requests.Response:
        """GET ``url``, reporting transport failures as ProviderUnavailable.

        A refused connection or timeout means "try another provider", the same
        as a quota or a missing key — never an unhandled exception escaping
        into the caller's fallback chain.
        """
        try:
            return self.session.get(url, timeout=self.timeout)
        except requests.RequestException as exc:
            raise StooqUnreachable(f"stooq request failed: {exc}") from exc

    def _get_text(self, path: str) -> str:
        """GET ``path`` from Stooq, transparently clearing the challenge once."""
        url = f"{self.origin}{path}"
        resp = self._get(url)
        if _CHALLENGE_MARKER in resp.text:
            self._clear_challenge(resp.text, referer=url)
            resp = self._get(url)
            if _CHALLENGE_MARKER in resp.text:
                raise StooqChallengeError("still challenged after verify")

        body = resp.text
        stripped = body.strip()
        if any(stripped.startswith(msg) for msg in _ACCESS_DENIED):
            raise StooqAccessDenied(
                f"Stooq denied the request after clearing the challenge (url={url}). "
                "Stooq refuses this endpoint even to a real browser on a "
                "residential connection, so this is a server-side policy, not "
                "something the client can work around."
            )
        # The CSV endpoint always answers with text/CSV. An HTML page here means
        # Stooq served a decoy (e.g. "page does not exist") instead of data.
        if stripped.startswith("<"):
            raise StooqAccessDenied(
                "Stooq returned an HTML error page instead of CSV "
                f"(url={url}); the download endpoint is refusing to serve data."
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
