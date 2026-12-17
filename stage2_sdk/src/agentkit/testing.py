"""Test helpers that ship with the SDK (provided, not a milestone).

Use ``ScriptedLLM`` in your own agents' tests, exactly as the Stage 1 notebooks did.
"""

from __future__ import annotations

import copy
from typing import Any

from agentkit.types import Response, ToolCall, Usage


class ScriptedLLM:
    """Replays canned replies. Each reply is a str (content), a Response, or a dict with Response fields;
    ``tool_calls`` in a dict may be ToolCall objects or ``{"name", "arguments", "id"?}`` dicts.
    Every call is recorded in ``self.calls`` as ``{"messages": [...], "tools": ..., "params": ...}``."""

    def __init__(self, replies: list[str | dict | Response]):
        self.replies = list(replies)
        self.calls: list[dict[str, Any]] = []

    def generate(self, messages, tools=None, **params) -> Response:
        self.calls.append({"messages": copy.deepcopy(list(messages)), "tools": tools, "params": params})
        if not self.replies:
            raise AssertionError("ScriptedLLM ran out of replies")
        reply = self.replies.pop(0)
        if isinstance(reply, Response):
            return reply
        if isinstance(reply, str):
            return Response(content=reply, usage=Usage(10, 5))
        reply = dict(reply)
        calls = []
        for i, tc in enumerate(reply.pop("tool_calls", [])):
            if isinstance(tc, ToolCall):
                calls.append(tc)
            else:
                calls.append(ToolCall(tc.get("id", f"call_{len(self.calls)}_{i}"), tc["name"], tc.get("arguments", {})))
        reply.setdefault("usage", Usage(10, 5))
        return Response(tool_calls=calls, **reply)


class FakeEmbedder:
    """Letter-count embedding: deterministic, good enough to test retrieval logic."""

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [[t.lower().count(c) + 1e-6 for c in "abcdefghijklmnopqrstuvwxyz"] for t in texts]
