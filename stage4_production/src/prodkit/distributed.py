"""A durable task queue with leases, fencing tokens and a dead-letter queue. (S4-P10)

Long agent runs are handed from the API to a pool of workers. Workers crash, stall and come back
late, so a task is never "given" to a worker: it is *leased* for a while. An expired lease lets
another worker take over, and a fencing token stops the late "zombie" from overwriting the result.
Backed by sqlite3 (stdlib), so the queue survives a process restart when ``path`` is a file.
Refs: Kleppmann, "How to do distributed locking" (2016, fencing tokens),
https://martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html; Amazon SQS visibility
timeout and dead-letter queues (same idea, managed).
"""

from __future__ import annotations

import sqlite3
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

STATUSES = ("queued", "running", "done", "dead")


class StaleLease(Exception):
    """The lease's fencing token is no longer current: another worker has claimed the task since,
    or the task is no longer running. The holder must drop its work, not retry."""


class IdempotencyConflict(ValueError):
    """The idempotency key was already used for a different kind/payload."""


@dataclass(frozen=True)
class Lease:
    """Proof that ``worker_id`` holds ``task_id`` until ``expires_at``. ``token`` is the fencing
    token: it increases every time the task is claimed. ``attempt`` is 1-based."""

    task_id: str
    worker_id: str
    token: int
    kind: str
    payload: dict
    attempt: int
    expires_at: float


_SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    id TEXT UNIQUE NOT NULL,
    kind TEXT NOT NULL,
    payload TEXT NOT NULL,
    priority INTEGER NOT NULL,
    status TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL,
    run_at REAL NOT NULL,
    created REAL NOT NULL,
    idempotency_key TEXT UNIQUE,
    lease_owner TEXT,
    lease_expires REAL,
    fence INTEGER NOT NULL DEFAULT 0,
    result TEXT,
    error TEXT
)
"""

_COLUMNS = ("id", "kind", "payload", "priority", "status", "attempts", "max_attempts", "run_at",
            "idempotency_key", "lease_owner", "result", "error")


class TaskQueue:
    """A priority task queue in sqlite3.

    Task statuses: "queued" → "running" → "done", or → "dead" (dead-letter) after too many
    attempts. Opens the connection with ``check_same_thread=False`` and guards every operation
    with one ``threading.Lock``, so a single TaskQueue is safe to share between worker threads.
    ``clock()`` (seconds) decides readiness and lease expiry.
    """

    def __init__(self, path: str = ":memory:", clock: Callable[[], float] = time.time):
        self.clock = clock
        self._lock = threading.Lock()
        self._db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._db.execute(_SCHEMA)

    def enqueue(self, kind: str, payload: dict, priority: int = 0,
                idempotency_key: str | None = None, max_attempts: int = 3,
                run_at: float | None = None) -> str:
        """Add a task and return its id (a new unique string). ``payload`` must be a JSON-
        serialisable dict. ``run_at`` (default now) delays the task. A higher ``priority`` runs
        first.

        Idempotent enqueue: if ``idempotency_key`` was used before with the same kind and payload,
        return the EXISTING task id and add nothing. Same key with a different kind or payload →
        :class:`IdempotencyConflict` (as with Stripe idempotent requests)."""
        raise NotImplementedError

    def claim(self, worker_id: str, lease_seconds: float = 30) -> Lease | None:
        """Lease the next ready task, or return None.

        Candidates: ``run_at <= now`` AND (status "queued" OR status "running" with an EXPIRED
        lease, i.e. ``lease_expires <= now``: its worker crashed or stalled). Order: highest
        ``priority`` first, then oldest (enqueue order). Claiming sets status "running",
        increments ``attempts``, increments the task's fencing token, records the owner and
        ``expires_at = now + lease_seconds``.

        Poison-pill guard: an expired lease on a task that has already used ``max_attempts``
        moves that task to "dead" (error "lease expired after max attempts") instead of handing
        it out again; keep looking for another candidate.
        """
        raise NotImplementedError

    def heartbeat(self, lease: Lease, lease_seconds: float = 30) -> Lease:
        """Extend a lease to ``now + lease_seconds`` and return the updated Lease (same token).
        :class:`StaleLease` if the token is no longer current."""
        raise NotImplementedError

    def complete(self, lease: Lease, result: Any = None) -> None:
        """Mark the task "done" and store ``result`` (JSON-serialisable).
        :class:`StaleLease` if the fencing token isn't current (the task was re-claimed by someone
        else, or already finished). Note: fencing, not the wall clock, decides: a late complete
        from the current holder of an expired-but-unclaimed lease is still accepted."""
        raise NotImplementedError

    def fail(self, lease: Lease, error: str, retry_delay: float = 0) -> str:
        """Record ``error`` and release the task. If ``attempts >= max_attempts`` the task goes to
        "dead"; otherwise back to "queued" with ``run_at = now + retry_delay``. Returns the new
        status. :class:`StaleLease` if the token isn't current."""
        raise NotImplementedError

    def get(self, task_id: str) -> dict:
        """The task as a dict with keys ``id, kind, payload, priority, status, attempts,
        max_attempts, run_at, idempotency_key, lease_owner, result, error`` (payload and result
        decoded from JSON). ``KeyError`` for an unknown id."""
        raise NotImplementedError

    def dead_letters(self) -> list[dict]:
        """All "dead" tasks (same dict shape as :meth:`get`), oldest first."""
        raise NotImplementedError

    def stats(self) -> dict[str, int]:
        """Count of tasks per status; always has all four keys of :data:`STATUSES`."""
        raise NotImplementedError


class WorkerPool:
    """``workers`` threads that claim and run tasks from ``queue``.

    ``handlers`` maps a task kind to ``fn(payload: dict) -> result``. A handler's ``Exception``
    (or a missing handler) → ``queue.fail(lease, repr(exc))``. A :class:`StaleLease` on
    complete/fail is swallowed: someone else owns the task now.
    """

    def __init__(self, queue: TaskQueue, handlers: dict[str, Callable[[dict], Any]],
                 workers: int = 2, lease_seconds: float = 30, poll_interval: float = 0.005):
        self.queue = queue
        self.handlers = handlers
        self.workers = workers
        self.lease_seconds = lease_seconds
        self.poll_interval = poll_interval

    def run_until_empty(self, timeout: float = 5) -> dict[str, int]:
        """Start the worker threads (ids "worker-0", "worker-1", …) and return ``queue.stats()``
        once no task is "queued" or "running". A worker that finds nothing to claim while work is
        still pending (delayed, or leased elsewhere) sleeps ``poll_interval`` and tries again.
        If that hasn't happened within ``timeout`` seconds of real time → ``TimeoutError``."""
        raise NotImplementedError
