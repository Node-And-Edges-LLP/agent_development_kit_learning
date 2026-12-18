import pytest
from prodkit.gateway import (
    AllModelsFailed,
    Budget,
    BudgetExceeded,
    Gateway,
    ModelSpec,
    NoCapableModel,
    ResponseCache,
    SemanticCache,
    cache_key,
    cascade,
    cost_usd,
)
from prodkit.testing import FakeClock, PermanentError, ScriptedModel

pytestmark = pytest.mark.p6

SMALL = ModelSpec("small", frozenset({"tools"}), 1.0, 5.0, context_window=8_000, quality=1)
LARGE = ModelSpec("large", frozenset({"tools", "vision"}), 5.0, 25.0, context_window=200_000,
                  quality=3)
NOTOOLS = ModelSpec("notools", frozenset(), 0.1, 0.4, context_window=4_000, quality=1)

USER = [{"role": "user", "content": "What is the capital of France?"}]
TOOLS = [{"name": "search", "description": "web search", "parameters": {}}]


def usage(i, o):
    return {"content": "ok", "usage": {"input_tokens": i, "output_tokens": o}}


def gw(replies=None, **kw):
    replies = replies or {}
    providers = {s.name: ScriptedModel(replies.get(s.name, ["from " + s.name] * 5), name=s.name)
                 for s in (SMALL, LARGE, NOTOOLS)}
    return Gateway(providers, [SMALL, LARGE, NOTOOLS], **kw), providers


# ---------------------------------------------------------------- cost & budget
def test_cost_usd_with_prompt_cache():
    assert cost_usd(LARGE, {"input_tokens": 1_000_000, "output_tokens": 0}) == pytest.approx(5.0)
    assert cost_usd(LARGE, {"input_tokens": 2_000, "output_tokens": 1_000}) == pytest.approx(0.035)
    cached = cost_usd(LARGE, {"input_tokens": 10_000, "output_tokens": 0},
                      cached_input_tokens=8_000)
    assert cached == pytest.approx((2_000 * 5 + 8_000 * 5 * 0.1) / 1e6)
    with pytest.raises(ValueError):
        cost_usd(LARGE, {"input_tokens": 10, "output_tokens": 0}, cached_input_tokens=11)


def test_budget():
    b = Budget(1.0)
    b.check(0.6)
    b.charge(0.6)
    assert b.remaining == pytest.approx(0.4)
    with pytest.raises(BudgetExceeded):
        b.check(0.5)
    b.charge(0.5)                                   # actual cost may overshoot; charge never refuses
    assert b.remaining == pytest.approx(-0.1)


# ---------------------------------------------------------------- routing
def test_capability_negotiation_and_ordering():
    g, _ = gw()
    assert [s.name for s in g.candidates(100)] == ["notools", "small", "large"]
    assert [s.name for s in g.candidates(100, frozenset({"tools"}))] == ["small", "large"]
    assert [s.name for s in g.candidates(100, prefer="quality")] == ["large", "notools", "small"]
    # context window: prompt + max_output must fit
    assert [s.name for s in g.candidates(7_000, max_output_tokens=1_024)] == ["large"]
    with pytest.raises(ValueError):
        g.candidates(100, prefer="fastest")


def test_complete_routes_tools_to_a_tool_capable_model():
    g, providers = gw()
    r = g.complete(USER, tools=TOOLS)
    assert r.model == "small" and r.reply["content"] == "from small" and not r.cached
    assert r.attempts == [("small", "ok")]
    assert r.cost_usd == pytest.approx(cost_usd(SMALL, {"input_tokens": 10, "output_tokens": 5}))
    assert providers["notools"].calls == [] and providers["small"].calls[0]["tools"] == TOOLS
    assert g.complete(USER).model == "notools"                       # no tools → cheapest overall


def test_non_retryable_error_is_not_masked_by_fallback():
    g, providers = gw({"notools": [PermanentError("400 bad request")]})
    with pytest.raises(PermanentError):
        g.complete(USER)
    assert providers["small"].calls == []


def test_budget_is_checked_and_charged():
    budget = Budget(1.0)
    g, _ = gw({"notools": [usage(1_000_000, 0)]}, budget=budget)
    r = g.complete(USER, max_output_tokens=100)
    assert r.cost_usd == pytest.approx(0.1) and budget.spent == pytest.approx(0.1)


# ---------------------------------------------------------------- caches
def test_cache_key_is_stable_and_scoped():
    a = [{"role": "user", "content": "hi", "name": "x"}]
    b = [{"name": "x", "content": "hi", "role": "user"}]
    assert cache_key("t1", "g", a) == cache_key("t1", "g", b)
    assert cache_key("t1", "g", a) != cache_key("t2", "g", a)
    assert cache_key("t1", "g", a) != cache_key("t1", "g", a, TOOLS)


