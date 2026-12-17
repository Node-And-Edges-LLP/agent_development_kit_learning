"""Retries with exponential backoff. (S2-M1)"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass, field
from typing import Callable, TypeVar

from agentkit.errors import LLMError

T = TypeVar("T")

RETRYABLE_STATUS = frozenset({408, 409, 429, 500, 502, 503, 504})


def is_retryable(exc: BaseException) -> bool:
    """LLMError with status in RETRYABLE_STATUS or status None (network) → True.
    TimeoutError / ConnectionError → True. Everything else → False."""
    raise NotImplementedError


@dataclass
class RetryPolicy:
    max_attempts: int = 4
    base_delay: float = 0.5
    max_delay: float = 8.0
    jitter: float = 0.1  # fraction of the delay added at random
    sleep: Callable[[float], None] = field(default=time.sleep, repr=False)

    def delay(self, attempt: int) -> float:
        """Delay before retry number ``attempt`` (0-based): min(max_delay, base_delay * 2**attempt) * (1 + U(0, jitter))."""
        raise NotImplementedError

    def call(self, fn: Callable[[], T]) -> T:
        """Call fn; retry retryable errors up to max_attempts total; re-raise others immediately."""
        raise NotImplementedError


_ = random  # used by your implementation of delay()
