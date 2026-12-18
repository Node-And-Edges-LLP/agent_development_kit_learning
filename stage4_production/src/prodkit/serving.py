"""Serving an agent over HTTP: async runs, SSE streaming, tenants, quotas, draining. (S4-P11)

Agent runs take seconds to minutes, so an agent API doesn't hold the request open: it accepts
the run (202), runs it in the background and streams progress as Server-Sent Events. Every request
is authenticated and mapped to a tenant; tenants are isolated and rate-limited; a deploy drains
in-flight runs instead of killing them. Stdlib ``http.server`` only; compare with
FastAPI/Starlette + a real queue (P10) in the module guide.
Refs: WHATWG HTML §9.2 Server-sent events; RFC 9110 §15.5.2/§10.2.3 (401, Retry-After);
Anthropic rate limits (token bucket, 429 + retry-after),
https://platform.claude.com/docs/en/api/rate-limits (checked 2026-12-18).
"""

from __future__ import annotations

import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from http.server import ThreadingHTTPServer
from typing import Any, Self


class TokenBucket:
    """Classic token bucket: holds at most ``capacity`` tokens, refills continuously at ``rate``
    tokens/second, starts FULL. ``capacity`` is the allowed burst, ``rate`` the sustained
    throughput. Thread-safe."""

    def __init__(self, rate: float, capacity: float,
                 clock: Callable[[], float] = time.monotonic):
        self.rate = float(rate)
        self.capacity = float(capacity)
        self.clock = clock
        self.tokens = float(capacity)
        self._last = clock()
        self._lock = threading.Lock()

    def try_acquire(self, n: float = 1) -> bool:
        """Refill for the time elapsed, then take ``n`` tokens if available → True; otherwise take
        nothing → False."""
        raise NotImplementedError

    def retry_after(self, n: float = 1) -> float:
        """Seconds until ``n`` tokens will be available (0.0 if they are now). ``math.inf`` if
        ``n > capacity`` (it will never fit). Doesn't take tokens."""
        raise NotImplementedError


def format_sse(data: Any, event: str | None = None, id: str | int | None = None) -> str:
    """One Server-Sent Event (WHATWG HTML §9.2) as text:

    ``event: <event>\\n`` (if given), ``id: <id>\\n`` (if given), then one ``data: <line>\\n`` per
    line of ``data`` (split on \\n, \\r\\n or \\r, so a multi-line payload becomes several
    ``data:`` lines and an empty string gives one ``data: `` line), then a blank line that ends
    the event. Non-str ``data`` is JSON-encoded first. ``ValueError`` if ``event`` or ``id``
    contains a newline (it would inject extra fields)."""
    raise NotImplementedError


@dataclass
class Run:
    """One agent run. ``status``: "queued" → "running" → "succeeded" | "failed". ``events`` are
    ``{"event": str, "data": dict}`` dicts in emit order."""

    id: str
    tenant: str
    task: str
    status: str = "queued"
    output: str | None = None
    error: str | None = None
    events: list[dict[str, Any]] = field(default_factory=list)


_RUN_PATH = re.compile(r"^/v1/runs/([A-Za-z0-9_-]+)(/events)?$")


class AgentServer:
    """An HTTP front door for an agent (stdlib ``ThreadingHTTPServer``).

    ``run_fn(task, emit) -> str`` runs one agent task; it calls ``emit(event_name, data_dict)``
    to stream progress. ``api_keys`` maps an API key → tenant id.

    Endpoints (all JSON unless noted; errors are ``{"error": "<message>"}``):

    * ``GET /healthz`` → 200 always (liveness; no auth).
    * ``GET /readyz`` → 200, or 503 while draining (readiness; no auth).
    * Everything under ``/v1`` needs ``Authorization: Bearer <key>``; missing/unknown key → 401
      with ``WWW-Authenticate: Bearer``. Compare keys with ``hmac.compare_digest``.
    * ``POST /v1/runs`` body ``{"task": str}``. Checks in order: auth (401) → draining (503) →
      the tenant's TokenBucket(rate, burst) (429 with an integer ``Retry-After`` header ≥ 1,
      seconds rounded UP) → body is JSON with a str "task" (400). Then → 202
      ``{"run_id", "status": "queued"}`` and the run starts in a background thread.
      Only run creation is rate limited (polling isn't). Read the request body before replying,
      even with an error (unread bytes make some OSes reset the connection).
    * ``GET /v1/runs/{id}`` → 200 ``{"run_id", "status", "output", "error"}``. A run that belongs
      to ANOTHER tenant is 404, exactly like an unknown id (never 403: don't confirm it exists).
      If ``run_fn`` raised, status is "failed" and error is ``"<ExcType>: <message>"``.
    * ``GET /v1/runs/{id}/events`` → ``text/event-stream``: replays every event emitted so far
      (SSE ``id`` = its 0-based index), then streams new ones as they arrive, and once the run is
      finished sends ``event: end`` with data ``{"status": <final status>}`` and closes.
      Same 404 rule.
    * Unknown path → 404.

    ``start()`` binds (``port=0`` picks a free port), serves in a daemon thread
    (``serve_forever(poll_interval=0.05)`` so shutdown is quick), and returns the
    base URL ``http://<host>:<port>`` (also stored in ``.url``). ``stop(drain_timeout)``: start
    draining (readyz → 503, new runs → 503, reads still served), wait up to ``drain_timeout``
    seconds for in-flight runs, then shut the server down; returns True if every run finished.
    As a context manager: ``__enter__`` starts and returns self, ``__exit__`` stops.
    """

    def __init__(self, run_fn: Callable[[str, Callable[[str, dict], None]], str],
                 api_keys: dict[str, str], host: str = "127.0.0.1", port: int = 0,
                 rate: float = 5.0, burst: int = 10,
                 clock: Callable[[], float] = time.monotonic):
        self.run_fn = run_fn
        self.api_keys = dict(api_keys)
        self.host, self.port = host, port
        self.rate, self.burst, self.clock = rate, burst, clock
        self.url: str | None = None
        self.draining = False
        self.runs: dict[str, Run] = {}
        self._buckets: dict[str, TokenBucket] = {}
        self._cond = threading.Condition()
        self._inflight = 0
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    # Suggested private helpers (your design): _execute(run) runs run_fn in a thread and updates
    # status under self._cond; _emit(run, event, data) appends + notify_all(); _tenant(header)
    # resolves the Bearer key; a BaseHTTPRequestHandler subclass built in start() that closes
    # over `self` (override log_message to keep tests quiet).

    def start(self) -> str:
        raise NotImplementedError

    def stop(self, drain_timeout: float = 5) -> bool:
        raise NotImplementedError

    def __enter__(self) -> Self:
        self.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self.stop()
