"""Durable execution & state management. (S4-P04)

An agent run that takes minutes or days will be interrupted by deploys, OOM-kills and humans who
take the weekend to approve something. This module gives you an append-only event store with
optimistic concurrency (state management), event-sourced rebuilds and schema upgrades (state
versioning), and a small journaling workflow engine in the Temporal/DBOS style (durable execution):
completed steps are recorded once and *replayed* from the journal after a crash instead of re-run.
"""

from __future__ import annotations

import copy
import json
import sqlite3
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


# ============================================================================ errors
class ConcurrencyError(Exception):
    """``append`` was called with an ``expected_version`` that is no longer the stream's version:
    somebody else wrote first. Re-read, re-decide, retry (optimistic concurrency control)."""


class NonDeterminismError(Exception):
    """On replay, the workflow code asked for a different step than the journal recorded at that
    position (or finished with journal entries left over). The code changed under a running
    workflow, or it branches on something that is not journaled (wall-clock time, random, I/O)."""


class StepError(Exception):
    """Raised by ``ctx.step`` when the step function raised. The same type is raised live and on
    replay (the original exception cannot be rebuilt from the journal), so workflow code that
    catches it behaves identically both times. ``str(err)`` is ``"<step name>: <ExcType>: <msg>"``."""


# ============================================================================ event store
@dataclass(frozen=True)
class StoredEvent:
    """One immutable fact in a stream. ``version`` is 1-based and dense per stream (1, 2, 3, …)."""

    stream: str
    version: int
    type: str
    data: dict
    at: float


class EventStore:
    """Append-only event log on sqlite3 (stdlib). Event Sourcing (Fowler 2005; Azure "Event
    Sourcing pattern"): state is never updated in place, only new events are appended, and every
    append states the version it expects, so concurrent writers cannot silently overwrite each other.

    ``path`` is a file path (survives restarts and can be shared by several ``EventStore`` instances,
    like several worker processes) or ``":memory:"`` (private to this instance).
    ``clock`` stamps ``StoredEvent.at``. ``data`` must be JSON-serialisable; it comes back from
    ``read`` as parsed JSON (so tuples come back as lists).

    The constructor and schema are provided. Table ``events``:
    ``(stream TEXT, version INTEGER, type TEXT, data TEXT /*json*/, at REAL, PRIMARY KEY(stream, version))``.
    The connection is in autocommit mode (``isolation_level=None``): open your own transactions
    with ``BEGIN IMMEDIATE`` … ``COMMIT``/``ROLLBACK``. The primary key is the last line of defence:
    a duplicate ``(stream, version)`` raises ``sqlite3.IntegrityError``, which ``append`` must turn
    into ``ConcurrencyError``.
    """

    def __init__(self, path: str = ":memory:", clock: Callable[[], float] = time.time):
        self.path = str(path)
        self.clock = clock
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False, isolation_level=None,
                                     timeout=5.0)
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS events (stream TEXT NOT NULL, version INTEGER NOT NULL, "
            "type TEXT NOT NULL, data TEXT NOT NULL, at REAL NOT NULL, PRIMARY KEY (stream, version))"
        )

    def close(self) -> None:
        self._conn.close()

    def append(self, stream: str, events: list[dict], expected_version: int) -> int:
        """Atomically append ``events`` (each ``{"type": str, "data": dict}``) to ``stream``.

        * If the stream's current version (0 for a new stream) != ``expected_version`` → raise
          ``ConcurrencyError`` and write nothing.
        * Otherwise the events get versions ``expected_version + 1, + 2, …`` in list order, all
          stamped with the same ``clock()`` value, and the new version is returned.
        * All-or-nothing: either every event of the call is stored or none is.
        * ``events == []`` performs the version check and returns the current version.
        """
        raise NotImplementedError

    def read(self, stream: str, after_version: int = 0) -> list[StoredEvent]:
        """Events of ``stream`` with ``version > after_version``, in version order.
        An unknown stream reads as ``[]``."""
        raise NotImplementedError

    def version(self, stream: str) -> int:
        """Current version of ``stream`` (= number of events), 0 if it does not exist."""
        raise NotImplementedError


# ============================================================================ state
def fold(events, reducer: Callable[[Any, Any], Any], initial: Any) -> Any:
    """Rebuild state from history: ``reducer(...reducer(reducer(initial, e1), e2)..., en)``.
    ``events`` is any iterable (usually ``list[StoredEvent]``); an empty history returns ``initial``.
    This is the event-sourcing "projection": the log is the truth, state is a cache of the fold."""
    raise NotImplementedError


def upgrade(snapshot: dict, migrations: dict[int, Callable[[dict], dict]], target: int) -> dict:
    """Bring a persisted snapshot up to schema ``target`` ("upcasting", Azure Event Sourcing pattern).

    * The snapshot's version is ``snapshot["schema_version"]`` (missing → 1).
    * ``migrations[v]`` turns a version-``v`` dict into a version-``v+1`` dict. They are applied in
      order v, v+1, …, target-1. After each one ``upgrade`` sets ``"schema_version"`` itself, so a
      migration does not have to.
    * Returns a new dict; the input snapshot is never mutated (migrations receive a copy).
    * Already at ``target`` → an equal copy. Missing migration, or version > target → ``ValueError``.
    """
    raise NotImplementedError


# ============================================================================ durable workflows
@dataclass
class RunStatus:
    """Outcome of ``Workflows.run``.

    * ``"completed"``: ``result`` is the workflow's return value (after a JSON round trip).
    * ``"suspended"``: the run is parked in ``ctx.wait_for``; ``waiting_for`` names the signal.
    * ``"failed"``: an exception escaped the workflow; ``error`` is ``"<ExcType>: <message>"``.
    """

    status: str
    result: Any = None
    waiting_for: str | None = None
    error: str | None = None


