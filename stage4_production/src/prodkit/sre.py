"""Reliability engineering for agent services: SLOs, burn-rate alerts, load tests, chaos. (S4-P11)

"Is the agent reliable?" needs a number: an SLO, the error budget it implies, and alerts that fire
when that budget burns too fast. Then you prove the service meets it under load and under injected
failure before users find out. Refs: Google SRE workbook, "Implementing SLOs" (error budget =
1 − SLO) and "Alerting on SLOs" (multiwindow, multi-burn-rate alerts),
https://sre.google/workbook/implementing-slos/ and https://sre.google/workbook/alerting-on-slos/.
"""

from __future__ import annotations

import random
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


def percentile(values: list[float], p: float) -> float:
    """Nearest-rank percentile: sort, take the value at 1-based rank ``ceil(p/100 * N)``
    (minimum rank 1), so the result is always one of the inputs. ``ValueError`` if ``values`` is
    empty or ``p`` is outside [0, 100]."""
    raise NotImplementedError


@dataclass(frozen=True)
class SLO:
    """A ratio SLO: ``target`` (e.g. 0.999) of events must be good. ``0 < target < 1``, else
    ``ValueError`` (a 100 % SLO leaves no budget to ship anything)."""

    target: float

    def __post_init__(self) -> None:
        if not 0 < self.target < 1:
            raise ValueError("target must be in (0, 1)")

    def error_budget(self, total: int) -> float:
        """Bad events allowed out of ``total``: ``(1 - target) * total``."""
        raise NotImplementedError

    def budget_remaining(self, good: int, total: int) -> float:
        """Fraction of the error budget left: ``1 - bad / error_budget(total)`` with
        ``bad = total - good``. 1.0 when ``total == 0``. NEGATIVE once the budget is overspent
        (that's information: how far over you are)."""
        raise NotImplementedError

    def burn_rate(self, good: int, total: int) -> float:
        """How fast the budget burns: observed error rate / allowed error rate
        = ``((total - good) / total) / (1 - target)``. 1.0 means the budget lasts exactly the SLO
        window; 14.4 on a 30-day window burns 2 % of the budget in 1 hour. 0.0 when total == 0."""
        raise NotImplementedError


def should_page(long_burn: float, short_burn: float, threshold: float = 14.4) -> bool:
    """Multiwindow, multi-burn-rate alert (SRE workbook "Alerting on SLOs"): page only when BOTH
    the long window (e.g. 1 h) and the short window (e.g. 5 min) burn at ``>= threshold``. The long
    window proves it's significant, the short one proves it's still happening (so the alert
    resets quickly after a fix). 14.4 is the workbook's page threshold for a 30-day SLO."""
    raise NotImplementedError


@dataclass(frozen=True)
class LoadReport:
    """Latencies in seconds (nearest-rank over ALL requests, failed ones included);
    ``throughput`` = requests / wall-clock duration (requests per second)."""

    requests: int
    errors: int
    p50: float
    p95: float
    p99: float
    error_rate: float
    throughput: float
    duration: float


def load_test(fn: Callable[[], Any], requests: int, concurrency: int,
              clock: Callable[[], float] = time.perf_counter) -> LoadReport:
    """Call ``fn()`` ``requests`` times using ``concurrency`` threads. Time each call with
    ``clock``; an ``Exception`` counts as an error (never propagates). ``requests`` must be ≥ 1
    (``ValueError``)."""
    raise NotImplementedError


def _default_chaos_error() -> BaseException:
    return ConnectionError("chaos: injected failure")


class Chaos:
    """Fault injection wrapper. Each call: if ``latency > 0``, ``sleep(latency)`` first; then if
    ``rng() < failure_rate`` raise ``exc_factory()`` (default ``ConnectionError``) WITHOUT calling
    ``fn``; else return ``fn(*args, **kwargs)``. Counts ``calls`` and ``injected`` (thread-safe)."""

    def __init__(self, fn: Callable[..., Any], failure_rate: float,
                 rng: Callable[[], float] = random.random,
                 exc_factory: Callable[[], BaseException] = _default_chaos_error,
                 latency: float = 0.0, sleep: Callable[[float], None] = time.sleep):
        if not 0 <= failure_rate <= 1:
            raise ValueError("failure_rate must be in [0, 1]")
        self.fn = fn
        self.failure_rate = failure_rate
        self.rng = rng
        self.exc_factory = exc_factory
        self.latency = latency
        self.sleep = sleep
        self.calls = 0
        self.injected = 0
        self._lock = threading.Lock()

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        raise NotImplementedError
