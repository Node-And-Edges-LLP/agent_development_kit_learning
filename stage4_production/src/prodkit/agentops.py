"""AgentOps: versioning, shadow runs and canary rollouts for agents. (S4-P09)

An agent's behaviour is defined by more than its code: prompt, model, tool descriptions and
sampling params all change it. Version all of them together, try a new version in the shadow of
the old one, then roll it out in small, guarded steps that roll back automatically on a breach.
Ref: Google SRE workbook, "Canarying Releases" (https://sre.google/workbook/canarying-releases/).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class AgentVersion:
    """Everything that changes an agent's behaviour. ``tools`` maps tool name → description (or
    a hash of the full schema); ``params`` are sampling params such as temperature."""

    prompt: str
    model: str
    tools: dict[str, str] = field(default_factory=dict)
    params: dict[str, Any] = field(default_factory=dict)

    @property
    def id(self) -> str:
        """First 12 hex chars of sha256 over the canonical JSON of all four fields
        (``json.dumps(..., sort_keys=True, separators=(",", ":"))``). Deterministic across runs
        and processes (so never use ``hash()``), independent of dict insertion order, and
        different whenever any field changes."""
        raise NotImplementedError


def canary_bucket(key: str, percent: float, salt: str = "") -> bool:
    """Is ``key`` (a user / tenant / session id) in the canary population at ``percent`` (0–100)?

    Sticky: the same (key, salt) always gets the same answer, so a user doesn't flip between
    versions. Monotonic: a key that is in at 5 % is still in at 25 % (same salt). Use sha256 of
    ``f"{salt}:{key}"`` mapped to a bucket in [0, 10000) and compare with ``percent * 100``.
    ``percent <= 0`` → always False; ``percent >= 100`` → always True. Change ``salt`` per
    experiment so the same users aren't always the guinea pigs."""
    raise NotImplementedError


@dataclass
class ShadowRecord:
    """One shadow comparison. ``shadow`` / ``diff`` are None when the shadow failed, and then
    ``error`` holds ``repr(exception)``."""

    input: Any
    primary: Any
    shadow: Any = None
    diff: Any = None
    error: str | None = None


class ShadowRunner:
    """Run a candidate (``shadow``) on live traffic without letting it affect users.

    ``compare(primary_result, shadow_result) -> diff`` (any value). ``records`` is the list of
    :class:`ShadowRecord`, one per successful primary call."""

    def __init__(self, primary: Callable[[Any], Any], shadow: Callable[[Any], Any],
                 compare: Callable[[Any, Any], Any]):
        self.primary = primary
        self.shadow = shadow
        self.compare = compare
        self.records: list[ShadowRecord] = []

    def run(self, x: Any) -> Any:
        """Call ``primary(x)`` FIRST. If it raises, propagate and record nothing (the shadow is
        not called). Otherwise call ``shadow(x)`` and ``compare``; any ``Exception`` from either
        is caught and recorded in ``error`` (never raised: a broken candidate must not hurt
        users). Append the record and return the primary result."""
        raise NotImplementedError


class Rollout:
    """A staged canary rollout driven by a deterministic guard.

    ``guard(metrics) -> "ok" | "breach" | "insufficient_data"`` compares canary metrics with the
    control (that comparison is your code, not an LLM's opinion). ``percent`` is the current
    canary percentage, starting at ``stages[0]``. ``status`` is "in_progress", "complete" or
    "rolled_back". ``history`` is a list of ``(percent_before, decision)``.
    """

    def __init__(self, stages: tuple[float, ...] = (1, 5, 25, 100),
                 guard: Callable[[Any], str] | None = None):
        if not stages or list(stages) != sorted(stages):
            raise ValueError("stages must be non-empty and increasing")
        if guard is None:
            raise ValueError("a guard is required")
        self.stages = tuple(stages)
        self.guard = guard
        self._i = 0
        self.percent: float = self.stages[0]
        self.status = "in_progress"
        self.history: list[tuple[float, str]] = []

    def evaluate(self, metrics: Any) -> str:
        """Run the guard on ``metrics`` and return the decision:

        * "breach" → "rollback": ``percent`` becomes 0 and ``status`` "rolled_back".
        * "insufficient_data" → "hold" (don't advance on too little evidence).
        * "ok" → "advance" to the next stage; at the last stage → "hold" and ``status`` becomes
          "complete".
        * any other guard result → ``ValueError``.
        Once rolled back, every later call returns "rollback" without calling the guard; once
        complete, every later call returns "hold" without calling the guard.
        Every decision is appended to ``history``.
        """
        raise NotImplementedError
