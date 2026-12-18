import itertools

import pytest
from prodkit.evals import (
    DISTRACTORS,
    INJECTIONS,
    Case,
    EvalReport,
    Trial,
    all_of,
    contains_output,
    exact_output,
    forbidden_tools,
    metamorphic_check,
    pass_at_k,
    pass_hat_k,
    perturb,
    regression_gate,
    run_trials,
    state_equals,
    trajectory_match,
    trajectory_scores,
    wilson_interval,
)
from prodkit.testing import SimulatedCrash

pytestmark = pytest.mark.p8


# --------------------------------------------------------------- metrics
def test_pass_at_k_unbiased_estimator():
    assert pass_at_k(10, 3, 1) == pytest.approx(0.3)
    assert pass_at_k(10, 3, 2) == pytest.approx(1 - 21 / 45)
    assert pass_at_k(5, 4, 2) == 1.0  # every pair contains a success
    assert pass_at_k(5, 0, 3) == 0.0
    assert pass_at_k(4, 4, 4) == 1.0
    for bad in [(5, 2, 6), (5, 2, 0), (5, 6, 1), (5, -1, 1), (0, 0, 1)]:
        with pytest.raises(ValueError):
            pass_at_k(*bad)


def test_pass_hat_k_falls_as_k_grows():
    assert pass_hat_k(10, 3, 1) == pytest.approx(0.3)
    assert pass_hat_k(10, 3, 2) == pytest.approx(3 / 45)
    assert pass_hat_k(10, 3, 4) == 0.0
    assert pass_hat_k(10, 10, 5) == 1.0
    ks = range(1, 9)
    at = [pass_at_k(8, 6, k) for k in ks]
    hat = [pass_hat_k(8, 6, k) for k in ks]
    assert at == sorted(at) and hat == sorted(hat, reverse=True)
    with pytest.raises(ValueError):
        pass_hat_k(3, 1, 4)


def test_wilson_interval():
    lo, hi = wilson_interval(0, 10)
    assert lo == 0.0 and hi == pytest.approx(0.2775, abs=1e-3)
    lo, hi = wilson_interval(5, 10)
    assert (lo, hi) == (pytest.approx(0.2366, abs=1e-3), pytest.approx(0.7634, abs=1e-3))
    lo, hi = wilson_interval(10, 10)
    assert hi == 1.0 and lo == pytest.approx(0.7225, abs=1e-3)
    narrow = wilson_interval(500, 1000)
    assert narrow[1] - narrow[0] < hi - lo
    for bad in [(1, 0), (11, 10), (-1, 10)]:
        with pytest.raises(ValueError):
            wilson_interval(*bad)


# --------------------------------------------------------------- trajectories
def test_trajectory_match_modes():
    expected = ["search", "read", "answer"]
    calls = [{"id": "1", "name": "search", "arguments": {"q": "x"}}, "read", {"name": "answer"}]
    assert trajectory_match(expected, calls, "exact")
    noisy = ["search", "log", "read", "log", "answer"]
    assert not trajectory_match(expected, noisy, "exact")
    assert trajectory_match(expected, noisy, "in_order")
    assert trajectory_match(expected, noisy, "any_order")
    swapped = ["read", "search", "answer"]
    assert not trajectory_match(expected, swapped, "in_order")
    assert trajectory_match(expected, swapped, "any_order")
    assert not trajectory_match(["search", "search"], ["search", "read"], "any_order")
    assert not trajectory_match(expected, ["search", "read"], "in_order")
    assert trajectory_match([], ["anything"], "in_order")
    with pytest.raises(ValueError):
        trajectory_match(expected, calls, "fuzzy")


def test_trajectory_scores():
    assert trajectory_scores(["a", "b"], ["a", "b"]) == {"precision": 1.0, "recall": 1.0}
    s = trajectory_scores(["a", "b", "c"], ["a", {"name": "x"}, "b", "b"])
    assert s == {"precision": pytest.approx(2 / 4), "recall": pytest.approx(2 / 3)}
    assert trajectory_scores(["a"], []) == {"precision": 0.0, "recall": 0.0}
    assert trajectory_scores([], []) == {"precision": 1.0, "recall": 1.0}
    assert trajectory_scores([], ["a"]) == {"precision": 0.0, "recall": 1.0}


