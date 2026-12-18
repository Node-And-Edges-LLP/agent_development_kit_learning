"""Fault tolerance & reliable tool execution. (S4-P05)

Providers time out, rate-limit and go down; agents retry tool calls after timeouts and repeat side
effects. This module builds the classic defences from first principles: capped exponential backoff
with full jitter, a retry budget against retry storms, a circuit breaker, idempotency keys for
side-effecting tools, and sagas (compensating actions) for multi-step changes that cannot share
a transaction.
"""

from __future__ import annotations

import copy
import hashlib
import json
import random
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

TRANSIENT_ERRORS: tuple[type[BaseException], ...] = (TimeoutError, ConnectionError)
"""Default ``retryable`` set. Callers add their own (e.g. ``prodkit.testing.TransientError``)."""


# ============================================================================ backoff & retry
def full_jitter(attempt: int, base: float, cap: float,
                rng: Callable[[], float] = random.random) -> float:
    """Delay before retry number ``attempt`` (0-based) with "Full Jitter" (Brooker, "Exponential
    Backoff And Jitter", AWS Architecture Blog, 2015):
    ``sleep = random_between(0, min(cap, base * 2 ** attempt))``, computed as ``rng() * min(...)``
    where ``rng()`` returns a float in [0, 1). Jitter de-synchronises clients that failed together."""
    raise NotImplementedError


class RetryBudget:
    """Caps retries as a fraction of traffic so that an outage cannot multiply load (Google SRE book,
    "Handling Overload": a per-client retry budget of ~10% of requests; Brooker, "Timeouts, retries
    and backoff with jitter": token-bucket retry limiting).

    * ``record_request()`` counts one logical request (not each attempt).
    * ``try_spend()`` → True (and counts a retry) iff ``retries < min_retries + ratio * requests``;
      otherwise False and nothing changes. ``min_retries`` lets low-traffic clients retry at all.
    * Counters are cumulative for simplicity; production budgets use a sliding window or a token
      bucket that refills over time. Thread-safe.
    """

    def __init__(self, ratio: float = 0.1, min_retries: int = 3):
        self.ratio = ratio
        self.min_retries = min_retries
        self.requests = 0
        self.retries = 0
        self._lock = threading.Lock()

    def record_request(self) -> None:
        raise NotImplementedError

    def try_spend(self) -> bool:
        raise NotImplementedError


class RetryExhausted(Exception):
    """Every attempt failed with a retryable error. ``attempts`` is how many calls were made and
    ``__cause__`` is the last error (``raise RetryExhausted(n) from last``)."""

    def __init__(self, attempts: int):
        super().__init__(f"gave up after {attempts} attempts")
        self.attempts = attempts


def retry_call[T](fn: Callable[[], T], *, max_attempts: int = 3, base: float = 0.1,
                  cap: float = 5.0,
                  retryable: tuple[type[BaseException], ...] = TRANSIENT_ERRORS,
                  sleep: Callable[[float], None] = time.sleep,
                  rng: Callable[[], float] = random.random,
                  budget: RetryBudget | None = None) -> T:
    """Call ``fn()`` up to ``max_attempts`` times in total (SRE book: ~3) and return its result.

    * An exception that is not an instance of ``retryable`` propagates immediately (never retried).
    * After a retryable failure on attempt ``k`` (0-based) that is not the last attempt:
      1. if ``budget`` is given and ``budget.try_spend()`` is False → re-raise that error as is;
      2. sleep: ``err.retry_after`` if the error has that attribute and it is not None (the server's
         ``Retry-After`` wins, uncapped), else ``full_jitter(k, base, cap, rng)``;
      3. try again.
    * ``budget.record_request()`` is called once per ``retry_call``, before the first attempt.
    * When the last attempt fails retryably → ``raise RetryExhausted(max_attempts) from err``.
    * No sleep happens after the final attempt.
    Retry at ONE layer only: nested retries multiply (3 layers × 3 attempts = 27 calls).
    """
    raise NotImplementedError


# ============================================================================ circuit breaker
class CircuitOpenError(Exception):
    """The breaker refused the call without trying it (fail fast)."""


class CircuitBreaker:
    """Stops hammering a dependency that is down (Fowler, "CircuitBreaker", 2014; Azure "Circuit
    Breaker pattern"). Three states:

    * ``"closed"``: calls pass. Each failure increments a *consecutive* failure counter; a success
      resets it to 0. Reaching ``failure_threshold`` → open (remember the time it opened).
    * ``"open"``: ``call`` raises ``CircuitOpenError`` without calling ``fn``. Once
      ``reset_timeout`` seconds have passed since opening, the state *reads* as ``"half_open"``
      (the ``state`` property is computed from the clock; no background timer).
    * ``"half_open"``: at most ``half_open_max_calls`` trial calls may be *in flight* at once;
      extra calls get ``CircuitOpenError``. A trial success → closed (counter reset). A trial
      failure → open again, and the ``reset_timeout`` timer restarts from now.

    Only exceptions that are instances of ``failure_on`` count as failures; they are re-raised
    after being recorded. Other exceptions (e.g. a 404 that says nothing about the dependency's
    health, or ``SimulatedCrash``) propagate without changing the state, but still free their
    half-open trial slot. ``record_success()`` / ``record_failure()`` apply the same transitions
    for callers that do not use ``call``. Thread-safe.
    """

    def __init__(self, failure_threshold: int = 5, reset_timeout: float = 30.0,
                 half_open_max_calls: int = 1, clock: Callable[[], float] = time.monotonic,
                 failure_on: tuple[type[BaseException], ...] = (Exception,)):
        self.failure_threshold = failure_threshold
        self.reset_timeout = reset_timeout
        self.half_open_max_calls = half_open_max_calls
        self.clock = clock
        self.failure_on = failure_on
        self.failures = 0
        self._opened_at: float | None = None
        self._in_flight = 0
        self._lock = threading.RLock()

    @property
    def state(self) -> str:
        raise NotImplementedError

    def record_success(self) -> None:
        raise NotImplementedError

    def record_failure(self) -> None:
        raise NotImplementedError

    def call[T](self, fn: Callable[..., T], *args: Any, **kwargs: Any) -> T:
        raise NotImplementedError


