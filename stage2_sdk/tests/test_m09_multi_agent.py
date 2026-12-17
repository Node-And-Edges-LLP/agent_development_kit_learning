import pytest
from conftest import tool_reply

from agentkit.agent import Agent
from agentkit.multi_agent import Pipeline, Router
from agentkit.testing import ScriptedLLM
from agentkit.tracing import TrajectoryRecorder

pytestmark = pytest.mark.m9


def test_as_tool_schema_and_call():
    t = Agent(ScriptedLLM(["42"]), name="math").as_tool()
    assert t.name == "ask_math" and "math" in t.description
    assert t.parameters == {"type": "object", "properties": {"task": {"type": "string"}}, "required": ["task"]}
    assert t(task="6*7") == "42"


def test_as_tool_custom_name_and_fresh_memory():
    llm = ScriptedLLM(["a", "b"])
    t = Agent(llm, name="s").as_tool(name="helper", description="Helps.", fresh=True)
    t(task="one")
    t(task="two")
    assert t.name == "helper" and t.description == "Helps."
    assert [m.content for m in llm.calls[1]["messages"]] == ["You are a helpful assistant.", "two"]


def test_orchestrator_links_traces():
    sub = Agent(ScriptedLLM(["42"]), name="math")
    boss = Agent(ScriptedLLM([tool_reply(("ask_math", {"task": "6*7"}, "c1")), "It is 42"]), tools=[sub.as_tool()], name="boss")
    rec = TrajectoryRecorder()
    boss.events.subscribe(rec)
    sub.events.subscribe(rec)
    r = boss.run("6*7?")
    assert r.output == "It is 42"
    children = rec.children(r.run_id)
    assert len(children) == 1 and rec.runs[children[0]][0].agent == "math"


def test_router():
    billing = Agent(ScriptedLLM(["refund issued"]), name="billing")
    tech = Agent(ScriptedLLM([]), name="tech")
    routes = {"billing": (billing, "payments, refunds"), "tech": (tech, "bugs, outages")}
    router = Router(ScriptedLLM(["Billing"]), routes)
    assert router.run("refund me").output == "refund issued" and router.last_route == "billing"
    assert "payments, refunds" in str(router.llm.calls[0]["messages"])
    assert Router(ScriptedLLM(["??"]), routes).choose("x") == "billing"
    assert Router(ScriptedLLM(["??"]), routes, default="tech").choose("x") == "tech"
    assert Router(ScriptedLLM(["I think tech."]), routes).choose("x") == "tech"


def test_pipeline():
    editor_llm = ScriptedLLM(["final"])
    r = Pipeline([Agent(ScriptedLLM(["draft"]), name="writer"), Agent(editor_llm, name="editor")]).run("topic")
    assert r.output == "final" and editor_llm.calls[0]["messages"][-1].content == "draft"
    assert r.usage.total == 30 and len(r.steps) == 2
