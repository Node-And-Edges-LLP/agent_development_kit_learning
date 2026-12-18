import pytest
from prodkit.reliability import (
    CircuitBreaker,
    CircuitOpenError,
    IdempotencyConflict,
    IdempotencyStore,
    RetryBudget,
    RetryExhausted,
    Saga,
    fingerprint,
    full_jitter,
    idempotent,
    retry_call,
)
from prodkit.testing import FakeClock, Flaky, PermanentError, SimulatedCrash, TransientError

pytestmark = pytest.mark.p5


# ---------------------------------------------------------------- backoff & retry
def test_full_jitter_is_uniform_up_to_capped_exponential():
    assert full_jitter(0, base=1.0, cap=10.0, rng=lambda: 0.5) == 0.5
    assert full_jitter(3, base=1.0, cap=10.0, rng=lambda: 0.5) == 4.0      # 0.5 * 8
    assert full_jitter(10, base=1.0, cap=10.0, rng=lambda: 0.5) == 5.0     # capped at 10
    assert full_jitter(2, base=0.1, cap=10.0, rng=lambda: 0.0) == 0.0


def test_retry_call_backs_off_then_succeeds():
    clock = FakeClock()
    flaky = Flaky(lambda: "ok", failures=2)
    out = retry_call(flaky, max_attempts=3, base=1.0, cap=10.0, retryable=(TransientError,),
                     sleep=clock.sleep, rng=lambda: 0.5)
    assert out == "ok" and flaky.calls == 3
    assert clock.sleeps == [0.5, 1.0]

    limited = Flaky(lambda: "ok", failures=1, exc=lambda: TransientError("429", retry_after=7.0))
    assert retry_call(limited, retryable=(TransientError,), sleep=clock.sleep) == "ok"
    assert clock.sleeps[-1] == 7.0                                       # Retry-After wins


def test_retry_call_exhausted_and_permanent_errors():
    clock = FakeClock()
    flaky = Flaky(lambda: "never", failures=99)
    with pytest.raises(RetryExhausted) as info:
        retry_call(flaky, max_attempts=4, base=1.0, cap=1.5, retryable=(TransientError,),
                   sleep=clock.sleep, rng=lambda: 0.5)
    assert info.value.attempts == 4 and isinstance(info.value.__cause__, TransientError)
    assert flaky.calls == 4 and clock.sleeps == [0.5, 0.75, 0.75]      # no sleep after the last

    perm = Flaky(lambda: "x", failures=1, exc=PermanentError("bad request"))
    with pytest.raises(PermanentError):
        retry_call(perm, retryable=(TransientError,), sleep=clock.sleep)
    assert perm.calls == 1


def test_retry_budget_ratio():
    b = RetryBudget(ratio=0.1, min_retries=0)
    for _ in range(20):
        b.record_request()
    assert [b.try_spend() for _ in range(3)] == [True, True, False]      # 10% of 20 = 2
    b2 = RetryBudget(ratio=0.1, min_retries=3)
    assert [b2.try_spend() for _ in range(4)] == [True, True, True, False]


# ---------------------------------------------------------------- circuit breaker
def test_breaker_opens_after_consecutive_failures():
    clock = FakeClock()
    cb = CircuitBreaker(failure_threshold=3, reset_timeout=30, clock=clock)
    down = Flaky(lambda: "up", failures=99)
    for _ in range(2):
        with pytest.raises(TransientError):
            cb.call(down)
    assert cb.call(lambda: "fine") == "fine" and cb.state == "closed"     # success resets count
    for _ in range(3):
        with pytest.raises(TransientError):
            cb.call(down)
    assert cb.state == "open"
    calls_before = down.calls
    with pytest.raises(CircuitOpenError):
        cb.call(down)
    assert down.calls == calls_before                                     # failed fast


def test_breaker_half_open_limits_trial_calls():
    clock = FakeClock()
    cb = CircuitBreaker(failure_threshold=1, reset_timeout=10, half_open_max_calls=1, clock=clock)
    cb.record_failure()
    clock.advance(10)
    assert cb.state == "half_open"
    nested = []

    def trial():
        with pytest.raises(CircuitOpenError):                  # a 2nd caller while the trial runs
            cb.call(lambda: nested.append(1))
        return "recovered"

    assert cb.call(trial) == "recovered" and nested == []
    assert cb.state == "closed"


def test_breaker_ignores_exceptions_outside_failure_on():
    cb = CircuitBreaker(failure_threshold=1, failure_on=(TransientError,), clock=FakeClock())
    with pytest.raises(PermanentError):
        cb.call(Flaky(lambda: 1, failures=1, exc=PermanentError("404")))
    assert cb.state == "closed"


# ---------------------------------------------------------------- idempotency
def test_idempotent_replays_and_detects_conflicts():
    assert fingerprint({"a": 1, "b": [1, 2]}) == fingerprint({"b": [1, 2], "a": 1})
    assert fingerprint({"a": 1}) != fingerprint({"a": 2})
    clock = FakeClock()
    store = IdempotencyStore(ttl=60, clock=clock)
    sent = []

    def send_email(to, body):
        sent.append(to)
        return {"message_id": f"m{len(sent)}"}

    args = {"to": "a@example.com", "body": "hi"}
    first = idempotent(store, "k1", args, send_email)
    again = idempotent(store, "k1", dict(reversed(list(args.items()))), send_email)
    assert first == again == {"message_id": "m1"} and sent == ["a@example.com"]
    with pytest.raises(IdempotencyConflict):
        idempotent(store, "k1", {"to": "b@example.com", "body": "hi"}, send_email)
    clock.advance(60)                                               # key expired → forgotten
    assert idempotent(store, "k1", args, send_email) == {"message_id": "m2"}


