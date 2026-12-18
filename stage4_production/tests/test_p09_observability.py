import asyncio
import io
import itertools
import json
import threading

import pytest
from prodkit.agentops import AgentVersion, Rollout, ShadowRunner, canary_bucket
from prodkit.observability import (
    GEN_AI_INPUT_TOKENS,
    GEN_AI_OPERATION,
    GEN_AI_OUTPUT_TOKENS,
    GEN_AI_TOOL_NAME,
    JsonLogger,
    Metrics,
    Tracer,
    summarize_trace,
)
from prodkit.testing import FakeClock

pytestmark = pytest.mark.p9

HEX = set("0123456789abcdef")


def counter_ids():
    n = itertools.count(1)
    return lambda k: format(next(n), "x").rjust(k, "0")


def by_name(tracer):
    return {s.name: s for s in tracer.finished}


# ---------------------------------------------------------------- tracing
def test_nested_spans_share_trace_and_link_parents():
    clock = FakeClock()
    t = Tracer(clock=clock)
    with t.span("agent", **{GEN_AI_OPERATION: "invoke_agent"}) as root:
        clock.advance(1)
        with t.span("chat") as chat:
            clock.advance(2)
        with t.span("tool", **{GEN_AI_TOOL_NAME: "search"}):
            pass
    assert [s.name for s in t.finished] == ["chat", "tool", "agent"]  # appended when they end
    s = by_name(t)
    assert root.parent_id is None and len(root.trace_id) == 32 and set(root.trace_id) <= HEX
    assert len(root.span_id) == 16 and set(root.span_id) <= HEX
    assert s["chat"].parent_id == root.span_id == s["tool"].parent_id
    assert {x.trace_id for x in t.finished} == {root.trace_id}
    assert chat.duration == 2 and root.end - root.start == 3
    assert s["tool"].attributes[GEN_AI_TOOL_NAME] == "search"


def test_sibling_root_spans_get_new_traces():
    t = Tracer()
    with t.span("a"):
        pass
    with t.span("b"):
        pass
    a, b = t.finished
    assert a.trace_id != b.trace_id and b.parent_id is None


def test_inject_and_extract_round_trip_continues_remote_trace():
    client, server = Tracer(ids=counter_ids()), Tracer()
    headers = {}
    assert client.inject(headers) == {}            # nothing to propagate outside a span
    with client.span("call-remote-agent") as caller:
        client.inject(headers)
    assert headers["traceparent"] == f"00-{caller.trace_id}-{caller.span_id}-01"
    ctx = server.extract({"TraceParent": headers["traceparent"]})   # header names are case-insensitive
    assert ctx == (caller.trace_id, caller.span_id)
    with server.span("handle", parent=ctx) as handled, server.span("inner") as inner:
        pass
    assert handled.trace_id == caller.trace_id and handled.parent_id == caller.span_id
    assert inner.parent_id == handled.span_id


def test_context_propagates_into_asyncio_tasks():
    t = Tracer()

    async def tool(name):
        with t.span(name):
            await asyncio.sleep(0)

    async def main():
        with t.span("agent") as root:
            await asyncio.gather(tool("t1"), tool("t2"), tool("t3"))
        return root

    root = asyncio.run(main())
    s = by_name(t)
    assert all(s[n].parent_id == root.span_id for n in ("t1", "t2", "t3"))


def test_spans_in_concurrent_threads_do_not_cross():
    t = Tracer()
    barrier = threading.Barrier(2)
    roots = {}

    errors = []

    def worker(name):
        try:
            with t.span(name) as r:
                roots[name] = r
                barrier.wait(timeout=2)          # both roots are open at the same time
                with t.span(name + "-child"):
                    barrier.wait(timeout=2)
        except BaseException as e:  # noqa: BLE001  (surface worker-thread errors in the test)
            errors.append(e)
            barrier.abort()

    threads = [threading.Thread(target=worker, args=(n,)) for n in ("w1", "w2")]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    if errors:
        raise errors[0]
    s = by_name(t)
    assert s["w1-child"].parent_id == roots["w1"].span_id
    assert s["w2-child"].parent_id == roots["w2"].span_id
    assert roots["w1"].trace_id != roots["w2"].trace_id


def test_json_logger_adds_trace_ids_inside_spans():
    buf, t = io.StringIO(), Tracer()
    log = JsonLogger(buf)
    log.log("info", "starting", run_id="r1")
    with t.span("agent") as sp:
        log.log("warning", "slow tool", tool="search", ms=812)
    lines = [json.loads(x) for x in buf.getvalue().splitlines()]
    assert len(lines) == 2
    assert lines[0]["msg"] == "starting" and lines[0]["run_id"] == "r1" and "trace_id" not in lines[0]
    assert lines[1]["level"] == "warning" and lines[1]["ms"] == 812
    assert lines[1]["trace_id"] == sp.trace_id and lines[1]["span_id"] == sp.span_id


