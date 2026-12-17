import pytest

from agentkit.agent import Agent
from agentkit.loops import (END, CodeActPlanner, Graph, JSONFileCheckpointStore, PlanExecute, ReWOO,
                            evaluator_optimizer, parse_numbered_list, parse_rewoo_plan, python_tool)
from agentkit.testing import ScriptedLLM
from agentkit.tools import ToolRegistry, tool
from agentkit.types import Message

pytestmark = pytest.mark.m12


def build_graph(**kw):
    g = Graph("draft", interrupt_before={"publish"}, **kw)
    g.add_node("draft", lambda s: {**s, "tries": s["tries"] + 1, "text": "ok" if s["tries"] >= 1 else "bad"})
    g.add_node("validate", lambda s: {**s, "valid": s["text"] == "ok"})
    g.add_node("publish", lambda s: {**s, "published": True})
    g.add_edge("draft", "validate")
    g.add_edge("validate", lambda s: "publish" if s["valid"] else "draft")
    g.add_edge("publish", END)
    return g


# ---------------------------------------------------------------- Graph
def test_graph_conditional_retry_and_approval():
    r = build_graph(approve=lambda n, s: True).run({"tries": 0})
    assert r.status == "done" and r.trace == ["draft", "validate", "draft", "validate", "publish"]
    assert r.state["published"] is True


def test_graph_does_not_mutate_input():
    g = Graph("a").add_node("a", lambda s: (s["log"].append(1), s)[1]).add_edge("a", END)  # mutates in place
    state = {"log": []}
    assert g.run(state).state == {"log": [1]}
    assert state == {"log": []}


def test_graph_interrupt_and_resume():
    g = build_graph()  # default approve → deny
    r = g.run({"tries": 0}, thread_id="t1")
    assert r.status == "interrupted" and "published" not in r.state
    assert g.resume("t1", approved=False).status == "interrupted"
    r2 = g.resume("t1", approved=True)
    assert r2.status == "done" and r2.trace == ["publish"] and r2.state["published"]
    assert g.resume("t1").trace == []


def test_graph_resume_survives_restart(tmp_path):
    build_graph(store=JSONFileCheckpointStore(tmp_path)).run({"tries": 0}, thread_id="job-7")
    fresh = build_graph(store=JSONFileCheckpointStore(tmp_path))   # e.g. after a process restart
    r = fresh.resume("job-7", approved=True)
    assert r.status == "done" and r.state["tries"] == 2


def test_graph_max_steps_and_decorator():
    g = Graph("loop", max_steps=4)

    @g.node()
    def loop(s):
        return {**s, "n": s.get("n", 0) + 1}

    g.add_edge("loop", "loop")
    r = g.run({})
    assert r.status == "max_steps" and r.state["n"] == 4


def test_graph_missing_edge():
    g = Graph("a").add_node("a", lambda s: s)
    with pytest.raises(ValueError):
        g.run({})


# ---------------------------------------------------------------- Evaluator-Optimizer
def test_evaluator_optimizer():
    drafts = iter(["v1", "v2", "v3"])
    seen = []

    def generate(feedback):
        seen.append(feedback)
        return next(drafts)

    scores = {"v1": (0.2, "too short"), "v2": (0.9, "almost"), "v3": (0.5, "worse")}
    r = evaluator_optimizer(generate, lambda c: scores[c], threshold=0.95, max_rounds=3)
    assert (r.best, r.score, r.rounds) == ("v2", 0.9, 3) and seen == [None, "too short", "almost"]
    assert evaluator_optimizer(lambda f: "x", lambda c: (1.0, ""), max_rounds=5).rounds == 1


# ---------------------------------------------------------------- Plan-and-Execute
def test_parse_numbered_list():
    assert parse_numbered_list("Plan:\n1. a\n2) b\nok") == ["a", "b"]


def test_plan_execute_with_callable_and_replan():
    llm = ScriptedLLM(["1. fetch\n2. parse", "1. parse leniently", "Answer: 42"])

    def execute(step, results):
        if step == "parse":
            raise ValueError("bad format")
        return f"ok:{step}"

    r = PlanExecute(llm, execute).run("get number")
    assert r.plan == ["fetch", "parse"] and r.replans == 1 and r.answer == "Answer: 42"
    assert [s for s, _ in r.results] == ["fetch", "parse leniently"] and len(llm.calls) == 3


def test_plan_execute_with_agent_executor():
    worker = Agent(ScriptedLLM(["done A", "done B"]), name="worker")
    r = PlanExecute(ScriptedLLM(["1. A\n2. B", "final"]), worker).run("t")
    assert r.results == [("A", "done A"), ("B", "done B")] and r.answer == "final"


# ---------------------------------------------------------------- ReWOO
def test_rewoo():
    @tool
    def lookup(query: str) -> str:
        """Look something up."""
        return "11"

    @tool
    def double(x: str) -> str:
        """Double a number."""
        return str(int(x) * 2)

    assert parse_rewoo_plan("#E1 = lookup[a b]\n#E2 = double[#E1]") == [("#E1", "lookup", "a b"), ("#E2", "double", "#E1")]
    llm = ScriptedLLM(["#E1 = lookup[chennai]\n#E2 = double[#E1]\n#E3 = nope[x]", "22 million"])
    r = ReWOO(llm, ToolRegistry([lookup, double])).run("twice the population?")
    assert r.evidence["#E1"] == "11" and r.evidence["#E2"] == "22" and "nope" in r.evidence["#E3"]
    assert r.answer == "22 million" and len(llm.calls) == 2
    assert "lookup(" in str(llm.calls[0]["messages"]) and "22" in str(llm.calls[1]["messages"])


# ---------------------------------------------------------------- CodeAct
def test_python_tool(tmp_path):
    t = python_tool(timeout=2, workspace=tmp_path)
    assert t.name == "python" and t.requires_approval and list(t.parameters["properties"]) == ["code"]
    assert t(code="print(6*7)") == "42"
    assert "timed out" in t(code="while True: pass")


def test_codeact_planner_requires_python_tool():
    with pytest.raises(ValueError):
        Agent(ScriptedLLM([]), planner=CodeActPlanner())


def test_codeact_agent_end_to_end(tmp_path):
    llm = ScriptedLLM(["Let me compute.\n```python\nprint(sum(range(10)))\n```", "The sum is 45."])
    agent = Agent(llm, tools=[python_tool(workspace=tmp_path)], planner=CodeActPlanner(), approve=lambda t, a: True)
    r = agent.run("sum of 0..9?")
    assert r.output == "The sum is 45." and llm.calls[0]["tools"] is None
    assert llm.calls[1]["messages"][-1] == Message.user("Output:\n45")
    assert "```python" in llm.calls[0]["messages"][0].content
