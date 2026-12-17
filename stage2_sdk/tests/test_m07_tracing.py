import pytest
from conftest import tool_reply

from agentkit.agent import Agent
from agentkit.events import Event
from agentkit.testing import ScriptedLLM
from agentkit.tracing import JSONLTracer, Price, TrajectoryRecorder, cost_usd, read_trace
from agentkit.types import Usage

pytestmark = pytest.mark.m7


def test_jsonl_tracer(tmp_path, add):
    path = tmp_path / "nested" / "trace.jsonl"
    agent = Agent(ScriptedLLM([tool_reply(("add", {"a": 1, "b": 2}, "c1")), "3"]), tools=[add])
    agent.events.subscribe(JSONLTracer(path))
    r = agent.run("1+2")
    rows = read_trace(path)
    assert [x["kind"] for x in rows] == ["run_start", "llm_response", "tool_call", "tool_result", "llm_response", "run_end"]
    assert set(rows[0]) >= {"ts", "kind", "agent", "run_id", "parent_run_id", "data"}
    assert rows[0]["run_id"] == r.run_id and rows[2]["data"]["arguments"] == {"a": 1, "b": 2}


def test_llm_response_event_carries_usage(add):
    agent, events = Agent(ScriptedLLM(["hi"])), []
    agent.events.subscribe(events.append)
    agent.run("x")
    usage = events[1].data["usage"]
    assert events[1].kind == "llm_response" and usage.total == 15


def test_recorder_groups_runs(add):
    agent, rec = Agent(ScriptedLLM([tool_reply(("add", {"a": 1, "b": 2})), "3", "plain"]), tools=[add]), TrajectoryRecorder()
    agent.events.subscribe(rec)
    r1, r2 = agent.run("1+2"), agent.run("hi")
    assert list(rec.runs) == [r1.run_id, r2.run_id]
    assert rec.tool_calls(r1.run_id) == [("add", {"a": 1, "b": 2})]
    assert rec.tool_calls() == []  # default: last run


def test_recorder_children():
    rec = TrajectoryRecorder()
    rec(Event("run_start", {}, run_id="p"))
    rec(Event("run_start", {}, run_id="c1", parent_run_id="p"))
    rec(Event("run_start", {}, run_id="c2", parent_run_id="p"))
    assert rec.children("p") == ["c1", "c2"]


def test_cost():
    assert cost_usd(Usage(1_000_000, 500_000), Price(0.10, 0.40)) == pytest.approx(0.30)
