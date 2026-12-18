import itertools
import json
import math
import threading
import time
import urllib.error
import urllib.request

import pytest
from prodkit.serving import AgentServer, TokenBucket, format_sse
from prodkit.sre import SLO, Chaos, load_test, percentile, should_page
from prodkit.testing import FakeClock

pytestmark = pytest.mark.p11

KEYS = {"key-acme": "acme", "key-globex": "globex"}


def http(method, url, key=None, body=None, raw=None, timeout=5):
    """→ (status, headers, body). JSON bodies are decoded; event streams are returned as text."""
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(url, data=data, method=method)
    if key:
        req.add_header("Authorization", f"Bearer {key}")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            status, headers, text = r.status, r.headers, r.read().decode()
    except urllib.error.HTTPError as e:
        status, headers, text = e.code, e.headers, e.read().decode()
    if headers.get("Content-Type", "").startswith("application/json"):
        return status, headers, json.loads(text)
    return status, headers, text


def parse_sse(text):
    events = []
    for block in text.split("\n\n"):
        if not block.strip():
            continue
        ev = {"event": "message", "data": []}
        for line in block.split("\n"):
            name, _, value = line.partition(": ")
            if name == "data":
                ev["data"].append(value)
            elif name:
                ev[name] = value
        ev["data"] = json.loads("\n".join(ev["data"]))
        events.append(ev)
    return events


def wait_for(url, key, statuses=("succeeded", "failed"), timeout=3):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        _, _, body = http("GET", url, key)
        if body["status"] in statuses:
            return body
        time.sleep(0.01)
    raise AssertionError("run did not finish")


def echo_agent(task, emit):
    emit("step", {"n": 1, "text": f"thinking about {task}"})
    emit("step", {"n": 2})
    return task.upper()


# ---------------------------------------------------------------- building blocks
def test_token_bucket_burst_refill_and_retry_after():
    clock = FakeClock()
    b = TokenBucket(rate=2, capacity=3, clock=clock)
    assert [b.try_acquire() for _ in range(4)] == [True, True, True, False]
    assert b.retry_after() == pytest.approx(0.5)
    clock.advance(0.5)
    assert b.retry_after() == 0 and b.try_acquire() and not b.try_acquire()
    clock.advance(100)                                  # never more than capacity
    assert [b.try_acquire() for _ in range(4)] == [True, True, True, False]
    assert b.retry_after(4) == math.inf


def test_format_sse_follows_the_whatwg_format():
    assert format_sse("hello") == "data: hello\n\n"
    assert format_sse("line1\nline2", event="step", id=3) == \
        "event: step\nid: 3\ndata: line1\ndata: line2\n\n"
    assert format_sse({"a": 1}) == 'data: {"a": 1}\n\n'
    with pytest.raises(ValueError):
        format_sse("x", event="step\ndata: injected")


def test_slo_error_budget_and_burn_rate():
    slo = SLO(0.999)
    assert slo.error_budget(1_000_000) == pytest.approx(1000)
    assert slo.budget_remaining(good=999_500, total=1_000_000) == pytest.approx(0.5)
    assert slo.budget_remaining(good=998_000, total=1_000_000) == pytest.approx(-1.0)
    assert slo.burn_rate(good=999, total=1000) == pytest.approx(1.0)
    assert slo.burn_rate(good=9856, total=10_000) == pytest.approx(14.4)
    assert slo.burn_rate(0, 0) == 0 and slo.budget_remaining(0, 0) == 1
    with pytest.raises(ValueError):
        SLO(1.0)


def test_percentile_is_nearest_rank():
    v = [15, 20, 35, 40, 50]
    assert percentile(v, 30) == 20 and percentile(v, 40) == 20
    assert percentile(v, 50) == 35 and percentile(v, 100) == 50 and percentile(v, 0) == 15
    with pytest.raises(ValueError):
        percentile([], 50)


# ---------------------------------------------------------------- the server
def test_run_lifecycle_status_and_event_stream():
    with AgentServer(echo_agent, KEYS) as srv:
        assert http("GET", srv.url + "/healthz")[0] == 200
        assert http("GET", srv.url + "/readyz")[0] == 200
        status, headers, body = http("POST", srv.url + "/v1/runs", "key-acme", {"task": "plan trip"})
        assert status == 202 and body["status"] == "queued"
        run_url = f"{srv.url}/v1/runs/{body['run_id']}"
        final = wait_for(run_url, "key-acme")
        assert final == {"run_id": body["run_id"], "status": "succeeded",
                         "output": "PLAN TRIP", "error": None}
        status, headers, text = http("GET", run_url + "/events", "key-acme")
        assert status == 200 and headers["Content-Type"].startswith("text/event-stream")
        events = parse_sse(text)
        assert [e["event"] for e in events] == ["step", "step", "end"]
        assert events[0]["data"] == {"n": 1, "text": "thinking about plan trip"}
        assert [e.get("id") for e in events[:2]] == ["0", "1"]
        assert events[-1]["data"] == {"status": "succeeded"}


def test_events_stream_live_while_the_run_is_in_progress():
    gate = threading.Event()

    def slow_agent(task, emit):
        emit("step", {"n": 1})
        gate.wait(2)
        emit("step", {"n": 2})
        return "done"

    with AgentServer(slow_agent, KEYS) as srv:
        _, _, body = http("POST", srv.url + "/v1/runs", "key-acme", {"task": "t"})
        threading.Timer(0.05, gate.set).start()      # finish while the client is streaming
        _, _, text = http("GET", f"{srv.url}/v1/runs/{body['run_id']}/events", "key-acme")
        assert [e["data"] for e in parse_sse(text)] == [{"n": 1}, {"n": 2}, {"status": "succeeded"}]


