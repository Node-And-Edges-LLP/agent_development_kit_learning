"""Tools: definition, schema generation, validation, execution. (S2-M3)"""

from __future__ import annotations

import inspect
import typing
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable

from agentkit.types import ToolCall

ApprovalFn = Callable[["Tool", dict], bool]

PRIMITIVES = {str: "string", int: "integer", float: "number", bool: "boolean", list: "array", dict: "object"}


def function_schema(fn: Callable) -> dict:
    """JSON Schema for fn's parameters: {"type": "object", "properties": {...}, "required": [...]}.

    - str/int/float/bool/list/dict → primitive types; unknown → "string"
    - list[X] → {"type": "array", "items": <schema of X>}
    - Literal["a", "b"] → {"type": "string", "enum": ["a", "b"]}
    - X | None / Optional[X] → schema of X (and the param is not required if it has a default)
    - Params with defaults are not required. Skip *args/**kwargs.
    - Google-style docstring "Args:" lines ("    name: text") become each property's "description".
    """
    raise NotImplementedError


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict
    fn: Callable[..., Any] = field(repr=False)
    requires_approval: bool = False

    def __call__(self, **kwargs) -> Any:
        return self.fn(**kwargs)

    def schema(self) -> dict:
        """OpenAI tool schema {"type": "function", "function": {"name", "description", "parameters"}}."""
        raise NotImplementedError


def tool(fn: Callable | None = None, *, name: str | None = None, description: str | None = None,
         requires_approval: bool = False):
    """Decorator usable as ``@tool`` and ``@tool(name=..., requires_approval=True)``.
    description defaults to the FIRST paragraph of the docstring (not the Args section)."""
    raise NotImplementedError


@dataclass
class ToolResult:
    call_id: str
    name: str
    output: str
    is_error: bool = False


class ToolRegistry:
    """Holds tools and executes ToolCalls safely.

    ``approve(tool, args) -> bool`` is consulted for tools with requires_approval. If no approve function is
    configured, such tools are DENIED (safe default).
    """

    def __init__(self, tools: Iterable[Tool | Callable] = (), approve: ApprovalFn | None = None):
        self._tools: dict[str, Tool] = {}
        self.approve = approve
        for t in tools:
            self.register(t)

    def register(self, t: Tool | Callable) -> Tool:
        """Plain callables are wrapped with ``tool()``. Duplicate names raise ValueError."""
        raise NotImplementedError

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    @property
    def names(self) -> list[str]:
        return list(self._tools)

    def __contains__(self, name: str) -> bool:
        return name in self._tools

    def __len__(self) -> int:
        return len(self._tools)

    def schemas(self) -> list[dict]:
        raise NotImplementedError

    def describe(self) -> str:
        """One line per tool: "- name(param: type, ...): description" (used by text planners)."""
        raise NotImplementedError

    def validate(self, t: Tool, args: dict) -> list[str]:
        """Human/LLM-readable problems: missing required params, unknown params, wrong primitive types
        (ints are acceptable for "number"; bools are NOT acceptable for "integer"/"number")."""
        raise NotImplementedError

    def execute(self, call: ToolCall) -> ToolResult:
        """Never raises. Errors → ToolResult(is_error=True) with a message that helps the model recover:
        unknown tool (list available names), validation problems, denied approval, exceptions ("ExcType: msg").
        Non-string outputs are converted with str().
        Special case: a call named "__parse_error__" (produced by ReActPlanner for malformed actions) returns
        is_error=True with "Could not parse your action: <arguments['error']>. Follow the required format."
        """
        raise NotImplementedError


_unused = (inspect, typing)
