"""Events emitted by agents. (S2-M4)"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable

Subscriber = Callable[["Event"], None]


@dataclass
class Event:
    kind: str
    data: dict
    agent: str = "agent"
    run_id: str = ""
    parent_run_id: str | None = None
    ts: float = field(default_factory=time.time)


class EventBus:
    def __init__(self) -> None:
        self._subscribers: list[Subscriber] = []

    def subscribe(self, fn: Subscriber) -> Callable[[], None]:
        """Register fn; return a function that unsubscribes it."""
        raise NotImplementedError

    def emit(self, event: Event) -> None:
        """Deliver to all subscribers in order. A failing subscriber must not break the agent or other subscribers."""
        raise NotImplementedError