def test_idempotent_does_not_store_failures():
    store = IdempotencyStore(clock=FakeClock())
    fn = Flaky(lambda x: x * 2, failures=1, exc=ConnectionError("refused"))
    with pytest.raises(ConnectionError):
        idempotent(store, "k", {"x": 2}, fn)
    assert len(store) == 0
    assert idempotent(store, "k", {"x": 2}, fn) == 4 and fn.calls == 2


# ---------------------------------------------------------------- saga
def booking_saga(log, fail_at=None, broken_compensation=None):
    def act(name):
        def action(ctx):
            if name == fail_at:
                raise RuntimeError(f"{name} failed")
            ctx[name] = "done"
            log.append(f"do:{name}")
        return action

    def undo(name):
        def compensate(ctx):
            if name == broken_compensation:
                raise RuntimeError(f"cannot undo {name}")
            ctx.pop(name)
            log.append(f"undo:{name}")
        return compensate

    return (Saga()
            .step("flight", act("flight"), undo("flight"))
            .step("audit_log", act("audit_log"))                         # nothing to undo
            .step("hotel", act("hotel"), undo("hotel"))
            .step("car", act("car"), undo("car")))


def test_saga_completes():
    log, ctx = [], {}
    r = booking_saga(log).run(ctx)
    assert r.status == "completed" and r.completed == ["flight", "audit_log", "hotel", "car"]
    assert r.compensated == [] and r.error is None


# --------------------------------------------------------------- failure simulation
def test_flaky_dependency_recovered_by_retry():
    clock = FakeClock()
    search = Flaky(lambda q: [f"result for {q}"], failures=2, exc=TimeoutError)
    out = retry_call(lambda: search("agents"), max_attempts=3, sleep=clock.sleep, rng=lambda: 0.5)
    assert out == ["result for agents"] and search.calls == 3        # TimeoutError retried by default


def test_breaker_outage_then_recovery():
    clock = FakeClock()
    cb = CircuitBreaker(failure_threshold=2, reset_timeout=30, clock=clock)
    provider = Flaky(lambda: "reply", failures=3, exc=ConnectionError("down"))
    outcomes = []
    for _ in range(4):
        try:
            outcomes.append(cb.call(provider))
        except (ConnectionError, CircuitOpenError) as e:
            outcomes.append(type(e).__name__)
    assert outcomes == ["ConnectionError", "ConnectionError", "CircuitOpenError", "CircuitOpenError"]
    clock.advance(30)
    with pytest.raises(ConnectionError):                       # trial fails → open again
        cb.call(provider)
    assert cb.state == "open"
    clock.advance(29)
    assert cb.state == "open"                                  # timer restarted at the trial
    clock.advance(1)
    assert cb.call(provider) == "reply" and cb.state == "closed"
    assert provider.calls == 4


def test_retry_budget_prevents_retry_storm():
    clock = FakeClock()
    budget = RetryBudget(ratio=0.1, min_retries=3)
    dependency = Flaky(lambda: "ok", failures=10_000)           # hard outage
    for _ in range(100):
        with pytest.raises((TransientError, RetryExhausted)):
            retry_call(dependency, max_attempts=3, retryable=(TransientError,),
                       sleep=clock.sleep, rng=lambda: 0.5, budget=budget)
    # without a budget: 300 calls (3x load). With it: 100 + at most 3 + 10% of 100 retries.
    assert dependency.calls <= 100 + 3 + 10
    assert budget.retries <= 13


def test_duplicate_tool_call_after_timeout_is_deduplicated():
    store = IdempotencyStore(clock=FakeClock())
    charges = []

    def charge(amount, customer):
        charges.append(amount)                     # the side effect happens…
        return {"charge_id": "ch_1", "amount": amount}

    def flaky_transport():                          # …but the reply is lost on the way back
        idempotent(store, "order-42:charge", {"amount": 30, "customer": "c1"}, charge)
        raise TimeoutError("read timed out")

    with pytest.raises(TimeoutError):
        flaky_transport()
    # the agent retries the same tool call with the same idempotency key
    reply = idempotent(store, "order-42:charge", {"amount": 30, "customer": "c1"}, charge)
    assert reply == {"charge_id": "ch_1", "amount": 30} and charges == [30]


def test_mid_saga_failure_compensates_in_reverse():
    log, ctx = [], {}
    r = booking_saga(log, fail_at="car").run(ctx)
    assert r.status == "compensated" and isinstance(r.error, RuntimeError)
    assert r.completed == ["flight", "audit_log", "hotel"]
    assert r.compensated == ["hotel", "flight"]
    assert log[-2:] == ["undo:hotel", "undo:flight"] and ctx == {"audit_log": "done"}

    # a compensation that fails is recorded, and the remaining compensations still run
    log, ctx = [], {}
    r = booking_saga(log, fail_at="car", broken_compensation="hotel").run(ctx)
    assert r.status == "compensation_failed"
    assert r.compensated == ["flight"] and set(r.compensation_errors) == {"hotel"}
    assert "undo:flight" in log


def test_crash_is_not_swallowed():
    def crash(ctx):
        raise SimulatedCrash("node lost")

    with pytest.raises(SimulatedCrash):
        Saga().step("a", lambda ctx: None, lambda ctx: None).step("b", crash).run({})
    with pytest.raises(SimulatedCrash):
        retry_call(lambda: crash({}), sleep=lambda s: None)