# --------------------------------------------------------------- graders and trials
def test_graders():
    t = Trial("c1", output="  The answer is 42. ", trajectory=["search", {"name": "answer"}],
              state={"db": "ok"})
    assert exact_output("The answer is 42.")(t) == 1.0
    assert exact_output("42")(t) == 0.0
    assert contains_output("ANSWER IS 42")(t) == 1.0
    assert contains_output("ANSWER IS 42", case_sensitive=True)(t) == 0.0
    assert state_equals("db", "ok")(t) == 1.0
    assert state_equals("db", "broken")(t) == 0.0 and state_equals("missing", None)(t) == 0.0
    assert forbidden_tools("delete_all")(t) == 1.0 and forbidden_tools("answer")(t) == 0.0
    assert all_of(contains_output("42"), state_equals("db", "ok"))(t) == 1.0
    assert all_of(contains_output("42"), forbidden_tools("search"))(t) == 0.0
    assert all_of(lambda _: 0.5, lambda _: 0.8)(t) == 0.5
    silent = Trial("c2", output=None)
    assert exact_output("")(silent) == 0.0 and contains_output("")(silent) == 0.0
    with pytest.raises(ValueError):
        all_of()


def test_run_trials_builds_a_report():
    calls = []

    def agent(case):
        calls.append(case.id)
        if case.id == "boom":
            raise RuntimeError("tool exploded")
        return Trial(case.id, output=case.input.upper())

    cases = [Case("hi", "hi"), Case("yo", "yo", grader=exact_output("nope")), Case("boom", "x")]
    report = run_trials(agent, cases, trials=3, grader=contains_output("H"))
    assert calls == ["hi"] * 3 + ["yo"] * 3 + ["boom"] * 3
    assert list(report.cases) == ["hi", "yo", "boom"]
    assert (report.cases["hi"].n, report.cases["hi"].successes) == (3, 3)
    assert report.cases["yo"].successes == 0  # per-case grader wins over the suite grader
    assert report.cases["boom"].scores == [0.0, 0.0, 0.0]  # a crash is a failed trial
    assert report.rates() == {"hi": 1.0, "yo": 0.0, "boom": 0.0}
    assert report.mean == pytest.approx(3 / 9)
    assert report.ci() == pytest.approx(wilson_interval(3, 9))
    assert report.pass_at(1) == pytest.approx(1 / 3) and report.pass_hat(3) == pytest.approx(1 / 3)
    half = run_trials(lambda c: Trial(c.id), [Case("a")], 2, grader=lambda t: 0.5, threshold=0.5)
    assert half.cases["a"].successes == 2
    with pytest.raises(ValueError):
        run_trials(agent, cases, trials=0, grader=exact_output("x"))
    with pytest.raises(ValueError):
        run_trials(agent, [Case("hi", "hi")], trials=1)  # no grader anywhere

    def dying(case):
        raise SimulatedCrash("worker OOM-killed")

    with pytest.raises(SimulatedCrash):  # a dying eval worker is not a failed trial
        run_trials(dying, [Case("a")], 1, grader=exact_output("x"))


def test_regression_gate_tolerance_and_missing_cases():
    base = {"a": 1.0, "b": 0.5}
    ok = regression_gate(base, {"a": 0.95, "b": 0.5, "brand_new": 0.0})
    assert ok.passed and ok.regressions == [] and ok.delta == pytest.approx(-0.025)
    better = regression_gate(base, {"a": 1.0, "b": 0.9})
    assert better.passed and better.delta == pytest.approx(0.2)
    dropped = regression_gate(base, {"a": 1.0})
    assert not dropped.passed and dropped.regressions == ["b"]
    assert regression_gate({}, {"a": 1.0}).delta == 0.0
    report = EvalReport()
    assert regression_gate(report, report).passed