class _Suspend(BaseException):
    """Internal control flow for ``wait_for``. BaseException so ``except Exception`` in workflow
    code cannot swallow it."""

    def __init__(self, signal: str):
        super().__init__(signal)
        self.signal = signal


class WorkflowContext:
    """Handed to the workflow function as its first argument. Every call to ``step``, ``now`` and
    ``wait_for`` takes the next *journal position* (0, 1, 2, …). Position ``i`` on replay must ask
    for the same kind and name as position ``i`` did the first time, else ``NonDeterminismError``.

    ``is_replaying`` is True while the position is still inside the existing journal; use it to
    avoid e.g. logging side effects twice.
    """

    def __init__(self, workflows: Workflows, run_id: str, history: list[StoredEvent]):
        self.run_id = run_id
        self._wf = workflows
        self._history = history
        self._version = history[-1].version if history else 0
        self._pos = 0
        self._waits: dict[str, int] = {}

    @property
    def is_replaying(self) -> bool:
        return self._pos < len(self._history)

    def step(self, name: str, fn: Callable[..., Any], *args: Any) -> Any:
        """Run ``fn(*args)`` at most once *to completion* for this journal position.

        * Live (position beyond the journal): call ``fn``. On success, journal
          ``{"type": "step", "data": {"name", "result"}}`` and return the result *as read back from
          JSON* (so live and replay return equal values). If ``fn`` raises an ``Exception``,
          journal ``{"type": "step_failed", "data": {"name", "error"}}`` and raise ``StepError``.
        * Replay: return the journaled result without calling ``fn``; a journaled failure raises
          ``StepError`` again with the same message.
        * A crash (``SimulatedCrash``) inside ``fn`` journals nothing, so that step runs again on
          the next run: durable execution is *at-least-once* per step; make steps idempotent (P05).
        * Results must be JSON-serialisable.
        """
        raise NotImplementedError

    def now(self) -> float:
        """Deterministic time: live, read ``Workflows.clock`` and journal it
        (``{"type": "now", "data": {"name": "now", "value"}}``); on replay return the journaled value."""
        raise NotImplementedError

    def wait_for(self, signal: str) -> Any:
        """Durable wait for an external signal (e.g. a human approval that may take days).

        * Replay: return the journaled payload.
        * Live: the k-th ``wait_for(signal)`` of a run consumes the k-th ``signal(run_id, signal, …)``
          ever sent for that name (signals are kept in their own stream, so they can arrive while
          the run is suspended or even before it starts). If it exists, journal
          ``{"type": "wait", "data": {"name": signal, "payload"}}`` and return the payload.
        * Otherwise suspend: unwind the workflow so ``run`` returns ``RunStatus("suspended",
          waiting_for=signal)``. Nothing is journaled; the next ``run`` replays up to here and checks again.
        """
        raise NotImplementedError


class Workflows:
    """A minimal durable-execution engine (journaling + deterministic replay), in the style of
    Temporal ("event history" replay; workflow code must be deterministic,
    https://docs.temporal.io/workflows) and DBOS (step results checkpointed in a database).

    A workflow is a plain function ``fn(ctx: WorkflowContext, *args) -> JSON-serialisable``.
    The journal of run ``run_id`` is stream ``stream(run_id)`` in ``store``; signals live in
    ``signal_stream(run_id)``. Running a workflow = replaying it from the top every time:
    journaled steps return instantly, the first un-journaled step executes for real.

    ``run(run_id, fn, *args)``:
    * Journal already ends in ``completed`` / ``failed`` → return that status without calling ``fn``.
    * Otherwise call ``fn(ctx, *args)``:
      - returns normally → if journal entries were left unconsumed raise ``NonDeterminismError``,
        else journal ``{"type": "completed", "data": {"result"}}`` and return ``completed``.
      - suspends in ``wait_for`` → ``RunStatus("suspended", waiting_for=name)``.
      - raises an ``Exception`` (including an uncaught ``StepError``) → journal
        ``{"type": "failed", "data": {"error"}}`` and return ``failed`` (error ``"<ExcType>: <msg>"``).
      - ``NonDeterminismError`` and ``ConcurrencyError`` are bugs/races, not workflow failures:
        they propagate and nothing is journaled for them.
      - ``SimulatedCrash`` (a BaseException) propagates; whatever was journaled before it stays.
    * Journal appends use optimistic concurrency, so two workers replaying the same run cannot
      both journal position ``i``: the loser gets ``ConcurrencyError`` (P10 adds leases on top).

    ``signal(run_id, name, payload)`` appends ``{"type": "signal", "data": {"name", "payload"}}``
    to the signal stream (retrying on ``ConcurrencyError``). Call ``run`` again to resume.
    """

    def __init__(self, store: EventStore, clock: Callable[[], float] = time.time):
        self.store = store
        self.clock = clock

    @staticmethod
    def stream(run_id: str) -> str:
        return f"wf:{run_id}"

    @staticmethod
    def signal_stream(run_id: str) -> str:
        return f"wf:{run_id}:signals"

    def history(self, run_id: str) -> list[StoredEvent]:
        """The run's journal (for debugging and tests)."""
        return self.store.read(self.stream(run_id))

    def run(self, run_id: str, fn: Callable[..., Any], *args: Any) -> RunStatus:
        raise NotImplementedError

    def signal(self, run_id: str, name: str, payload: Any = None) -> None:
        raise NotImplementedError


_ = (copy, json)  # used by your implementation
