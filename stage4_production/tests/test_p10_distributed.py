import threading

import pytest
from prodkit.distributed import IdempotencyConflict, StaleLease, TaskQueue, WorkerPool
from prodkit.protocols import (
    INTERNAL_ERROR,
    INVALID_REQUEST,
    PARSE_ERROR,
    TERMINAL,
    AgentCard,
    AgentCardError,
    InvalidTransition,
    RpcError,
    TaskState,
    TaskStateMachine,
    agent_card_url,
    canonical_resource_uri,
    check_origin,
    make_error,
    make_request,
    parse_response,
    parse_www_authenticate,
    select_agents,
)
from prodkit.testing import FakeClock

pytestmark = pytest.mark.p10


# ---------------------------------------------------------------- task queue
def test_claim_order_is_priority_then_fifo_and_respects_run_at():
    clock = FakeClock()
    q = TaskQueue(clock=clock)
    a = q.enqueue("research", {"n": 1})
    b = q.enqueue("research", {"n": 2})
    urgent = q.enqueue("research", {"n": 3}, priority=5)
    later = q.enqueue("research", {"n": 4}, priority=9, run_at=clock() + 60)
    got = [q.claim("w1").task_id for _ in range(3)]
    assert got == [urgent, a, b]
    assert q.claim("w1") is None                     # `later` isn't ready yet
    clock.advance(60)
    lease = q.claim("w1")
    assert lease.task_id == later and lease.payload == {"n": 4} and lease.kind == "research"
    assert lease.attempt == 1 and lease.worker_id == "w1"


def test_complete_stores_result_and_stats():
    q = TaskQueue(clock=FakeClock())
    tid = q.enqueue("summarize", {"doc": "x"})
    assert q.get(tid)["status"] == "queued"
    lease = q.claim("w1")
    assert q.get(tid)["status"] == "running"
    q.complete(lease, {"summary": "short"})
    t = q.get(tid)
    assert t["status"] == "done" and t["result"] == {"summary": "short"} and t["attempts"] == 1
    assert q.stats() == {"queued": 0, "running": 0, "done": 1, "dead": 0}
    with pytest.raises(KeyError):
        q.get("nope")


def test_fail_requeues_with_delay_then_succeeds():
    clock = FakeClock()
    q = TaskQueue(clock=clock)
    tid = q.enqueue("fetch", {"url": "u"}, max_attempts=3)
    l1 = q.claim("w1")
    assert q.fail(l1, "503 from upstream", retry_delay=10) == "queued"
    assert q.claim("w1") is None                    # backing off
    clock.advance(10)
    l2 = q.claim("w2")
    assert l2.attempt == 2 and l2.token > l1.token
    q.complete(l2, "ok")
    assert q.get(tid)["status"] == "done"


def test_heartbeat_keeps_the_lease_alive():
    clock = FakeClock()
    q = TaskQueue(clock=clock)
    q.enqueue("long", {})
    lease = q.claim("w1", lease_seconds=30)
    clock.advance(25)
    lease = q.heartbeat(lease, lease_seconds=30)
    clock.advance(25)                               # 50 s in, but the lease was extended
    assert q.claim("w2") is None
    q.complete(lease, "done")


def test_worker_pool_drains_queue_and_routes_failures():
    q = TaskQueue()
    ids = [q.enqueue("square", {"x": i}) for i in range(6)]
    q.enqueue("explode", {}, max_attempts=2)
    seen, lock = [], threading.Lock()

    def square(p):
        with lock:
            seen.append(threading.current_thread().name)
        return p["x"] ** 2

    def explode(p):
        raise RuntimeError("bad input")

    stats = WorkerPool(q, {"square": square, "explode": explode}, workers=3).run_until_empty(timeout=5)
    assert stats == {"queued": 0, "running": 0, "done": 6, "dead": 1}
    assert [q.get(t)["result"] for t in ids] == [0, 1, 4, 9, 16, 25]
    dead = q.dead_letters()[0]
    assert dead["kind"] == "explode" and dead["attempts"] == 2 and "bad input" in dead["error"]
    assert len(seen) == 6


# ---------------------------------------------------------------- JSON-RPC
def test_jsonrpc_builders_and_happy_path():
    assert make_request("tools/call", {"name": "x"}, id=1) == {
        "jsonrpc": "2.0", "method": "tools/call", "params": {"name": "x"}, "id": 1}
    note = make_request("notifications/initialized")
    assert note == {"jsonrpc": "2.0", "method": "notifications/initialized"} and "id" not in note
    assert make_error(7, -32601, "Method not found") == {
        "jsonrpc": "2.0", "error": {"code": -32601, "message": "Method not found"}, "id": 7}
    assert parse_response('{"jsonrpc": "2.0", "result": {"ok": true}, "id": 1}', 1) == {"ok": True}
    with pytest.raises(RpcError) as e:
        parse_response(make_error(3, -32602, "Invalid params", {"field": "q"}), 3)
    assert (e.value.code, e.value.message, e.value.data) == (-32602, "Invalid params", {"field": "q"})