def test_metrics_counters_and_nearest_rank_percentiles():
    m = Metrics()
    m.inc("tool_calls", tool="search")
    m.inc("tool_calls", 2, tool="search")
    m.inc("tool_calls", tool="fetch")
    assert m.count("tool_calls", tool="search") == 3
    assert m.count("tool_calls", tool="fetch") == 1
    assert m.count("tool_calls") == 0                      # labels match exactly
    for v in range(1, 101):                                # 1..100 ms
        m.observe("latency_ms", v, model="small")
    assert m.percentile("latency_ms", 50, model="small") == 50
    assert m.percentile("latency_ms", 95, model="small") == 95
    assert m.percentile("latency_ms", 100, model="small") == 100
    m.observe("x", 7)
    assert m.percentile("x", 99) == 7 and m.count("x") == 1
    with pytest.raises(ValueError):
        m.percentile("never_observed", 50)


def test_summarize_trace_rolls_up_tokens_tools_and_depth():
    clock = FakeClock(0)
    t = Tracer(clock=clock)
    with t.span("agent", **{GEN_AI_OPERATION: "invoke_agent"}):
        for i in range(2):
            with t.span("chat", **{GEN_AI_OPERATION: "chat"}) as c:
                c.set_attribute(GEN_AI_INPUT_TOKENS, 100)
                c.set_attribute(GEN_AI_OUTPUT_TOKENS, 20)
                clock.advance(1)
            with t.span("tool", **{GEN_AI_OPERATION: "execute_tool"}), t.span("http"):
                clock.advance(0.5)
    s = summarize_trace(t.finished)
    assert s["input_tokens"] == 200 and s["output_tokens"] == 40
    assert s["model_calls"] == 2 and s["tool_calls"] == 2 and s["tool_errors"] == 0
    assert s["max_depth"] == 3 and s["duration"] == pytest.approx(3.0) and s["spans"] == 7
    assert summarize_trace([])["spans"] == 0


# ---------------------------------------------------------------- AgentOps
def test_agent_version_id_is_deterministic_and_sensitive():
    v = AgentVersion("You are helpful.", "m-small", {"search": "Search the web"}, {"temperature": 0})
    same = AgentVersion("You are helpful.", "m-small", {"search": "Search the web"}, {"temperature": 0})
    assert v.id == same.id and isinstance(v.id, str) and 8 <= len(v.id) <= 64
    reordered = AgentVersion("p", "m", {"a": "1", "b": "2"}, {"x": 1, "y": 2})
    assert reordered.id == AgentVersion("p", "m", {"b": "2", "a": "1"}, {"y": 2, "x": 1}).id
    changes = [AgentVersion("You are helpful!", "m-small", {"search": "Search the web"}, {"temperature": 0}),
               AgentVersion("You are helpful.", "m-large", {"search": "Search the web"}, {"temperature": 0}),
               AgentVersion("You are helpful.", "m-small", {"search": "Search the web."}, {"temperature": 0}),
               AgentVersion("You are helpful.", "m-small", {"search": "Search the web"}, {"temperature": 1})]
    assert len({v.id, *(c.id for c in changes)}) == 5


def test_canary_bucket_is_sticky_monotonic_and_roughly_sized():
    users = [f"user-{i}" for i in range(4000)]
    at5 = {u for u in users if canary_bucket(u, 5)}
    at25 = {u for u in users if canary_bucket(u, 25)}
    assert at5 == {u for u in users if canary_bucket(u, 5)}          # sticky
    assert at5 <= at25                                               # monotonic
    assert 120 <= len(at5) <= 280 and 850 <= len(at25) <= 1150
    assert not any(canary_bucket(u, 0) for u in users[:50])
    assert all(canary_bucket(u, 100) for u in users[:50])
    other = {u for u in users if canary_bucket(u, 5, salt="exp-2")}
    assert other != at5                                              # salt reshuffles


def test_shadow_runner_returns_primary_and_records_diff():
    sr = ShadowRunner(primary=str.upper, shadow=lambda x: x.upper() + "!",
                      compare=lambda a, b: a == b)
    assert sr.run("hi") == "HI"
    rec = sr.records[0]
    assert rec.input == "hi" and rec.primary == "HI" and rec.shadow == "HI!"
    assert rec.diff is False and rec.error is None


