"""Tracing, structured logs and metrics for agent runs. (S4-P09)

An agent run is a tree of operations: invoke_agent → chat (model call) → execute_tool → ...
You can only debug, cost and evaluate what you can see, so this module builds a tiny,
OpenTelemetry-shaped tracer (spans + W3C ``traceparent`` propagation), a JSON-lines logger that
stamps every line with the current trace/span id, and an in-memory metrics registry.
Stdlib only; compare with the real OpenTelemetry SDK in the module guide.
"""

from __future__ import annotations

import contextvars
import re
import secrets
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, TextIO

# OpenTelemetry GenAI semantic conventions. Status: **Development**, names may change; the
# conventions now live in github.com/open-telemetry/semantic-conventions-genai (checked 2026-12-18).
GEN_AI_OPERATION = "gen_ai.operation.name"  # values: "invoke_agent", "chat", "execute_tool"
GEN_AI_AGENT_NAME = "gen_ai.agent.name"
GEN_AI_TOOL_NAME = "gen_ai.tool.name"
GEN_AI_REQUEST_MODEL = "gen_ai.request.model"
GEN_AI_INPUT_TOKENS = "gen_ai.usage.input_tokens"
GEN_AI_OUTPUT_TOKENS = "gen_ai.usage.output_tokens"

OP_INVOKE_AGENT = "invoke_agent"
OP_CHAT = "chat"
OP_EXECUTE_TOOL = "execute_tool"

TRACEPARENT = "traceparent"
REDACTED = "[REDACTED]"

# The span that is "current" in this thread / asyncio task. A ContextVar (not a global, not a
# thread-local) is what makes nesting correct across threads AND asyncio tasks: each task gets a
# copy of the context at creation time. Shared by every Tracer and by JsonLogger.
_CURRENT_SPAN: contextvars.ContextVar[Span | None] = contextvars.ContextVar(
    "prodkit_current_span", default=None)


def current_span() -> Span | None:
    """The innermost open span in the current context, or None."""
    return _CURRENT_SPAN.get()


@dataclass
class Span:
    """One timed operation. ``trace_id`` is 32 lowercase hex chars, ``span_id`` 16 (W3C Trace
    Context). ``parent_id`` is None for a root span. ``end`` is None while the span is open.
    ``status`` is "ok" or "error". ``events`` are dicts ``{"name": str, "attributes": dict}``."""

    trace_id: str
    span_id: str
    parent_id: str | None
    name: str
    start: float
    end: float | None = None
    attributes: dict[str, Any] = field(default_factory=dict)
    status: str = "ok"
    events: list[dict[str, Any]] = field(default_factory=list)

    @property
    def duration(self) -> float | None:
        return None if self.end is None else self.end - self.start

    def set_attribute(self, key: str, value: Any) -> None:
        self.attributes[key] = value