# ---------------------------------------------------------------- A2A
CARD = {"name": "Researcher", "version": "1.2.0", "description": "Finds papers",
        "supportedInterfaces": [{"url": "https://research.example/a2a", "protocolBinding": "JSONRPC"}],
        "skills": [{"id": "lit", "name": "Literature search", "tags": ["Research", "papers"]}]}


def test_a2a_happy_path_lifecycle():
    t = TaskStateMachine()
    assert t.state == TaskState.SUBMITTED and not t.is_terminal
    for s in ("working", "input-required", "working", "working", "completed"):
        t.transition(s)
    assert t.history == ["submitted", "working", "input-required", "working", "completed"]
    assert t.is_terminal and TERMINAL == {"completed", "failed", "canceled", "rejected"}


def test_agent_card_discovery_and_selection():
    assert agent_card_url("https://research.example") == \
        "https://research.example/.well-known/agent-card.json"
    assert agent_card_url("https://research.example/api/v1/") == \
        "https://research.example/.well-known/agent-card.json"
    card = AgentCard.from_dict(CARD)
    assert card.url == "https://research.example/a2a" and card.skills[0].tags == ["Research", "papers"]
    legacy = AgentCard.from_dict({"name": "Coder", "version": "0.3", "url": "https://code.example",
                                  "skills": [{"id": "py", "name": "Python", "tags": ["code"]}]})
    assert legacy.url == "https://code.example"
    assert select_agents([card, legacy], "research") == [card]
    assert select_agents([card, legacy], "CODE") == [legacy]
    assert select_agents([card, legacy], "music") == []


# ---------------------------------------------------------------- MCP auth & transport
def test_mcp_www_authenticate_resource_uri_and_origin():
    h = ('Bearer resource_metadata="https://mcp.example.com/.well-known/oauth-protected-resource",'
         ' scope="files:read files:write", error="insufficient_scope"')
    p = parse_www_authenticate(h)
    assert p["scheme"] == "Bearer"
    assert p["resource_metadata"] == "https://mcp.example.com/.well-known/oauth-protected-resource"
    assert p["scope"] == "files:read files:write" and p["error"] == "insufficient_scope"
    assert parse_www_authenticate("Bearer") == {"scheme": "Bearer"}
    assert canonical_resource_uri("HTTPS://MCP.Example.com/") == "https://mcp.example.com"
    assert canonical_resource_uri("https://mcp.example.com:8443/Server/MCP/#frag") == \
        "https://mcp.example.com:8443/Server/MCP"
    with pytest.raises(ValueError):
        canonical_resource_uri("/relative/path")
    allowed = ["https://app.example.com", "http://localhost:3000"]
    assert check_origin("https://APP.example.com", allowed)
    assert check_origin(None, allowed)                       # non-browser client
    assert not check_origin("https://evil.example", allowed)  # DNS-rebinding page
    assert not check_origin("null", allowed)


# --------------------------------------------------------------- failure simulation
def test_crashed_worker_lease_expires_and_zombie_complete_is_fenced():
    clock = FakeClock()
    q = TaskQueue(clock=clock)
    tid = q.enqueue("research", {"topic": "fencing"})
    zombie = q.claim("w1", lease_seconds=30)       # w1 then freezes (GC pause, partition, crash)
    assert q.claim("w2") is None                   # lease still valid
    clock.advance(31)
    fresh = q.claim("w2", lease_seconds=30)
    assert fresh.task_id == tid and fresh.token > zombie.token and fresh.attempt == 2
    with pytest.raises(StaleLease):
        q.complete(zombie, "late, stale answer")   # w1 wakes up
    with pytest.raises(StaleLease):
        q.heartbeat(zombie)
    q.complete(fresh, "correct answer")
    assert q.get(tid)["result"] == "correct answer"
    with pytest.raises(StaleLease):
        q.fail(fresh, "double finish")             # finished tasks can't be touched again


