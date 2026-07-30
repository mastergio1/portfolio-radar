"""Test package setup: keep the bar cache out of the user's real cache.

An earlier version of the suite wrote fake bars into the real
``~/.cache/portfolio-radar``: a test that forgot ``use_cache=False`` poisoned
the cache, and a later library call with no date range read that fake data
back. The redirect below prevents it.

``unittest discover -s tests`` imports test modules as top-level modules, so
this package initialiser does not always run — each cache-touching test module
repeats the same two-line guard for that reason. ``setdefault`` semantics mean
whichever runs first wins and the rest cooperate.
"""

import os
import tempfile

if not os.environ.get("PORTFOLIO_RADAR_CACHE"):
    os.environ["PORTFOLIO_RADAR_CACHE"] = tempfile.mkdtemp(prefix="pr-tests-")