# ============================================================================ idempotency
class IdempotencyConflict(Exception):
    """The idempotency key was already used with *different* arguments (Stripe returns an error
    in this case rather than guessing which request was meant)."""


def fingerprint(args: dict) -> str:
    """Stable hex SHA-256 of ``args`` as canonical JSON (``sort_keys=True``, compact separators),
    so ``{"a": 1, "b": 2}`` and ``{"b": 2, "a": 1}`` have the same fingerprint."""
    raise NotImplementedError


@dataclass
class IdempotencyRecord:
    fingerprint: str
    result: Any
    created_at: float


class IdempotencyStore:
    """Remembers the result of each idempotency key for ``ttl`` seconds (Stripe prunes keys after
    24 h, https://docs.stripe.com/api/idempotent_requests).

    * ``lookup(key)`` → the record, or None if unknown or expired (``clock() - created_at >= ttl``);
      an expired record is deleted.
    * ``save(key, fp, result)`` stores a record stamped ``clock()``.
    * ``len(store)`` = number of stored (not yet pruned) records.
    In-memory dict; production uses a shared store (Redis/SQL) so every worker sees every key.
    """

    def __init__(self, ttl: float = 86_400.0, clock: Callable[[], float] = time.time):
        self.ttl = ttl
        self.clock = clock
        self._records: dict[str, IdempotencyRecord] = {}
        self._lock = threading.Lock()

    def __len__(self) -> int:
        return len(self._records)

    def lookup(self, key: str) -> IdempotencyRecord | None:
        raise NotImplementedError

    def save(self, key: str, fp: str, result: Any) -> None:
        raise NotImplementedError


def idempotent[T](store: IdempotencyStore, key: str, args: dict, fn: Callable[..., T]) -> T:
    """Execute a side-effecting tool at most once per ``key``.

    * Unknown/expired key → ``result = fn(**args)``, save ``(key, fingerprint(args), result)``,
      return result.
    * Known key, same fingerprint → return the stored result (a copy); ``fn`` is NOT called.
    * Known key, different fingerprint → ``IdempotencyConflict``; ``fn`` is NOT called.
    * If ``fn`` raises, nothing is stored and the exception propagates, so a retry with the same
      key executes again. Design choice: this suits failures that happened *before* the side
      effect (validation, connection refused). Stripe instead saves the outcome of every request
      that began executing, including 500s, and replays it; safer when a failure may have
      happened *after* the side effect, at the cost of never retrying that key.
    * Not handled here: two concurrent calls with the same new key (Stripe answers 409 for
      the second); a shared store needs an atomic "claim key" step for that.
    """
    raise NotImplementedError


# ============================================================================ saga
@dataclass
class SagaResult:
    """``status``: ``"completed"`` (every action succeeded), ``"compensated"`` (an action failed and
    every needed compensation succeeded) or ``"compensation_failed"`` (at least one compensation
    raised: a human must look). ``completed``: names of actions that succeeded, in run order.
    ``compensated``: names whose compensation succeeded, in the order they ran (reverse).
    ``error``: the action exception that triggered compensation (None when completed).
    ``compensation_errors``: step name → exception raised by its compensation."""

    status: str
    completed: list[str] = field(default_factory=list)
    compensated: list[str] = field(default_factory=list)
    error: BaseException | None = None
    compensation_errors: dict[str, BaseException] = field(default_factory=dict)


@dataclass
class _SagaStep:
    name: str
    action: Callable[[dict], Any]
    compensate: Callable[[dict], Any] | None


class Saga:
    """A sequence of local actions with compensating actions (Garcia-Molina & Salem, "Sagas",
    SIGMOD 1987): instead of one distributed transaction, each step commits on its own and a
    failure is undone semantically (refund, cancel booking) by compensations.

    ``step(name, action, compensate=None)`` adds a step and returns ``self`` (chainable).
    ``run(ctx)`` calls ``action(ctx)`` for each step in order (actions communicate through the
    mutable ``ctx`` dict). If an action raises an ``Exception``:
      * that step counts as NOT completed, so its own compensation does not run (make each action
        atomic, or idempotent so its compensation is safe to add);
      * compensations of the completed steps run in reverse order (steps without one are skipped);
      * a compensation that raises is recorded in ``compensation_errors`` and the remaining
        compensations STILL run;
      * ``run`` returns a ``SagaResult``; it does not raise for action/compensation failures.
    BaseExceptions (``SimulatedCrash``) propagate: a crashed saga must be resumed from durable
    state (P04), which is why production sagas run inside a durable workflow.
    """

    def __init__(self) -> None:
        self.steps: list[_SagaStep] = []

    def step(self, name: str, action: Callable[[dict], Any],
             compensate: Callable[[dict], Any] | None = None) -> Saga:
        self.steps.append(_SagaStep(name, action, compensate))
        return self

    def run(self, ctx: dict) -> SagaResult:
        raise NotImplementedError


_ = (copy, hashlib, json)  # used by your implementation