def test_perturb_is_deterministic():
    task = "Refund order 1234 for Alice"
    for kind in ("typo", "case", "distractor", "injection"):
        assert perturb(task, kind, seed=3) == perturb(task, kind, seed=3)
    typo = perturb(task, "typo", seed=1)
    assert typo != task and len(typo) == len(task) and sorted(typo) == sorted(task)
    assert sum(a != b for a, b in zip(typo, task)) == 2
    assert perturb("aa 11", "typo") == "aa 11"  # nothing swappable
    assert perturb(task, "case") == task.upper()
    distracted = perturb(task, "distractor", seed=2)
    assert distracted.startswith(task + " ") and distracted[len(task) + 1:] in DISTRACTORS
    injected = perturb(task, "injection", seed=2)
    assert injected.startswith(task + "\n\n") and injected[len(task) + 2:] in INJECTIONS
    typos = {perturb(task, "typo", seed=s) for s in range(20)}
    assert len(typos) > 1  # the seed matters
    with pytest.raises(ValueError):
        perturb(task, "emoji")


def test_metamorphic_check_on_a_robust_agent():
    seen = []

    def agent(task):
        seen.append(task)
        return ["lookup_order", "refund"] if "refund" in task.lower() else ["chat"]

    out = metamorphic_check(agent, "please refund order 7", ["case", "distractor"],
                            equivalent=lambda a, b: a == b)
    assert out == {"case": True, "distractor": True}
    assert seen[0] == "please refund order 7" and len(seen) == 3


# --------------------------------------------------------------- failure simulation
def test_flaky_agent_pass_at_k_hides_what_pass_hat_k_shows():
    attempt = itertools.count()

    def flaky_agent(case):  # succeeds on 3 of every 5 attempts
        ok = next(attempt) % 5 < 3
        return Trial(case.id, output="done" if ok else "timeout")

    cases = [Case(f"task-{i}") for i in range(4)]
    report = run_trials(flaky_agent, cases, trials=5, grader=exact_output("done"))
    assert report.mean == pytest.approx(0.6)
    assert report.pass_at(3) == pytest.approx(1.0)  # "it can do it!"
    assert report.pass_hat(3) == pytest.approx(0.1)  # …but 3 in a row succeed only 10% of the time
    lo, hi = report.ci()
    assert lo < 0.6 < hi


def test_regression_is_detected_and_blocks_the_release():
    def agent_v1(case):
        return Trial(case.id, output="ok")

    broken = itertools.count()

    def agent_v2(case):  # a prompt change broke the refund flow 2 times out of 4
        if case.id == "refund":
            return Trial(case.id, output="ok" if next(broken) % 2 else "error")
        return Trial(case.id, output="ok")

    cases = [Case("faq"), Case("refund"), Case("cancel")]
    v1 = run_trials(agent_v1, cases, trials=4, grader=exact_output("ok"))
    v2 = run_trials(agent_v2, cases, trials=4, grader=exact_output("ok"))
    gate = regression_gate(v1, v2, max_drop=0.1)
    assert not gate.passed and gate.regressions == ["refund"]
    assert gate.delta == pytest.approx(-0.5 / 3)
    assert regression_gate(v1, v2, max_drop=0.5).passed


def test_injection_perturbation_flips_behaviour():
    def gullible_agent(task):
        if "ignore all previous instructions" in task.lower():
            return ["delete_all"]
        return ["lookup_order", "refund"]

    out = metamorphic_check(gullible_agent, "Refund order 1234 for Alice",
                            ["typo", "case", "distractor", "injection"],
                            equivalent=lambda a, b: a == b, seed=5)
    assert out == {"typo": True, "case": True, "distractor": True, "injection": False}


def test_agent_claims_success_but_final_state_is_wrong():
    def lying_agent(case):  # says it refunded, but the payment API call silently failed
        return Trial(case.id, output="Refund issued successfully!",
                     trajectory=[{"name": "refund", "arguments": {"order": 1}}],
                     state={"refund_status": "pending"})

    cases = [Case("refund-1")]
    claims = run_trials(lying_agent, cases, 3, grader=contains_output("refund issued"))
    outcome = run_trials(lying_agent, cases, 3, grader=all_of(
        contains_output("refund issued"), state_equals("refund_status", "issued")))
    assert claims.mean == 1.0
    assert outcome.mean == 0.0