def _random_hex(n_chars: int) -> str:
    return secrets.token_hex(n_chars // 2)


_TRACEPARENT_RE = re.compile(r"^([0-9a-f]{2})-([0-9a-f]{32})-([0-9a-f]{16})-([0-9a-f]{2})$")


class Tracer:
    """Creates spans and collects the finished ones.

    * ``clock()`` returns seconds (inject a FakeClock in tests).
    * ``ids(n_chars) -> str`` returns ``n_chars`` lowercase hex chars (32 for a trace id, 16 for a
      span id). Default: random (``secrets``). Ids must never be all zeros.
    * ``finished``: list of spans, appended when each span ENDS (so children come before parents).
      Appending is thread-safe.
    """

    def __init__(self, clock: Callable[[], float] = time.time,
                 ids: Callable[[int], str] | None = None):
        self.clock = clock
        self.ids = ids or _random_hex
        self.finished: list[Span] = []
        self._lock = threading.Lock()

    @contextmanager
    def span(self, name: str, parent: tuple[str, str] | None = None,
             **attributes: Any) -> Iterator[Span]:
        """Open a span as a context manager and yield it.

        Parent selection: an explicit ``parent=(trace_id, parent_span_id)`` (as returned by
        :meth:`extract`) continues a remote trace; otherwise the current span (ContextVar) is
        the parent and its trace id is reused; otherwise this is a new root with a new trace id.

        While the block runs, this span is the current span (nested ``span()`` calls become its
        children). On exit: ``end`` is set from the clock, the previous current span is restored,
        and the span is appended to ``finished``. If the block raises (any BaseException), set
        ``status="error"``, append the event ``{"name": "exception", "attributes":
        {"exception.type": <class name>, "exception.message": str(exc)}}`` and re-raise.
        """
        raise NotImplementedError

    def inject(self, headers: dict[str, str]) -> dict[str, str]:
        """Write ``traceparent: 00-<trace_id>-<span_id>-01`` for the current span into ``headers``
        (mutating it) and return it. With no current span, return ``headers`` unchanged.
        Format: W3C Trace Context, https://www.w3.org/TR/trace-context/ (version 00, sampled flag)."""
        raise NotImplementedError

    def extract(self, headers: dict[str, str]) -> tuple[str, str] | None:
        """Read ``traceparent`` (header name case-insensitive, value stripped of surrounding
        whitespace) and return ``(trace_id, parent_span_id)``, or None when the header is missing
        or invalid. Invalid means: not exactly ``vv-<32 hex>-<16 hex>-<2 hex>`` in LOWERCASE hex,
        version ``ff``, an all-zero trace id, or an all-zero parent id (W3C Trace Context §3.2).
        Never raises on bad input: a broken header just starts a new trace."""
        raise NotImplementedError


class JsonLogger:
    """Structured logging: one JSON object per line on ``stream``.

    ``redact_keys`` are matched case-insensitively against dict keys at ANY depth (nested dicts,
    and dicts inside lists); their values are replaced by ``"[REDACTED]"``.
    """

    def __init__(self, stream: TextIO,
                 redact_keys: tuple[str, ...] = ("api_key", "password", "authorization"),
                 clock: Callable[[], float] = time.time):
        self.stream = stream
        self.redact_keys = frozenset(k.lower() for k in redact_keys)
        self.clock = clock
        self._lock = threading.Lock()

    def log(self, level: str, msg: str, **fields: Any) -> dict[str, Any]:
        """Build the record ``{"ts", "level", "msg", **fields}``; when called inside a span add
        ``"trace_id"`` and ``"span_id"``; redact; write ``json.dumps(record, default=str)`` plus
        ``"\\n"`` to the stream (one write per line, thread-safe); return the record as written."""
        raise NotImplementedError


class Metrics:
    """In-memory counters and histograms, keyed by ``(name, labels)``. Labels match EXACTLY:
    ``inc("calls", tool="a")`` and ``inc("calls")`` are different series. Thread-safe."""

    def __init__(self) -> None:
        self._counters: dict[tuple, float] = {}
        self._hist: dict[tuple, list[float]] = {}
        self._lock = threading.Lock()

    def inc(self, name: str, value: float = 1, **labels: Any) -> None:
        """Add ``value`` to the counter series."""
        raise NotImplementedError

    def observe(self, name: str, value: float, **labels: Any) -> None:
        """Record one observation (e.g. a latency) in the histogram series."""
        raise NotImplementedError

    def count(self, name: str, **labels: Any) -> float:
        """Counter value of the series; if there is no counter but a histogram, its number of
        observations; 0 if the series doesn't exist."""
        raise NotImplementedError

    def percentile(self, name: str, p: float, **labels: Any) -> float:
        """Nearest-rank percentile of a histogram series: sort, take the value at rank
        ``ceil(p/100 * N)`` (1-based, minimum rank 1). ``ValueError`` if the series has no
        observations or ``p`` is outside [0, 100]."""
        raise NotImplementedError


def summarize_trace(spans: list[Span]) -> dict[str, Any]:
    """Roll a list of finished spans up into one dict:

    ``{"spans", "input_tokens", "output_tokens", "model_calls", "tool_calls", "tool_errors",
    "errors", "max_depth", "duration"}``

    * tokens: sums of ``gen_ai.usage.input_tokens`` / ``output_tokens`` over all spans (missing = 0)
    * model_calls / tool_calls: spans whose ``gen_ai.operation.name`` is "chat" / "execute_tool"
    * tool_errors: tool-call spans with status "error"; errors: all spans with status "error"
    * max_depth: a span whose parent isn't in the list is a root at depth 1; a child is parent+1
    * duration: ``max(end) - min(start)``
    An empty list gives all zeros.
    """
    raise NotImplementedError
