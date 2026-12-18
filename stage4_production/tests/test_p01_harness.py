import pytest
from prodkit.harness import (
    HaltRun,
    Harness,
    Middleware,
    RunOutcome,
    StepTimer,
    TokenBudget,
    ToolPolicy,
)
from prodkit.testing import (
    CrashAfter,
    FakeClock,
    Flaky,
    ScriptedModel,
    SimulatedCrash,
    TransientError,
    tool_call,
)

pytestmark = pytest.mark.p1


def add(a: int, b: int) -> int:
    """Add two integers."""
    return a + b


class Recorder(Middleware):
    """Logs every hook into a shared list so tests can see the onion order."""

    def __init__(self, name, log):
        self.name, self.log = name, log

    def before_run(self, ctx):
        self.log.append(f"before:{self.name}")

    def wrap_model(self, ctx, request, call_next):
        self.log.append(f"model>{self.name}")
        reply = call_next(request)
        self.log.append(f"model<{self.name}")
        return reply

    def wrap_tool(self, ctx, call, call_next):
        self.log.append(f"tool>{self.name}")
        out = call_next(call)
        self.log.append(f"tool<{self.name}")
        return out

    def after_run(self, ctx, outcome):
        self.log.append(f"after:{self.name}")


# ---------------------------------------------------------------- lifecycle
def test_final_answer_in_one_step():
    model = ScriptedModel(["hello"])
    out = Harness(model, system="be brief").run("hi")
    assert isinstance(out, RunOutcome)
    assert (out.status, out.output, out.steps, out.error) == ("done", "hello", 1, None)
    assert out.usage == {"input_tokens": 10, "output_tokens": 5}
    assert [m["role"] for m in model.calls[0]["messages"]] == ["system", "user"]


def test_tool_loop_feeds_observation_back():
    model = ScriptedModel([tool_call("add", "c1", a=2, b=3), "5"])
    out = Harness(model, tools={"add": add}).run("2+3?")
    assert out.status == "done" and out.output == "5" and out.steps == 2
    tool_msg = model.calls[1]["messages"][-1]
    assert tool_msg == {"role": "tool", "tool_call_id": "c1", "name": "add", "content": "5"}
    assert out.usage == {"input_tokens": 20, "output_tokens": 10}
    assert model.calls[0]["tools"][0]["name"] == "add"


def test_event_order_and_on_event():
    seen = []

    class Spy(Middleware):
        def on_event(self, ctx, event):
            seen.append(event["type"])

    model = ScriptedModel([tool_call("add", a=1, b=1), "2"])
    out = Harness(model, tools={"add": add}, middleware=[Spy()]).run("1+1")
    types = [e["type"] for e in out.events]
    assert types == ["run_start", "model_request", "model_reply", "tool_start", "tool_end",
                     "model_request", "model_reply", "run_end"]
    assert seen == types
    tool_end = out.events[4]
    assert tool_end["output"] == "2" and tool_end["is_error"] is False
    assert out.events[-1]["status"] == "done"


def test_onion_order_first_middleware_is_outermost():
    log = []
    model = ScriptedModel([tool_call("add", a=1, b=2), "3"])
    Harness(model, tools={"add": add},
            middleware=[Recorder("A", log), Recorder("B", log)]).run("x")
    assert log[:2] == ["before:A", "before:B"]
    assert log[2:6] == ["model>A", "model>B", "model<B", "model<A"]
    assert log[6:10] == ["tool>A", "tool>B", "tool<B", "tool<A"]
    assert log[-2:] == ["after:B", "after:A"]


# ---------------------------------------------------------------- middleware powers
def test_wrap_tool_can_deny_without_running_the_tool():
    ran = []

    class Deny(Middleware):
        def wrap_tool(self, ctx, call, call_next):
            return "error: nope"

    model = ScriptedModel([tool_call("add", a=1, b=2), "ok"])
    out = Harness(model, tools={"add": lambda a, b: ran.append(1)}, middleware=[Deny()]).run("x")
    assert ran == [] and out.status == "done"
    assert model.calls[1]["messages"][-1]["content"] == "error: nope"
    assert out.events[4]["is_error"] is True


def test_wrap_tool_can_rewrite_arguments():
    class Clamp(Middleware):
        def wrap_tool(self, ctx, call, call_next):
            args = {k: min(v, 10) for k, v in call["arguments"].items()}
            return call_next({**call, "arguments": args})

    model = ScriptedModel([tool_call("add", a=100, b=5), "done"])
    Harness(model, tools={"add": add}, middleware=[Clamp()]).run("x")
    assert model.calls[1]["messages"][-1]["content"] == "15"


def test_wrap_model_can_filter_tools_and_short_circuit():
    class HideAdd(Middleware):
        def wrap_model(self, ctx, request, call_next):
            tools = [t for t in request["tools"] if t["name"] != "add"]
            return call_next({**request, "tools": tools})

    model = ScriptedModel(["ok"])
    Harness(model, tools={"add": add, "mul": lambda a, b: a * b},
            middleware=[HideAdd()]).run("x")
    assert [t["name"] for t in model.calls[0]["tools"]] == ["mul"]

    class Cache(Middleware):
        def wrap_model(self, ctx, request, call_next):
            return {"content": "cached", "tool_calls": [], "usage": {}}

    never = ScriptedModel([])
    out = Harness(never, middleware=[Cache()]).run("x")
    assert out.output == "cached" and never.calls == []
    assert out.usage == {"input_tokens": 0, "output_tokens": 0}   # cache hits cost nothing


