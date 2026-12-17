import json

import pytest

from agentkit.agent import RunResult, Step
from agentkit.eval import Benchmark, Evaluator, Example, contains, exact_match, llm_judge, normalize, programmatic
from agentkit.testing import ScriptedLLM
from agentkit.types import Response, Usage

pytestmark = pytest.mark.m8


def make_factory(answers: dict):
    """An agent factory whose agents answer from a dict (an Exception value is raised)."""

    class FakeAgent:
        def run(self, task):
            value = answers[task]
            if isinstance(value, Exception):
                raise value
            return RunResult(value, [Step(0, Response(content=value))], Usage(10, 5), "final")

    return FakeAgent


def test_normalize():
    assert normalize("  Paris.  ") == "paris"
    assert normalize("A \n  b!") == "a b"


def test_scorers():
    assert exact_match("Paris.", Example("q", "paris")) == 1.0
    assert exact_match("Lyon", Example("q", "paris")) == 0.0
    assert contains("The answer is Paris!", Example("q", "paris")) == 1.0
    assert programmatic("short", Example("q", check=lambda t: len(t) < 10)) == 1.0


def test_llm_judge():
    ex = Example("q", "y")
    assert llm_judge(ScriptedLLM(["Score: 0.8, because"]))("x", ex) == pytest.approx(0.8)
    assert llm_judge(ScriptedLLM(["7"]))("x", ex) == 1.0
    assert llm_judge(ScriptedLLM(["no idea"]))("x", ex) == 0.0


def test_evaluator_report():
    bench = Benchmark("toy", [Example("2+2", "4"), Example("capital", "paris"), Example("crash", "x")])
    rep = Evaluator(make_factory({"2+2": "4", "capital": "Paris.", "crash": RuntimeError("boom")}), exact_match).run(bench)
    assert rep.pass_rate == pytest.approx(2 / 3)
    assert "boom" in rep.results[2].error and rep.results[2].score == 0
    assert rep.results[0].steps == 1 and rep.results[0].tokens == 15
    assert rep.avg_tokens == pytest.approx(10.0) and rep.avg_steps == pytest.approx(2 / 3)
    data = json.loads(rep.to_json())
    assert data["name"] == "toy" and data["pass_rate"] == pytest.approx(2 / 3) and len(data["results"]) == 3


def test_fresh_agent_per_example_and_trials():
    created = []

    def factory():
        created.append(1)
        return make_factory({"a": "x"})()

    rep = Evaluator(factory, exact_match, trials=3).run(Benchmark("t", [Example("a", "x")]))
    assert len(created) == 3 and [r.trial for r in rep.results] == [0, 1, 2]


def test_threshold():
    rep = Evaluator(make_factory({"a": "x"}), lambda p, e: 0.6, threshold=0.7).run(Benchmark("t", [Example("a")]))
    assert rep.results[0].passed is False and rep.results[0].score == 0.6
