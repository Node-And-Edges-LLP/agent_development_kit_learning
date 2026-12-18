import pytest
from prodkit.durable import (
    ConcurrencyError,
    EventStore,
    NonDeterminismError,
    StepError,
    StoredEvent,
    Workflows,
    fold,
    upgrade,
)
from prodkit.testing import CrashAfter, FakeClock, SimulatedCrash

pytestmark = pytest.mark.p4


def ev(type_, **data):
    return {"type": type_, "data": data}


# ---------------------------------------------------------------- EventStore
def test_append_read_version():
    clock = FakeClock(50.0)
    s = EventStore(clock=clock)
    assert s.version("cart-1") == 0 and s.read("cart-1") == []
    assert s.append("cart-1", [ev("added", sku="A"), ev("added", sku="B")], expected_version=0) == 2
    clock.advance(1)
    assert s.append("cart-1", [ev("removed", sku="A")], expected_version=2) == 3
    events = s.read("cart-1")
    assert [e.version for e in events] == [1, 2, 3]
    assert events[0] == StoredEvent("cart-1", 1, "added", {"sku": "A"}, 50.0)
    assert events[2].at == 51.0
    assert [e.version for e in s.read("cart-1", after_version=1)] == [2, 3]
    assert s.version("cart-1") == 3 and s.version("other") == 0


def test_optimistic_concurrency_conflict_writes_nothing():
    s = EventStore()
    s.append("acct", [ev("opened")], expected_version=0)
    with pytest.raises(ConcurrencyError):
        s.append("acct", [ev("deposited", amount=5), ev("deposited", amount=6)], expected_version=0)
    assert s.version("acct") == 1 and len(s.read("acct")) == 1


def test_store_persists_across_instances(tmp_path):
    path = str(tmp_path / "events.db")
    EventStore(path).append("s", [ev("a", n=1)], expected_version=0)
    again = EventStore(path)                       # e.g. a new process
    assert [e.data for e in again.read("s")] == [{"n": 1}]
    assert again.append("s", [ev("b")], expected_version=1) == 2


def test_fold_rebuilds_state():
    s = EventStore()
    s.append("cart", [ev("added", sku="A"), ev("added", sku="B"), ev("removed", sku="A")], 0)

    def reducer(state, e):
        if e.type == "added":
            return state | {e.data["sku"]}
        return state - {e.data["sku"]}

    assert fold(s.read("cart"), reducer, frozenset()) == {"B"}
    assert fold([], reducer, frozenset()) == frozenset()


def test_upgrade_applies_migrations_in_order():
    v1 = {"schema_version": 1, "name": "Ada Lovelace"}
    migrations = {
        1: lambda d: {"first": d["name"].split()[0], "last": d["name"].split()[1]},
        2: lambda d: {**d, "tags": []},
    }
    v3 = upgrade(v1, migrations, target=3)
    assert v3 == {"schema_version": 3, "first": "Ada", "last": "Lovelace", "tags": []}
    assert v1 == {"schema_version": 1, "name": "Ada Lovelace"}          # input not mutated
    assert upgrade(v3, migrations, target=3) == v3
    assert upgrade({"name": "Alan Turing"}, migrations, 2)["schema_version"] == 2  # missing → 1
    with pytest.raises(ValueError):
        upgrade(v1, {1: migrations[1]}, target=3)                       # no 2 → 3 migration


# ---------------------------------------------------------------- durable workflows
def make_order_workflow(calls, crash=None):
    def reserve(order):
        calls["reserve"] += 1
        return {"hold": f"H-{order}"}

    def charge(order):
        calls["charge"] += 1
        if crash:
            crash.tick()
        return {"receipt": f"R-{order}"}

    def ship(hold):
        calls["ship"] += 1
        return "shipped"

    def workflow(ctx, order):
        hold = ctx.step("reserve", reserve, order)
        receipt = ctx.step("charge", charge, order)
        status = ctx.step("ship", ship, hold["hold"])
        return {"receipt": receipt["receipt"], "status": status}

    return workflow


def counters():
    return {"reserve": 0, "charge": 0, "ship": 0}


def test_workflow_completes_and_rerun_is_a_noop():
    calls = counters()
    wf = Workflows(EventStore())
    r = wf.run("order-1", make_order_workflow(calls), "o1")
    assert r.status == "completed" and r.result == {"receipt": "R-o1", "status": "shipped"}
    again = wf.run("order-1", make_order_workflow(calls), "o1")
    assert again.status == "completed" and again.result == r.result
    assert calls == {"reserve": 1, "charge": 1, "ship": 1}


def test_step_results_round_trip_through_json():
    wf = Workflows(EventStore())
    seen = []

    def workflow(ctx):
        v = ctx.step("pair", lambda: (1, 2))
        seen.append(v)
        return v

    r = wf.run("j", workflow)
    assert seen == [[1, 2]] and r.result == [1, 2]       # live value == replayed value