# ---------------------------------------------------------------- built-in middleware
def test_tool_policy_deny_and_allow_list():
    model = ScriptedModel([{"tool_calls": [{"name": "add", "arguments": {"a": 1, "b": 1}},
                                           {"name": "rm", "arguments": {}}]}, "ok"])
    ran = []
    tools = {"add": add, "rm": lambda: ran.append("rm")}
    Harness(model, tools=tools, middleware=[ToolPolicy(deny={"rm"})]).run("x")
    obs = [m["content"] for m in model.calls[1]["messages"] if m["role"] == "tool"]
    assert obs == ["2", "error: denied by policy"] and ran == []

    model = ScriptedModel([tool_call("rm"), "ok"])
    Harness(model, tools=tools, middleware=[ToolPolicy(allow={"add"})]).run("x")
    assert model.calls[1]["messages"][-1]["content"] == "error: denied by policy" and ran == []


def test_tool_policy_ask_uses_approver_and_fails_closed():
    asked = []

    def approver(call):
        asked.append(call["arguments"]["to"])
        return call["arguments"]["to"].endswith("@corp.example")

    send = lambda to: f"sent to {to}"
    model = ScriptedModel([tool_call("send", to="a@corp.example"), tool_call("send", to="x@evil.example"),
                           "ok"])
    Harness(model, tools={"send": send},
            middleware=[ToolPolicy(ask={"send"}, approver=approver)]).run("x")
    obs = [m["content"] for m in model.calls[2]["messages"] if m["role"] == "tool"]
    assert obs == ["sent to a@corp.example", "error: denied by policy"]
    assert asked == ["a@corp.example", "x@evil.example"]

    model = ScriptedModel([tool_call("send", to="a@corp.example"), "ok"])
    Harness(model, tools={"send": send}, middleware=[ToolPolicy(ask={"send"})]).run("x")
    assert model.calls[1]["messages"][-1]["content"] == "error: denied by policy"


def test_token_budget_halts():
    model = ScriptedModel([tool_call("add", a=1, b=1)] * 5)   # 15 tokens per call
    out = Harness(model, tools={"add": add}, middleware=[TokenBudget(40)]).run("loop")
    assert out.status == "halted" and out.steps == 3
    assert "budget" in out.error and out.output is None
    assert out.usage == {"input_tokens": 30, "output_tokens": 15}
    assert out.events[-1] == {"type": "run_end", "status": "halted", "steps": 3}


def test_step_timer_records_latency_with_fake_clock():
    clock = FakeClock()
    inner = ScriptedModel([tool_call("add", a=1, b=1), "2"])

    def slow_model(messages, tools=None):
        clock.advance(0.25 if len(inner.calls) == 0 else 1.5)
        return inner(messages, tools)

    seen = {}

    class Peek(Middleware):
        def after_run(self, ctx, outcome):
            seen.update(ctx.state)

    Harness(slow_model, tools={"add": add}, middleware=[Peek(), StepTimer(clock)]).run("x")
    assert seen["model_latency"] == [0.25, 1.5]


def test_max_steps():
    model = ScriptedModel([tool_call("add", a=1, b=1)] * 3)
    out = Harness(model, tools={"add": add}, max_steps=3).run("loop")
    assert (out.status, out.steps, out.output, out.error) == ("max_steps", 3, None, None)


# --------------------------------------------------------------- failure simulation
def test_flaky_tool_error_is_an_observation_and_the_run_continues():
    flaky = Flaky(add, failures=1, exc=TransientError("upstream 503"))
    model = ScriptedModel([tool_call("add", a=1, b=2), tool_call("add", a=1, b=2), "3"])
    out = Harness(model, tools={"add": flaky}).run("x")
    assert out.status == "done" and flaky.calls == 2
    assert model.calls[1]["messages"][-1]["content"] == "error: TransientError: upstream 503"
    assert model.calls[2]["messages"][-1]["content"] == "3"
    unknown = ScriptedModel([tool_call("nope"), "ok"])
    Harness(unknown).run("x")
    assert unknown.calls[1]["messages"][-1]["content"].startswith("error: unknown tool")


def test_model_failure_is_error_status_and_after_run_still_runs():
    outcomes = []

    class Last(Middleware):
        def after_run(self, ctx, outcome):
            outcomes.append(outcome.status)

    out = Harness(ScriptedModel([TransientError("429 rate limited")]), middleware=[Last()]).run("x")
    assert out.status == "error" and out.output is None
    assert out.error.startswith("TransientError") and "429" in out.error
    assert outcomes == ["error"]


def test_simulated_crash_propagates_and_skips_after_run():
    crash = CrashAfter(1)
    after = []

    class Last(Middleware):
        def after_run(self, ctx, outcome):
            after.append(outcome)

    def tool():
        crash.tick()

    model = ScriptedModel([tool_call("work"), "unreachable"])
    with pytest.raises(SimulatedCrash):
        Harness(model, tools={"work": tool}, middleware=[Last()]).run("x")
    assert after == []


def test_halt_from_middleware_or_tool_is_a_clean_stop():
    class KillSwitch(Middleware):
        def before_run(self, ctx):
            raise HaltRun("kill switch engaged")

    model = ScriptedModel(["never"])
    out = Harness(model, middleware=[KillSwitch()]).run("x")
    assert (out.status, out.error, out.steps) == ("halted", "kill switch engaged", 0)
    assert model.calls == []

    def tripwire():
        raise HaltRun("tripwire")

    out = Harness(ScriptedModel([tool_call("t"), "never"]), tools={"t": tripwire}).run("x")
    assert (out.status, out.error) == ("halted", "tripwire")
