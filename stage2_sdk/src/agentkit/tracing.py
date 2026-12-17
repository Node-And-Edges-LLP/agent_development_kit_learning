"""Tracing, trajectories and cost. (S2-M7)"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from agentkit.events import Event
from agentkit.types import Usage


class JSONLTracer:
    """EventBus subscriber writing one JSON object per event:
    {"ts", "kind", "agent", "run_id", "parent_run_id", "data"}. Serialise dataclasses (e.g. Usage) with
    dataclasses.asdict so traces stay analysable; other non-JSON values via str. Create parent dirs."""

    def __init__(self, path: str | Path = "traces/trace.jsonl"):
        self.path = Path(path)

    def __call__(self, event: Event) -> None:
        raise NotImplementedError


def read_trace(path: str | Path) -> list[dict]:
    raise NotImplementedError


class TrajectoryRecorder:
    """EventBus subscriber grouping events by run_id: ``runs`` = {run_id: [Event, ...]} (insertion ordered).

    Helpers:
      - tool_calls(run_id=None) → [(name, arguments)] for the given run (default: the last run)
      - children(run_id) → run_ids whose parent_run_id == run_id (multi-agent)
    """

    def __init__(self) -> None:
        self.runs: dict[str, list[Event]] = {}

    def __call__(self, event: Event) -> None:
        raise NotImplementedError

    def tool_calls(self, run_id: str | None = None) -> list[tuple[str, dict]]:
        raise NotImplementedError

    def children(self, run_id: str) -> list[str]:
        raise NotImplementedError


@dataclass(frozen=True)
class Price:
    input_per_m: float
    output_per_m: float


def cost_usd(usage: Usage, price: Price) -> float:
    raise NotImplementedError


class ConsolePrinter:
    """Optional pretty printer subscriber (not covered by tests). Uses `rich` if installed."""

    def __call__(self, event: Event) -> None:
        print(f"[{event.agent}:{event.kind}]", json.dumps(event.data, default=str)[:200])