def test_response_cache_hit_is_free_and_expires():
    clock = FakeClock()
    budget = Budget(10.0)
    g, providers = gw(cache=ResponseCache(ttl=60, clock=clock), budget=budget)
    first = g.complete(USER)
    spent = budget.spent
    hit = g.complete(USER)
    assert hit.cached and hit.cost_usd == 0 and hit.model == "notools" and hit.attempts == []
    assert hit.reply == first.reply and budget.spent == spent
    assert len(providers["notools"].calls) == 1
    clock.advance(60)
    assert not g.complete(USER).cached and len(providers["notools"].calls) == 2


def words(a, b):
    sa, sb = set(a.lower().split()), set(b.lower().split())
    return len(sa & sb) / len(sa | sb) if sa | sb else 1.0


def test_semantic_cache_threshold():
    cache = SemanticCache(words, threshold=0.8)
    cache.put("t1", "g", USER, None, "Paris")
    similar = [{"role": "user", "content": "what is the capital of france?"}]
    other = [{"role": "user", "content": "What is the capital of Spain?"}]
    assert cache.get("t1", "g", similar) == "Paris"
    assert cache.get("t1", "g", other) is None                     # 5/7 ≈ 0.71 < 0.8


def test_cascade_escalates_until_accepted():
    cheap = ScriptedModel([{"content": "unsure", "usage": {"input_tokens": 1_000_000,
                                                           "output_tokens": 0}}])
    strong = ScriptedModel(["Paris"])
    r = cascade([(LARGE, strong), (SMALL, cheap)], USER, accept=lambda rep: rep["content"] != "unsure")
    assert r.accepted and r.model == "large" and r.reply["content"] == "Paris"
    assert r.tried == ["small", "large"]
    assert r.cost_usd == pytest.approx(1.0 + cost_usd(LARGE, {"input_tokens": 10,
                                                              "output_tokens": 5}))
    r2 = cascade([(SMALL, ScriptedModel(["meh"]))], USER, accept=lambda rep: False)
    assert not r2.accepted and r2.reply["content"] == "meh"


# --------------------------------------------------------------- failure simulation
def test_primary_down_falls_back_then_all_fail():
    g, providers = gw({"small": [TimeoutError("small timed out")]})
    r = g.complete(USER, tools=TOOLS)
    assert r.model == "large" and r.attempts == [("small", "TimeoutError"), ("large", "ok")]
    assert len(providers["small"].calls) == 1

    g2, _ = gw({"small": [ConnectionError()], "large": [TimeoutError()]})
    with pytest.raises(AllModelsFailed) as info:
        g2.complete(USER, tools=TOOLS)
    assert info.value.attempts == [("small", "ConnectionError"), ("large", "TimeoutError")]


def test_budget_exhaustion_mid_session():
    budget = Budget(0.05)
    expensive = [usage(4_000, 1_000)] * 5           # 0.009 per call on "small"
    g, providers = gw({"small": expensive, "large": expensive}, budget=budget,
                      estimator=lambda messages, tools: 100)
    served = 0
    with pytest.raises(BudgetExceeded):
        for _ in range(10):
            g.complete(USER, tools=TOOLS, max_output_tokens=1_000)
            served += 1
    # worst case on "small" = (100 * 1 + 1000 * 5) / 1e6 = 0.0051 > the 0.005 left after 5 calls
    assert served == 5
    assert budget.spent <= 0.05
    assert providers["large"].calls == []    # never escalated to the pricier model to "save" it


def test_budget_pressure_degrades_to_a_cheaper_model():
    budget = Budget(0.02)
    g, providers = gw(budget=budget)
    r = g.complete(USER, tools=TOOLS, prefer="quality", max_output_tokens=1_000)
    assert r.model == "small" and r.attempts[0] == ("large", "over_budget")
    assert providers["large"].calls == []                     # skipped, never called


def test_cache_must_not_cross_tenants():
    g, providers = gw(cache=ResponseCache(ttl=60, clock=FakeClock()))
    g.complete(USER, scope="tenant-a")
    assert not g.complete(USER, scope="tenant-b").cached
    assert len(providers["notools"].calls) == 2

    sem = SemanticCache(words, threshold=0.5)
    sem.put("tenant-a", "g", [{"role": "user", "content": "show my account balance"}], None,
            {"model": "m", "reply": {"content": "Alice: $9,000"}})
    probe = [{"role": "user", "content": "show my account balance please"}]   # attacker's probe
    assert sem.get("tenant-b", "g", probe) is None
    assert sem.get("tenant-a", "g", probe) is not None


def test_no_capable_model_for_vision_with_small_window():
    g, _ = gw()
    with pytest.raises(NoCapableModel):
        g.complete(USER, require=frozenset({"vision", "audio"}))
    big = [{"role": "user", "content": "x" * 1_000_000}]          # ≈250k tokens > every window
    with pytest.raises(NoCapableModel):
        g.complete(big, require=frozenset({"vision"}))
