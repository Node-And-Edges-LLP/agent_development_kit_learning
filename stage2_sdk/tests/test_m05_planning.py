import pytest
from conftest import tool_reply

from agentkit.agent import Agent
from agentkit.memory import BufferMemory
from agentkit.planning import NativePlanner, PlanAndSolvePlanner, Planner, ReActPlanner, Reflector
from agentkit.testing import ScriptedLLM
from agentkit.tools import ToolRegistry, ToolResult
from agentkit.types import Message, Response, ToolCall

pytestmark = pytest.mark.m5


def test_planners_satisfy_protocol():
    for p in (NativePlanner(), ReActPlanner(), PlanAndSolvePlanner()):
        assert isinstance(p, Planner)


def test_native_planner(add):
    p = NativePlanner()
    assert p.tool_schemas(ToolRegistry()) is None
    assert p.tool_schemas(ToolRegistry([add]))[0]["function"]["name"] == "add"
    assert p.is_final(Response(content="x")) and not p.is_final(Response(tool_calls=[ToolCall("c", "add", {})]))
    assert p.observation(ToolResult("c", "add", "3")) == Message.tool("3", "c")


def test_react_prompt_lists_tools_and_format(add):
    s = ReActPlanner().system_prompt(ToolRegistry([add]))
    assert all(word in s for word in ("THOUGHT", "ACTION", "final_answer", "add("))


def test_react_parse_action():
    p = ReActPlanner()
    raw = Response(content='THOUGHT: need sum\nACTION: {"tool": "add", "kwargs": {"a": 1, "b": 2}}')
    r = p.parse(raw)
    assert r.reasoning == "need sum" and r.tool_calls[0].name == "add" and r.tool_calls[0].arguments == {"a": 1, "b": 2}
    assert raw.tool_calls == []  # input not mutated
    r2 = p.parse(Response(content='THOUGHT: again\nACTION: {"tool": "add", "kwargs": {"a": 1, "b": 2}}'))
    assert r2.tool_calls[0].id != r.tool_calls[0].id


def test_react_final_answer_variants():
    p = ReActPlanner()
    r = p.parse(Response(content='THOUGHT: done\nACTION: {"tool": "final_answer", "kwargs": "42"}'))
    assert p.is_final(r) and r.content == "42"
    assert p.parse(Response(content='ACTION: {"tool": "final_answer", "kwargs": {"answer": "43"}}')).content == "43"
    direct = p.parse(Response(content="Just answering."))
    assert p.is_final(direct) and direct.content == "Just answering."


def test_react_parse_error():
    r = ReActPlanner().parse(Response(content='ACTION: {"tool": add}'))
    assert r.tool_calls[0].name == "__parse_error__" and "error" in r.tool_calls[0].arguments


def test_react_end_to_end(add):
    llm = ScriptedLLM([
        'THOUGHT: sum\nACTION: {"tool": "add", "kwargs": {"a": 2, "b": 3}}',
        'THOUGHT: done\nACTION: {"tool": "final_answer", "kwargs": "5"}',
    ])
    r = Agent(llm, tools=[add], planner=ReActPlanner()).run("2+3?")
    assert r.output == "5"
    second = llm.calls[1]["messages"]
    assert second[-1] == Message.user("OBSERVATION: 5")
    assert second[-2].role == "assistant" and second[-2].tool_calls == []   # raw text stored, no fake native calls
    assert llm.calls[0]["tools"] is None and "add(" in second[0].content


def test_plan_and_solve(add):
    p, reg = PlanAndSolvePlanner(), ToolRegistry([add])
    p.setup(reg)
    assert {"update_plan", "mark_done"} <= set(reg.names)
    assert reg.execute(ToolCall("1", "update_plan", {"items": ["search", "summarize"]})).output == "[ ] 1. search\n[ ] 2. summarize"
    assert reg.execute(ToolCall("2", "mark_done", {"index": 1})).output == "[x] 1. search\n[ ] 2. summarize"
    assert "update_plan" in p.system_prompt(reg)


def test_reflector():
    mem = BufferMemory()
    mem.add(Message.user("task"))
    r = Reflector(ScriptedLLM(["stop looping"]), every=2)
    assert r.maybe_reflect(mem, 1) is False and r.maybe_reflect(mem, 2) is True
    assert mem.messages()[-1] == Message.user("[Reflection] stop looping")


def test_agent_uses_reflector_after_tool_steps(add):
    llm = ScriptedLLM([tool_reply(("add", {"a": 1, "b": 1})), "2"])
    Agent(llm, tools=[add], reflector=Reflector(ScriptedLLM(["fine"]), every=1)).run("1+1")
    assert Message.user("[Reflection] fine") in llm.calls[1]["messages"]
