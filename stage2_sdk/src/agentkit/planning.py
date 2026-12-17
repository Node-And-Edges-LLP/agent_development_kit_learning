"""Planners: how the model reasons, how its output is parsed, how observations are fed back. (S2-M5)"""

from __future__ import annotations

import json
import re
from typing import Protocol, runtime_checkable

from agentkit.tools import ToolRegistry, ToolResult
from agentkit.types import Message, Response, ToolCall


@runtime_checkable
class Planner(Protocol):
    def setup(self, tools: ToolRegistry) -> None: ...
    def system_prompt(self, tools: ToolRegistry) -> str: ...
    def tool_schemas(self, tools: ToolRegistry) -> list[dict] | None: ...
    def parse(self, response: Response) -> Response: ...
    def is_final(self, response: Response) -> bool: ...
    def observation(self, result: ToolResult) -> Message: ...


class NativePlanner:
    """For models with native tool calling: schemas go in the request, results go back as ``tool`` messages."""

    def setup(self, tools: ToolRegistry) -> None:
        pass

    def system_prompt(self, tools: ToolRegistry) -> str:
        return ""

    # Provided (the Agent in S2-M4 needs a working default planner). Study it: it's the baseline you
    # generalise in S2-M5.
    def tool_schemas(self, tools: ToolRegistry) -> list[dict] | None:
        """All schemas, or None when there are no tools."""
        return tools.schemas() if len(tools) else None

    def parse(self, response: Response) -> Response:
        return response

    def is_final(self, response: Response) -> bool:
        return not response.tool_calls

    def observation(self, result: ToolResult) -> Message:
        return Message.tool(result.output, result.call_id)


class ReActPlanner:
    """Text ReAct for models WITHOUT native tool calling.

    system_prompt: explains THOUGHT/ACTION format, lists ``tools.describe()`` and the ``final_answer`` action.
    parse:
      - THOUGHT text → reasoning
      - ACTION JSON {"tool", "kwargs"}:
          * tool == "final_answer" → content = kwargs (str) or kwargs["answer"] (dict); tool_calls = []
          * otherwise → tool_calls = [ToolCall(f"react_{n}", tool, kwargs)] with an incrementing n
      - ACTION present but not valid JSON → tool_calls = [ToolCall(f"react_{n}", "__parse_error__", {"error": msg})]
      - no ACTION at all → the model answered directly: response unchanged (no tool calls → final)
    observation: Message.user("OBSERVATION: <output>")

    parse must return a NEW Response (dataclasses.replace) and never mutate its input: the Agent has already
    stored the raw response in memory.
    """

    FINAL = "final_answer"

    def __init__(self) -> None:
        self._counter = 0

    def setup(self, tools: ToolRegistry) -> None:
        pass

    def system_prompt(self, tools: ToolRegistry) -> str:
        raise NotImplementedError

    def tool_schemas(self, tools: ToolRegistry) -> list[dict] | None:
        return None

    def parse(self, response: Response) -> Response:
        raise NotImplementedError

    def is_final(self, response: Response) -> bool:
        return not response.tool_calls

    def observation(self, result: ToolResult) -> Message:
        raise NotImplementedError


class PlanAndSolvePlanner(NativePlanner):
    """NativePlanner + tools to keep an explicit plan.

    setup registers ``update_plan(items: list[str])`` and ``mark_done(index: int)`` (1-based).
    Both return the rendered plan, e.g. "[x] 1. search\\n[ ] 2. summarize".
    system_prompt tells the model to call update_plan first for multi-step tasks.
    """

    def __init__(self) -> None:
        self.plan: list[dict] = []

    def setup(self, tools: ToolRegistry) -> None:
        raise NotImplementedError

    def system_prompt(self, tools: ToolRegistry) -> str:
        raise NotImplementedError

    def render(self) -> str:
        raise NotImplementedError


class Reflector:
    """Every ``every`` steps: critique the last ``window`` messages with ``llm`` and add
    Message.user("[Reflection] <critique>") to memory."""

    INSTRUCTION = "Critique the agent's recent steps. Point out mistakes or loops and suggest a better next step."

    def __init__(self, llm, every: int = 3, window: int = 6):
        self.llm, self.every, self.window = llm, every, window

    def maybe_reflect(self, memory, step_number: int) -> bool:
        """Return True if a reflection was added."""
        raise NotImplementedError


_unused = (json, re)