def test_auth_is_required_and_bad_json_is_400():
    with AgentServer(echo_agent, KEYS) as srv:
        status, headers, _ = http("POST", srv.url + "/v1/runs", None, {"task": "x"})
        assert status == 401 and headers["WWW-Authenticate"].startswith("Bearer")
        assert http("POST", srv.url + "/v1/runs", "key-wrong", {"task": "x"})[0] == 401
        assert http("POST", srv.url + "/v1/runs", "key-acme", raw=b"{nope")[0] == 400
        assert http("POST", srv.url + "/v1/runs", "key-acme", {"prompt": "x"})[0] == 400
        assert http("GET", srv.url + "/v1/runs/does-not-exist", "key-acme")[0] == 404


# --------------------------------------------------------------- failure simulation
def test_other_tenants_runs_are_404_not_403():
    with AgentServer(echo_agent, KEYS) as srv:
        _, _, body = http("POST", srv.url + "/v1/runs", "key-acme", {"task": "secret plan"})
        run_url = f"{srv.url}/v1/runs/{body['run_id']}"
        wait_for(run_url, "key-acme")
        for path in ("", "/events"):
            status, _, resp = http("GET", run_url + path, "key-globex")
            assert status == 404 and "secret" not in json.dumps(resp).lower()


def test_rate_limit_burst_gets_429_with_retry_after_per_tenant():
    clock = FakeClock()
    with AgentServer(echo_agent, KEYS, rate=0.5, burst=3, clock=clock) as srv:
        codes = [http("POST", srv.url + "/v1/runs", "key-acme", {"task": "x"})[0] for _ in range(4)]
        assert codes == [202, 202, 202, 429]
        status, headers, _ = http("POST", srv.url + "/v1/runs", "key-acme", {"task": "x"})
        assert status == 429 and int(headers["Retry-After"]) == 2     # 1 token at 0.5/s
        assert http("POST", srv.url + "/v1/runs", "key-globex", {"task": "x"})[0] == 202  # own bucket
        clock.advance(2)
        assert http("POST", srv.url + "/v1/runs", "key-acme", {"task": "x"})[0] == 202


def test_agent_exception_marks_run_failed_and_ends_stream():
    def broken(task, emit):
        emit("step", {"n": 1})
        raise RuntimeError("tool backend unavailable")

    with AgentServer(broken, KEYS) as srv:
        _, _, body = http("POST", srv.url + "/v1/runs", "key-acme", {"task": "x"})
        run_url = f"{srv.url}/v1/runs/{body['run_id']}"
        final = wait_for(run_url, "key-acme")
        assert final["status"] == "failed" and final["output"] is None
        assert final["error"] == "RuntimeError: tool backend unavailable"
        events = parse_sse(http("GET", run_url + "/events", "key-acme")[2])
        assert events[-1] == {"event": "end", "data": {"status": "failed"}}
        assert http("GET", srv.url + "/healthz")[0] == 200            # the server survived


def test_drain_finishes_in_flight_runs_and_refuses_new_ones():
    started, release = threading.Event(), threading.Event()

    def slow(task, emit):
        started.set()
        release.wait(2)
        return "finished"

    srv = AgentServer(slow, KEYS)
    url = srv.start()
    _, _, body = http("POST", url + "/v1/runs", "key-acme", {"task": "long"})
    assert started.wait(2)
    result = {}
    stopper = threading.Thread(target=lambda: result.update(drained=srv.stop(drain_timeout=3)))
    stopper.start()
    deadline = time.monotonic() + 2
    while http("GET", url + "/readyz")[0] != 503 and time.monotonic() < deadline:
        time.sleep(0.005)
    assert http("GET", url + "/readyz")[0] == 503                  # load balancer stops routing
    assert http("POST", url + "/v1/runs", "key-acme", {"task": "new"})[0] == 503
    assert http("GET", f"{url}/v1/runs/{body['run_id']}", "key-acme")[2]["status"] == "running"
    release.set()
    stopper.join(5)
    assert result == {"drained": True} and srv.runs[body["run_id"]].status == "succeeded"


def test_chaos_load_test_measures_error_rate_and_latency():
    seq = itertools.cycle([0.05, 0.5, 0.9, 0.3])   # deterministic "random": 1 in 4 is < 0.1
    sleeps = []
    flaky = Chaos(lambda: "ok", failure_rate=0.1, rng=lambda: next(seq), latency=0.002,
                  sleep=lambda s: (sleeps.append(s), time.sleep(s)))
    report = load_test(flaky, requests=40, concurrency=4)
    assert report.requests == 40 and report.errors == 10 == flaky.injected
    assert report.error_rate == pytest.approx(0.25) and flaky.calls == 40
    assert report.p50 >= 0.002 and report.p50 <= report.p95 <= report.p99
    assert report.throughput > 0 and len(sleeps) == 40
    with pytest.raises(ConnectionError):
        Chaos(lambda: "ok", failure_rate=1.0)()


def test_fast_burn_pages_but_a_brief_blip_does_not():
    slo = SLO(0.999)
    long_burn = slo.burn_rate(good=9_800, total=10_000)    # 1 h window: 2 % errors = 20x
    short_burn = slo.burn_rate(good=970, total=1_000)      # 5 min window: still burning
    assert should_page(long_burn, short_burn)
    recovered = slo.burn_rate(good=1_000, total=1_000)     # fixed: short window is clean
    assert not should_page(long_burn, recovered)           # alert resets quickly
    blip = slo.burn_rate(good=9_990, total=10_000)         # 1 h window: barely 1x
    assert not should_page(blip, 50.0)                     # a 5-minute spike alone doesn't page
