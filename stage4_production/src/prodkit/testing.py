"""Test helpers and fault injection for Stage 4 (provided, not a milestone).

Stage 4 code talks to models through one tiny, provider-neutral **wire contract** so that every
milestone is testable without a real model and without depending on your Stage 2 implementation:

    model(messages: list[dict], tools: list[dict] | None = None) -> dict

* ``messages`` are OpenAI-style dicts: ``{"role", "content"}`` plus ``"tool_calls"`` / ``"tool_call_id"``.
* the reply is ``{"content": str | None, "tool_calls": [{"id", "name", "arguments": dict}],
  "usage": {"input_tokens": int, "output_tokens": int}}``.

Adapting your ``agentkit`` LLM to this contract is a ~10-line exercise in P01 (*Production integration*).
"""

from __future__ import annotations

import copy
import itertools
from collections.abc import Callable
from typing import Any


class SimulatedCrash(BaseException):
    """Stands in for a process dying (OOM-kill, node loss, deploy). It derives from BaseException on
    purpose: ``except Exception`` handlers must NOT swallow it, exactly like a real crash."""


class TransientError(Exception):
    """A retryable failure (think HTTP 429/503 or a dropped connection).
    ``retry_after`` (seconds) mimics the ``Retry-After`` header when set."""

    def __init__(self, message: str = "transient failure", retry_after: float | None = None):
        super().__init__(message)
        self.retry_after = retry_after


class PermanentError(Exception):
    """A non-retryable failure (think HTTP 400/401/404 or a validation error)."""


class ScriptedModel:
    """Replays canned replies following the wire contract.

    Each reply is a ``str`` (final text), a ``dict`` (merged over the defaults), or an ``Exception``
    instance (raised, to simulate provider failures). Every call is recorded in ``self.calls``.
    """

    def __init__(self, replies: list[str | dict | BaseException], name: str = "scripted"):
        self.replies = list(replies)
        self.name = name
        self.calls: list[dict[str, Any]] = []
        self._ids = itertools.count(1)

    def __call__(self, messages: list[dict], tools: list[dict] | None = None, **params) -> dict:
        self.calls.append({"messages": copy.deepcopy(list(messages)), "tools": tools, "params": params})
        if not self.replies:
            raise AssertionError(f"ScriptedModel {self.name!r} ran out of replies")
        reply = self.replies.pop(0)
        if isinstance(reply, BaseException):
            raise reply
        if isinstance(reply, str):
            reply = {"content": reply}
        out = {"content": None, "tool_calls": [], "usage": {"input_tokens": 10, "output_tokens": 5}}
        out.update(copy.deepcopy(reply))
        for tc in out["tool_calls"]:
            tc.setdefault("id", f"call_{next(self._ids)}")
            tc.setdefault("arguments", {})
        return out


def tool_call(name: str, call_id: str | None = None, **arguments) -> dict:
    """Shorthand for a scripted tool-call reply: ``tool_call("search", q="x")``."""
    tc = {"name": name, "arguments": arguments}
    if call_id:
        tc["id"] = call_id
    return {"tool_calls": [tc]}


class FakeClock:
    """A controllable clock. ``clock()`` / ``clock.now()`` return seconds; ``sleep`` advances time
    instantly and records the requested delays in ``self.sleeps``."""

    def __init__(self, start: float = 1_000.0):
        self.t = float(start)
        self.sleeps: list[float] = []

    def now(self) -> float:
        return self.t

    __call__ = now

    def advance(self, seconds: float) -> None:
        self.t += seconds

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.t += max(0.0, seconds)


class Flaky:
    """Wraps ``fn``: the first ``failures`` calls raise ``exc`` (an instance or a zero-arg factory),
    later calls delegate to ``fn``. ``self.calls`` counts every attempt."""

    def __init__(self, fn: Callable[..., Any], failures: int = 1,
                 exc: BaseException | Callable[[], BaseException] | None = None):
        self.fn = fn
        self.failures = failures
        self.exc = exc if exc is not None else TransientError
        self.calls = 0

    def __call__(self, *args, **kwargs):
        self.calls += 1
        if self.calls <= self.failures:
            e = self.exc() if callable(self.exc) and not isinstance(self.exc, BaseException) else self.exc
            raise e
        return self.fn(*args, **kwargs)


class CrashAfter:
    """Raises :class:`SimulatedCrash` on call number ``n`` (1-based) and every later call while ``armed``.
    Use it to kill a run halfway through, then set ``armed = False`` to "restart the process"."""

    def __init__(self, n: int):
        self.n = n
        self.count = 0
        self.armed = True

    def tick(self) -> None:
        self.count += 1
        if self.armed and self.count >= self.n:
            raise SimulatedCrash(f"simulated crash at call {self.count}")
