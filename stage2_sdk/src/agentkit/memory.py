"""Short-term memory strategies. (S2-M2)"""

from __future__ import annotations

from typing import Callable, Protocol, runtime_checkable

from agentkit.types import Message


@runtime_checkable
class Memory(Protocol):
    def add(self, message: Message) -> None: ...
    def messages(self) -> list[Message]: ...
    def clear(self) -> None: ...


class BufferMemory:
    """Keeps everything."""

    def __init__(self) -> None:
        self._messages: list[Message] = []

    def add(self, message: Message) -> None:
        raise NotImplementedError

    def messages(self) -> list[Message]:
        """Return a COPY of the list (callers must not be able to mutate internal state)."""
        raise NotImplementedError

    def clear(self) -> None:
        raise NotImplementedError


class WindowMemory(BufferMemory):
    """System messages + the last ``max_messages`` other messages.

    Tool-pair safety: the window must never START with a ``tool`` message (its assistant ``tool_calls``
    message would be cut off). Drop leading tool messages until the window starts with something else.
    Trimming happens in ``messages()``; ``add`` stores everything.
    """

    def __init__(self, max_messages: int = 20):
        super().__init__()
        self.max_messages = max_messages

    def messages(self) -> list[Message]:
        raise NotImplementedError


def estimate_tokens(message: Message) -> int:
    """Rough estimate: len(str(content or "")) // 4 + 4 per message, + 20 per tool call."""
    raise NotImplementedError


class TokenBudgetMemory(BufferMemory):
    """System messages + as many recent messages as fit ``max_tokens`` (same tool-pair safety as WindowMemory)."""

    def __init__(self, max_tokens: int = 4000, estimator: Callable[[Message], int] = estimate_tokens):
        super().__init__()
        self.max_tokens = max_tokens
        self.estimator = estimator

    def messages(self) -> list[Message]:
        raise NotImplementedError


class SummaryMemory(BufferMemory):
    """When non-system messages exceed ``summarize_after``, everything except the last ``keep_last`` is summarised by
    ``llm`` into ONE system message starting with "Summary of earlier conversation:" (inserted after the original
    system messages, replacing any previous summary). Summarisation happens in ``add``."""

    PROMPT = (
        "Summarise the conversation below. Keep names, numbers, decisions and open questions.\n\n"
        "{previous}\n\n{conversation}"
    )
    PREFIX = "Summary of earlier conversation:"

    def __init__(self, llm, keep_last: int = 4, summarize_after: int = 10):
        super().__init__()
        self.llm, self.keep_last, self.summarize_after = llm, keep_last, summarize_after

    def add(self, message: Message) -> None:
        raise NotImplementedError
