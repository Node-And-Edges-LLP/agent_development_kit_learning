import pytest
from conftest import tool_reply

from agentkit.agent import Agent, RunResult
from agentkit.events import Event, EventBus
from agentkit.memory import WindowMemory
from agentkit.testing import ScriptedLLM
from agentkit.types import Message

pytestmark = pytest.mark.m4


def test_eventbus_subscribe_unsubscribe_and_isolation():
    bus, got = EventBus(), []

    def broken(e):
        raise RuntimeError("subscriber bug")

    bus.subscribe(broken)
    unsubscribe = bus.subscribe(got.append)
    bus.emit(Event("x", {}))
    unsubscribe()
    bus.emit(Event("y", {}))
    assert [e.kind for e in got] == ["x"]


def test_simple_answer():
    llm = ScriptedLLM(["Hello!"])
    r = Agent(llm, instructions="Be nice.").run("hi")
    assert isinstance(r, RunResult) and r.output == "Hello!" and r.stopped_reason == "final" and len(r.steps) == 1
    assert llm.calls[0]["messages"] == [Message.system("Be nice."), Message.user("hi")]
    assert llm.calls[0]["tools"] is None


def test_tool_loop_with_parallel_calls(add):
    llm = ScriptedLLM([tool_reply(("add", {"a": 1, "b": 2}, "c1"), ("add", {"a": 3, "b": 4}, "c2")), "3 and 7"])
    r = Agent(llm, tools=[add]).run("add stuff")
    assert r.output == "3 and 7" and len(r.steps) == 2
    assert [t.output for t in r.steps[0].tool_results] == ["3", "7"]
    second = llm.calls[1]["messages"]
    assert second[-2:] == [Message.tool("3", "c1"), Message.tool("7", "c2")]
    assert second[-3].role == "assistant" and len(second[-3].tool_calls) == 2
    assert llm.calls[0]["tools"][0]["function"]["name"] == "add"
    assert r.usage.total == 30  # ScriptedLLM reports Usage(10, 5) per call


def test_max_steps(add):
    llm = ScriptedLLM([tool_reply(("add", {"a": 1, "b": 1}))] * 3)
    r = Agent(llm, tools=[add], max_steps=3).run("loop forever")
    assert r.stopped_reason == "max_steps" and len(r.steps) == 3 and r.output == ""


def test_tool_errors_become_observations(add):
    llm = ScriptedLLM([tool_reply(("nope", {}, "c1")), "sorry"])
    r = Agent(llm, tools=[add]).run("x")
    assert r.steps[0].tool_results[0].is_error and r.output == "sorry"
    assert llm.calls[1]["messages"][-1].role == "tool"


def test_memory_persists_between_runs_and_reset():
    llm = ScriptedLLM(["one", "two"])
    agent = Agent(llm)
    agent.run("first")
    agent.run("second")
    assert [m.content for m in llm.calls[1]["messages"]] == ["You are a helpful assistant.", "first", "one", "second"]
    agent.reset()
    assert agent.memory.messages() == [Message.system("You are a helpful assistant.")]


def test_custom_memory_is_used():
    agent = Agent(ScriptedLLM(["ok"]), memory=WindowMemory(5))
    agent.run("x")
    assert len(agent.memory.messages()) == 3


def test_events_sequence(add):
    llm = ScriptedLLM([tool_reply(("add", {"a": 1, "b": 2}, "c1")), "3"])
    agent, events = Agent(llm, tools=[add], name="calc"), []
    agent.events.subscribe(events.append)
    r = agent.run("1+2")
    assert [e.kind for e in events] == ["run_start", "llm_response", "tool_call", "tool_result", "llm_response", "run_end"]
    assert r.run_id and all(e.agent == "calc" and e.run_id == r.run_id for e in events)
    assert events[0].data == {"task": "1+2"}
    assert events[2].data == {"name": "add", "arguments": {"a": 1, "b": 2}}
    assert events[3].data == {"name": "add", "output": "3", "is_error": False}
    assert events[-1].data["stopped_reason"] == "final" and events[-1].data["output"] == "3"


def test_each_run_gets_new_id():
    agent = Agent(ScriptedLLM(["a", "b"]))
    assert agent.run("1").run_id != agent.run("2").run_id


def test_approve_is_passed_to_registry():
    from agentkit.tools import tool

    @tool(requires_approval=True)
    def danger() -> str:
        """Danger."""
        return "boom"

    llm = ScriptedLLM([tool_reply(("danger", {})), "ok"])
    r = Agent(llm, tools=[danger], approve=lambda t, a: True).run("x")
    assert r.steps[0].tool_results[0].output == "boom"