def test_rollout_advances_holds_and_completes():
    verdicts = iter(["ok", "insufficient_data", "ok", "ok", "ok"])
    r = Rollout(guard=lambda m: next(verdicts))
    assert r.percent == 1 and r.status == "in_progress"
    assert r.evaluate({}) == "advance" and r.percent == 5
    assert r.evaluate({}) == "hold" and r.percent == 5
    assert r.evaluate({}) == "advance" and r.percent == 25
    assert r.evaluate({}) == "advance" and r.percent == 100
    assert r.evaluate({}) == "hold" and r.status == "complete" and r.percent == 100
    assert [d for _, d in r.history] == ["advance", "hold", "advance", "advance", "hold"]


# --------------------------------------------------------------- failure simulation
def test_exception_in_span_marks_error_and_reraises():
    t = Tracer()
    tool_attrs = {GEN_AI_OPERATION: "execute_tool"}
    with pytest.raises(TimeoutError), t.span("agent"), t.span("tool", **tool_attrs):
        raise TimeoutError("tool took too long")
    tool, agent = t.finished
    assert tool.status == "error" and agent.status == "error"
    ev = tool.events[0]
    assert ev["name"] == "exception"
    assert ev["attributes"]["exception.type"] == "TimeoutError"
    assert ev["attributes"]["exception.message"] == "tool took too long"
    assert summarize_trace(t.finished)["tool_errors"] == 1
    with t.span("after"):            # the current span was restored: a fresh root
        pass
    assert t.finished[-1].parent_id is None


@pytest.mark.parametrize("bad", [
    "garbage",
    "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7",            # missing flags
    "00-4BF92F3577B34DA6A3CE929D0E0E4736-00f067aa0ba902b7-01",         # uppercase
    "00-00000000000000000000000000000000-00f067aa0ba902b7-01",         # zero trace id
    "00-4bf92f3577b34da6a3ce929d0e0e4736-0000000000000000-01",         # zero parent id
    "ff-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01",         # forbidden version
    "00-4bf92f3577b34da6a3ce929d0e0e473-00f067aa0ba902b7-01",          # short trace id
])
def test_broken_traceparent_is_ignored_and_starts_new_trace(bad):
    t = Tracer()
    assert t.extract({"traceparent": bad}) is None
    assert t.extract({}) is None
    with t.span("handle", parent=t.extract({"traceparent": bad})) as sp:
        pass
    assert sp.parent_id is None and len(sp.trace_id) == 32


def test_secrets_are_redacted_at_any_depth():
    buf = io.StringIO()
    log = JsonLogger(buf, redact_keys=("api_key", "password", "authorization"))
    log.log("info", "calling provider", api_key="sk-live-123",
            request={"headers": {"Authorization": "Bearer abc"}, "body": {"q": "hi"}},
            users=[{"name": "a", "password": "hunter2"}])
    out = buf.getvalue()
    for secret in ("sk-live-123", "Bearer abc", "hunter2"):
        assert secret not in out
    rec = json.loads(out)
    assert rec["api_key"] == "[REDACTED]"
    assert rec["request"]["headers"]["Authorization"] == "[REDACTED]"
    assert rec["request"]["body"] == {"q": "hi"} and rec["users"][0]["name"] == "a"


def test_shadow_crash_is_recorded_never_raised_but_primary_errors_propagate():
    def broken(x):
        raise RuntimeError("candidate exploded")

    sr = ShadowRunner(primary=lambda x: x * 2, shadow=broken, compare=lambda a, b: a == b)
    assert sr.run(21) == 42
    assert sr.records[0].error and "candidate exploded" in sr.records[0].error
    assert sr.records[0].shadow is None
    calls = []
    sr2 = ShadowRunner(primary=lambda x: 1 / 0, shadow=lambda x: calls.append(x),
                       compare=lambda a, b: None)
    with pytest.raises(ZeroDivisionError):
        sr2.run(1)
    assert sr2.records == [] and calls == []


def test_canary_breach_rolls_back_to_zero_and_stays_there():
    verdicts = iter(["ok", "breach"])
    seen = []

    def guard(metrics):
        seen.append(metrics)
        return next(verdicts)

    r = Rollout(stages=(1, 10, 100), guard=guard)
    assert r.evaluate({"error_rate": 0.01}) == "advance" and r.percent == 10
    assert r.evaluate({"error_rate": 0.20}) == "rollback"
    assert r.percent == 0 and r.status == "rolled_back"
    assert r.evaluate({"error_rate": 0.0}) == "rollback" and len(seen) == 2   # guard not consulted
    assert r.history[-2:] == [(10, "rollback"), (0, "rollback")]
    with pytest.raises(ValueError):
        Rollout(guard=lambda m: "maybe").evaluate({})
