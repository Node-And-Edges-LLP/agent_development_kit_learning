"""Provider-neutral core types. (S2-M1)

Everything inside the agent speaks these types. Only ``llm.py`` converts to/from the wire format.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Literal

Role = Literal["system", "user", "assistant", "tool"]


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any] = field(default_factory=dict)

    def to_openai(self) -> dict:
        """-> {"id", "type": "function", "function": {"name", "arguments": <JSON string>}}"""
        raise NotImplementedError

    @classmethod
    def from_openai(cls, raw: dict) -> ToolCall:
        """Inverse of to_openai. ``function.arguments`` may be a JSON string, a dict (Ollama) or missing ({}).
        A missing id becomes "call_" + function name."""
        raise NotImplementedError


@dataclass
class Message:
    role: Role
    content: str | list | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_call_id: str | None = None

    def to_openai(self) -> dict:
        """-> {"role", "content"} plus "tool_calls" (only if non-empty) and "tool_call_id" (only if set)."""
        raise NotImplementedError

    @classmethod
    def system(cls, content: str) -> Message:
        return cls("system", content)

    @classmethod
    def user(cls, content: str | list) -> Message:
        return cls("user", content)

    @classmethod
    def assistant(cls, content: str | None, tool_calls: list[ToolCall] | None = None) -> Message:
        return cls("assistant", content, list(tool_calls or []))

    @classmethod
    def tool(cls, content: str, tool_call_id: str) -> Message:
        return cls("tool", content, tool_call_id=tool_call_id)


@dataclass
class Usage:
    prompt_tokens: int = 0
    completion_tokens: int = 0

    @property
    def total(self) -> int:
        raise NotImplementedError

    def __add__(self, other: Usage) -> Usage:
        raise NotImplementedError


@dataclass
class Response:
    content: str | None = None
    reasoning: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)
    finish_reason: str | None = None
    model: str | None = None

    def to_message(self) -> Message:
        """The assistant Message to store in memory (content + tool_calls)."""
        raise NotImplementedError


def dumps(obj: Any) -> str:
    """JSON helper used across the SDK (falls back to str for unknown objects)."""
    return json.dumps(obj, default=str, ensure_ascii=False)