def test_wait_for_approval_suspends_and_resumes():
    calls = {"draft": 0, "publish": 0}

    def draft():
        calls["draft"] += 1
        return "draft v1"

    def publish(text):
        calls["publish"] += 1
        return f"published: {text}"

    def workflow(ctx):
        text = ctx.step("draft", draft)
        decision = ctx.wait_for("approval")
        if not decision["approved"]:
            return "rejected"
        return ctx.step("publish", publish, text)

    wf = Workflows(EventStore())
    r = wf.run("post-1", workflow)
    assert r.status == "suspended" and r.waiting_for == "approval" and r.result is None
    assert wf.run("post-1", workflow).status == "suspended"             # still no signal
    wf.signal("post-1", "approval", {"approved": True, "by": "alice"})
    r = wf.run("post-1", workflow)
    assert r.status == "completed" and r.result == "published: draft v1"
    assert calls == {"draft": 1, "publish": 1}


def test_now_is_journaled():
    clock = FakeClock(100.0)
    wf = Workflows(EventStore(), clock=clock)
    seen = []

    def workflow(ctx):
        seen.append(ctx.now())
        ctx.wait_for("go")
        return ctx.now()

    wf.run("t", workflow)
    clock.advance(3600)
    wf.signal("t", "go")
    r = wf.run("t", workflow)
    assert seen == [100.0, 100.0]                      # replay returned the journaled time
    assert r.result == 3700.0


def test_failed_step_is_journaled_and_not_retried():
    calls = {"n": 0}

    def boom():
        calls["n"] += 1
        raise ValueError("card declined")

    def workflow(ctx):
        ctx.step("charge", boom)
        return "unreachable"

    wf = Workflows(EventStore())
    r = wf.run("f", workflow)
    assert r.status == "failed" and "card declined" in r.error
    assert wf.run("f", workflow).status == "failed" and calls["n"] == 1


def test_workflow_can_catch_step_error_and_compensate():
    def workflow(ctx):
        ctx.step("reserve", lambda: "held")
        try:
            ctx.step("charge", lambda: 1 / 0)
        except StepError as e:
            ctx.step("release", lambda: "released")
            return f"compensated ({e})"
        return "charged"

    wf = Workflows(EventStore())
    r = wf.run("c", workflow)
    assert r.status == "completed" and r.result.startswith("compensated") and "charge" in r.result
    assert [e.type for e in wf.history("c")] == ["step", "step_failed", "step", "completed"]


# --------------------------------------------------------------- failure simulation
def test_crash_midway_then_restart_replays_completed_steps(tmp_path):
    path = str(tmp_path / "runs.db")
    calls, crash = counters(), CrashAfter(1)
    with pytest.raises(SimulatedCrash):
        Workflows(EventStore(path)).run("order-9", make_order_workflow(calls, crash), "o9")
    assert calls == {"reserve": 1, "charge": 1, "ship": 0}

    crash.armed = False                                   # "restart the process"
    fresh = Workflows(EventStore(path))
    r = fresh.run("order-9", make_order_workflow(calls, crash), "o9")
    assert r.status == "completed" and r.result == {"receipt": "R-o9", "status": "shipped"}
    # reserve was replayed from the journal; charge crashed before it was journaled → ran again
    assert calls == {"reserve": 1, "charge": 2, "ship": 1}


def test_approval_survives_restart(tmp_path):
    path = str(tmp_path / "runs.db")
    published = []

    def workflow(ctx):
        ctx.step("draft", lambda: "d")
        ctx.wait_for("approval")
        return ctx.step("publish", lambda: published.append(1) or "ok")

    assert Workflows(EventStore(path)).run("p", workflow).status == "suspended"
    Workflows(EventStore(path)).signal("p", "approval", {"approved": True})    # e.g. from a web hook
    r = Workflows(EventStore(path)).run("p", workflow)
    assert r.status == "completed" and published == [1]


def test_changed_code_is_detected_as_non_determinism():
    wf = Workflows(EventStore())

    def v1(ctx):
        ctx.step("search", lambda: ["doc"])
        ctx.wait_for("approval")
        return "done"

    def v2(ctx):                                         # deployed while v1 runs were suspended
        ctx.step("search_v2", lambda: ["doc"])
        ctx.wait_for("approval")
        return "done"

    assert wf.run("r", v1).status == "suspended"
    wf.signal("r", "approval", True)
    with pytest.raises(NonDeterminismError):
        wf.run("r", v2)
    assert wf.run("r", v1).status == "completed"          # the journal was not damaged


def test_duplicate_worker_loses_the_race(tmp_path):
    path = str(tmp_path / "runs.db")
    worker_a, worker_b = Workflows(EventStore(path)), Workflows(EventStore(path))
    charges = []

    def charge():
        charges.append(1)
        if len(charges) == 1:                            # B picks up the same run meanwhile
            assert worker_b.run("r1", workflow).status == "completed"
        return "charged"

    def workflow(ctx):
        return ctx.step("charge", charge)

    with pytest.raises(ConcurrencyError):
        worker_a.run("r1", workflow)
    # both executed the side effect (journaling alone is at-least-once → leases + idempotency)
    assert len(charges) == 2
    assert [e.type for e in worker_a.history("r1")] == ["step", "completed"]
