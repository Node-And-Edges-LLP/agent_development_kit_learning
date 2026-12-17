from typing import Literal

import pytest

from agentkit.rag import InMemoryVectorStore, retrieval_tool
from agentkit.testing import FakeEmbedder
from agentkit.tools import Tool, ToolRegistry, function_schema, tool
from agentkit.types import ToolCall

pytestmark = pytest.mark.m3


def forecast(city: str, days: int = 3, unit: Literal["c", "f"] = "c", tags: list[str] | None = None) -> str:
    """Get a forecast.

    Args:
        city: City name.
        days: Number of days.
    """
    return city


def test_function_schema():
    assert function_schema(forecast) == {
        "type": "object",
        "properties": {
            "city": {"type": "string", "description": "City name."},
            "days": {"type": "integer", "description": "Number of days."},
            "unit": {"type": "string", "enum": ["c", "f"]},
            "tags": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["city"],
    }


def test_tool_decorator_bare():
    @tool
    def add(a: int, b: int) -> int:
        """Add numbers.

        Args:
            a: first number
        """
        return a + b

    assert isinstance(add, Tool) and add.name == "add" and add.description == "Add numbers."
    assert add(a=1, b=2) == 3
    assert add.schema() == {"type": "function", "function": {
        "name": "add", "description": "Add numbers.", "parameters": function_schema(add.fn)}}


def test_tool_decorator_configured():
    @tool(name="rm", description="Delete a file permanently.", requires_approval=True)
    def remove(path: str) -> str:
        """Delete."""
        return "gone"

    assert remove.name == "rm" and remove.description == "Delete a file permanently." and remove.requires_approval


def test_registry_register_and_duplicates(add):
    reg = ToolRegistry([add])

    def shout(text: str) -> str:
        """Upper-case text."""
        return text.upper()

    t = reg.register(shout)
    assert isinstance(t, Tool) and reg.names == ["add", "shout"] and "shout" in reg and len(reg) == 2
    assert [s["function"]["name"] for s in reg.schemas()] == ["add", "shout"]
    with pytest.raises(ValueError):
        reg.register(add)


def test_describe(add):
    assert ToolRegistry([add]).describe() == "- add(a: integer, b: integer): Add two integers."


def test_execute_ok(add):
    r = ToolRegistry([add]).execute(ToolCall("c1", "add", {"a": 1, "b": 2}))
    assert (r.call_id, r.name, r.output, r.is_error) == ("c1", "add", "3", False)


def test_execute_unknown_tool_lists_available(add):
    r = ToolRegistry([add]).execute(ToolCall("c1", "subtract", {}))
    assert r.is_error and "subtract" in r.output and "add" in r.output


@pytest.mark.parametrize("args, needle", [
    ({"a": 1}, "b"),                       # missing required
    ({"a": 1, "b": 2, "c": 3}, "c"),       # unknown param
    ({"a": "x", "b": 2}, "a"),             # wrong type
    ({"a": True, "b": 2}, "a"),            # bool is not an integer here
])
def test_validation_errors(add, args, needle):
    r = ToolRegistry([add]).execute(ToolCall("c", "add", args))
    assert r.is_error and needle in r.output


def test_int_accepted_for_number():
    def half(x: float) -> float:
        """Halve."""
        return x / 2

    assert ToolRegistry([half]).execute(ToolCall("c", "half", {"x": 4})).output == "2.0"


def test_exceptions_become_error_results():
    def boom(x: int) -> int:
        """Explode."""
        raise ValueError("nope")

    r = ToolRegistry([boom]).execute(ToolCall("c", "boom", {"x": 1}))
    assert r.is_error and "ValueError: nope" in r.output


def test_approval():
    @tool(requires_approval=True)
    def danger() -> str:
        """Danger."""
        return "boom"

    denied = ToolRegistry([danger]).execute(ToolCall("c", "danger", {}))
    assert denied.is_error and "denied" in denied.output.lower()
    seen = []
    allowed = ToolRegistry([danger], approve=lambda t, a: seen.append((t.name, a)) or True).execute(ToolCall("c", "danger", {}))
    assert allowed.output == "boom" and seen == [("danger", {})]


def test_parse_error_call(add):
    r = ToolRegistry([add]).execute(ToolCall("c", "__parse_error__", {"error": "bad JSON"}))
    assert r.is_error and "Could not parse" in r.output and "bad JSON" in r.output


def test_retrieval_tool():
    store = InMemoryVectorStore(FakeEmbedder())
    store.add(["apple banana", "zzz"], [{"source": "fruit.md"}, {"source": "z.md"}])
    t = retrieval_tool(store, k=1)
    assert t.name == "search_docs" and list(t.parameters["properties"]) == ["query"]
    assert t(query="banana apple").startswith("[1] (source: fruit.md) apple banana")