def test_poison_task_goes_to_dead_letter_queue():
    clock = FakeClock()
    q = TaskQueue(clock=clock)
    ok = q.enqueue("parse", {"doc": "fine"})
    poison = q.enqueue("parse", {"doc": "\x00"}, max_attempts=3)
    statuses = []
    for _ in range(3):
        lease = q.claim("w")
        while lease.task_id != poison:             # handle the healthy one on the way
            q.complete(lease, "parsed")
            lease = q.claim("w")
        statuses.append(q.fail(lease, "UnicodeError"))
    assert statuses == ["queued", "queued", "dead"]
    assert q.claim("w") is None
    assert [d["id"] for d in q.dead_letters()] == [poison]
    assert q.get(ok)["status"] == "done"
    # a task that keeps CRASHING its worker (lease expires every time) is dead-lettered too
    crasher = q.enqueue("parse", {"doc": "oom"}, max_attempts=2)
    for _ in range(2):
        assert q.claim("w", lease_seconds=5).task_id == crasher
        clock.advance(6)                           # worker died, never called fail()
    assert q.claim("w") is None
    assert q.get(crasher)["status"] == "dead" and q.stats()["dead"] == 2


def test_duplicate_enqueue_is_idempotent():
    q = TaskQueue(clock=FakeClock())
    a = q.enqueue("email", {"to": "x"}, idempotency_key="order-42")
    b = q.enqueue("email", {"to": "x"}, idempotency_key="order-42")   # client retried
    assert a == b and q.stats()["queued"] == 1
    with pytest.raises(IdempotencyConflict):
        q.enqueue("email", {"to": "someone-else"}, idempotency_key="order-42")


def test_queue_survives_process_restart(tmp_path):
    db = str(tmp_path / "queue.sqlite")
    clock = FakeClock()
    q1 = TaskQueue(db, clock=clock)
    tid = q1.enqueue("research", {"n": 1})
    q1.claim("w1", lease_seconds=10)               # ...and the whole process dies
    clock.advance(11)
    q2 = TaskQueue(db, clock=clock)                # restarted process, same file
    lease = q2.claim("w9")
    assert lease.task_id == tid and lease.attempt == 2


@pytest.mark.parametrize("raw,code", [
    ("{not json", PARSE_ERROR),
    ('[{"jsonrpc": "2.0", "result": 1, "id": 1}]', INVALID_REQUEST),       # batch / not an object
    ('{"jsonrpc": "1.0", "result": 1, "id": 1}', INVALID_REQUEST),
    ('{"jsonrpc": "2.0", "id": 1}', INVALID_REQUEST),                       # neither
    ('{"jsonrpc": "2.0", "result": 1, "error": {"code": 1, "message": "x"}, "id": 1}',
     INVALID_REQUEST),                                                      # both
    ('{"jsonrpc": "2.0", "error": {"message": "no code"}, "id": 1}', INVALID_REQUEST),
    ('{"jsonrpc": "2.0", "result": "for someone else", "id": 2}', INTERNAL_ERROR),
    ('{"jsonrpc": "2.0", "error": {"code": -32700, "message": "Parse error"}, "id": null}',
     PARSE_ERROR),                                  # server couldn't read our id: still surfaced
])
def test_malformed_rpc_responses_are_rejected(raw, code):
    with pytest.raises(RpcError) as e:
        parse_response(raw, 1)
    assert e.value.code == code
    if code == INTERNAL_ERROR:
        assert "id mismatch" in e.value.message


def test_illegal_a2a_transitions_are_rejected():
    t = TaskStateMachine()
    t.transition("working")
    t.transition("failed")
    for bad in ("working", "completed", "failed", "submitted"):
        with pytest.raises(InvalidTransition):
            t.transition(bad)                       # nothing leaves a terminal state
    assert t.state == "failed"
    t2 = TaskStateMachine()
    with pytest.raises(InvalidTransition):
        t2.transition("input-required")             # must start working first
    with pytest.raises(InvalidTransition):
        t2.transition("paused")                     # unknown state
    assert t2.state == "submitted"
    assert TaskStateMachine("TASK_STATE_WORKING").transition("TASK_STATE_AUTH_REQUIRED") == \
        "auth-required"


@pytest.mark.parametrize("bad", [
    {"version": "1", "url": "https://x", "skills": []},                              # no name
    {"name": "A", "url": "https://x", "skills": []},                                 # no version
    {"name": "A", "version": "1", "skills": []},                                     # no endpoint
    {"name": "A", "version": "1", "url": "https://x"},                               # no skills
    {"name": "A", "version": "1", "url": "https://x", "skills": [{"id": "s", "name": "S"}]},
    {"name": "A", "version": "1", "url": "https://x",
     "skills": [{"id": "s", "name": "S", "tags": "not-a-list"}]},
])
def test_invalid_agent_cards_are_rejected(bad):
    with pytest.raises(AgentCardError):
        AgentCard.from_dict(bad)
