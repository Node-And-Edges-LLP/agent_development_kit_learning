"""Shared fixtures. Tools are built inside fixtures (not at import time) so that early milestones'
tests can be collected before `@tool` (S2-M3) is implemented."""

import pytest


@pytest.fixture
def add():
    from agentkit.tools import tool

    @tool
    def add(a: int, b: int) -> int:
        """Add two integers."""
        return a + b

    return add


def tool_reply(*calls):
    """Build a ScriptedLLM reply with tool calls: tool_reply(("add", {"a": 1, "b": 2}, "c1"), ...)"""
    out = []
    for c in calls:
        name, args = c[0], c[1]
        d = {"name": name, "arguments": args}
        if len(c) > 2:
            d["id"] = c[2]
        out.append(d)
    return {"tool_calls": out}
