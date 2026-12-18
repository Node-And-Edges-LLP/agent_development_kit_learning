"""Model gateway & performance optimisation. (S4-P06)

Production agents rarely talk to one model directly. A gateway sits in between and decides *which*
model serves a request (capability negotiation, price/quality preference), falls back when a
provider is down, enforces a spending budget, and short-circuits repeated work with caches. The
same layer is where cascades (try a cheap model first, escalate if the answer is not good enough)
live. Compare with LiteLLM / OpenRouter-style gateways; this one is stdlib-only and provider-neutral.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

Provider = Callable[..., dict]
"""A model behind the wire contract: ``provider(messages, tools) -> {"content", "tool_calls", "usage"}``."""


# ============================================================================ models & cost
@dataclass(frozen=True)
class ModelSpec:
    """What the gateway knows about a model. Prices are USD per million tokens.
    ``capabilities`` e.g. ``frozenset({"tools", "vision", "json"})``; ``quality`` is a relative rank
    (higher is better) that you assign from your own evals, not from a leaderboard."""

    name: str
    capabilities: frozenset[str]
    input_per_mtok: float
    output_per_mtok: float
    context_window: int
    quality: int = 1


def cost_usd(spec: ModelSpec, usage: dict, cached_input_tokens: int = 0,
             cache_read_multiplier: float = 0.1) -> float:
    """Dollar cost of one call.

    ``usage = {"input_tokens", "output_tokens"}`` where ``input_tokens`` counts ALL prompt tokens,
    ``cached_input_tokens`` of which were served from the provider's prompt cache and are billed at
    ``cache_read_multiplier`` × the input price (≈0.1× on Anthropic models; cache *writes* cost
    more, 1.25× for the 5-minute TTL, which this function ignores. See
    https://platform.claude.com/docs/en/build-with-claude/prompt-caching).

    ``((input - cached) * in_price + cached * in_price * multiplier + output * out_price) / 1e6``.
    ``cached_input_tokens > input_tokens`` → ``ValueError``.
    """
    raise NotImplementedError


def rough_tokens(messages: list[dict], tools: list[dict] | None = None) -> int:
    """Provided default estimator: ``ceil(len(json of messages and tools) / 4)``, the usual
    "≈4 characters per token" rule of thumb. Use the provider's token-counting endpoint for real."""
    blob = json.dumps(messages, default=str) + json.dumps(tools or [], default=str)
    return math.ceil(len(blob) / 4)


# ============================================================================ errors & budget
class NoCapableModel(Exception):
    """No configured model has the required capabilities and a big enough context window."""


class AllModelsFailed(Exception):
    """Every candidate failed (retryably) or was skipped. ``attempts`` lists ``(model, outcome)``."""

    def __init__(self, attempts: list[tuple[str, str]]):
        super().__init__(f"all models failed: {attempts}")
        self.attempts = attempts


class BudgetExceeded(Exception):
    """The call could cost more than what is left of the budget."""


class Budget:
    """A spending cap (per session, tenant or run).

    * ``spent`` starts at 0; ``remaining`` = ``limit_usd - spent`` (may go negative: actual cost is
      only known after the call, so ``charge`` never refuses).
    * ``check(estimate)``: raise ``BudgetExceeded`` if ``estimate > remaining``; otherwise do nothing.
    * ``charge(usd)``: ``spent += usd``.
    """

    def __init__(self, limit_usd: float):
        self.limit_usd = limit_usd
        self.spent = 0.0

    @property
    def remaining(self) -> float:
        raise NotImplementedError

    def check(self, estimate: float) -> None:
        raise NotImplementedError

    def charge(self, usd: float) -> None:
        raise NotImplementedError


# ============================================================================ caches
def cache_key(scope: str, model_group: str, messages: list[dict],
              tools: list[dict] | None = None) -> str:
    """Hex SHA-256 of the canonical JSON (``sort_keys=True``) of
    ``[scope, model_group, messages, tools or []]``. Equal inputs → equal keys regardless of dict
    key order; a different ``scope`` (tenant/user) always gives a different key."""
    raise NotImplementedError


class ResponseCache:
    """Exact-match response cache with a TTL.

    * ``get(scope, model_group, messages, tools)`` → a deep copy of the stored value, or None if
      missing or expired (``clock() - stored_at >= ttl``; expired entries are deleted).
    * ``put(scope, model_group, messages, tools, value)`` stores a deep copy, stamped ``clock()``.
    Keys come from ``cache_key``. Only cache deterministic requests (temperature 0, no side effects).
    """

    def __init__(self, ttl: float = 300.0, clock: Callable[[], float] = time.time):
        self.ttl = ttl
        self.clock = clock
        self._entries: dict[str, tuple[float, Any]] = {}

    def get(self, scope: str, model_group: str, messages: list[dict],
            tools: list[dict] | None = None) -> Any | None:
        raise NotImplementedError

    def put(self, scope: str, model_group: str, messages: list[dict],
            tools: list[dict] | None, value: Any) -> None:
        raise NotImplementedError


def last_user_text(messages: list[dict]) -> str:
    """Content of the last ``role == "user"`` message ("" if none)."""
    for m in reversed(messages):
        if m.get("role") == "user":
            return str(m.get("content") or "")
    return ""


class SemanticCache:
    """Approximate cache: a request hits if its last user message is *similar enough* to a cached
    one (``similarity(a, b) >= threshold``; in production an embedding cosine similarity).

    * Entries are partitioned by ``(scope, model_group, tools)``: ``get`` only compares against
      entries in the same partition and returns a deep copy of the value of the most similar one
      (ties → the earliest stored), or None.
    * ``put(scope, model_group, messages, tools, value)`` stores ``(last_user_text, value)``.
    * Same interface as ``ResponseCache`` so the ``Gateway`` can use either.

    Why ``scope`` is mandatory: a shared semantic cache leaks one tenant's answer to another
    whose question merely *looks* similar, and an attacker can craft inputs that collide with a
    victim's cached entry (key-collision / cache-poisoning attacks on semantic caches, arXiv
    2601.23088). Even within one tenant, false hits ("cancel my order" ≈ "don't cancel my order")
    return wrong answers with confidence: keep thresholds high, never semantically cache
    tool-using or personalised turns, and measure the false-hit rate.
    """

    def __init__(self, similarity: Callable[[str, str], float], threshold: float = 0.9):
        self.similarity = similarity
        self.threshold = threshold
        self._entries: dict[str, list[tuple[str, Any]]] = {}

    def get(self, scope: str, model_group: str, messages: list[dict],
            tools: list[dict] | None = None) -> Any | None:
        raise NotImplementedError

    def put(self, scope: str, model_group: str, messages: list[dict],
            tools: list[dict] | None, value: Any) -> None:
        raise NotImplementedError


# ============================================================================ gateway
@dataclass
class GatewayReply:
    """``reply``: the provider's wire-contract dict. ``model``: who answered. ``attempts``: one
    ``(model, outcome)`` per candidate considered, outcome ``"ok"``, ``"over_budget"`` or the
    exception class name. ``cost_usd``: actual cost charged (0 for cache hits)."""

    reply: dict
    model: str
    attempts: list[tuple[str, str]] = field(default_factory=list)
    cost_usd: float = 0.0
    cached: bool = False


class Gateway:
    """Routes one chat request to the best available model.

    ``providers`` maps ``ModelSpec.name`` → provider callable; every spec needs a provider
    (``ValueError`` otherwise). ``estimator(messages, tools) -> int`` estimates prompt tokens
    (default ``rough_tokens``). ``cache`` is a ``ResponseCache`` or ``SemanticCache`` (or None).

    ``complete(messages, tools=None, require=frozenset(), prefer="cheapest", scope="default",
    max_output_tokens=1024) -> GatewayReply``:

    1. **Capability negotiation** (``candidates``): needed = ``require`` plus ``"tools"`` if
       ``tools`` is non-empty. Keep specs whose capabilities ⊇ needed and whose
       ``context_window >= prompt_tokens + max_output_tokens``. Order:
       ``"cheapest"`` → ascending worst-case cost (``cost_usd`` of ``prompt_tokens`` in,
       ``max_output_tokens`` out); ``"quality"`` → descending ``quality``, then cheapest. Ties keep
       the order of ``specs``. Nothing left → ``NoCapableModel``. Unknown ``prefer`` → ``ValueError``.
    2. **Cache**: ``model_group = "|".join(candidate names in order)``. On a hit for
       ``(scope, model_group, messages, tools)`` return the cached reply with ``cached=True``,
       ``cost_usd=0``, ``attempts=[]``, ``model`` = the model that originally answered; no provider
       is called and the budget is not touched.
    3. **Fallback** through the candidates in order:
       - with a ``budget``: if the candidate's worst-case cost > ``budget.remaining`` record
         ``(name, "over_budget")`` and skip it (degrade to a cheaper model instead of failing);
       - call ``providers[name](messages, tools)``. A ``retryable`` exception → record
         ``(name, ExcClassName)`` and try the next; any other exception propagates at once
         (a 400 will fail on every provider too);
       - success → actual cost = ``cost_usd(spec, reply["usage"],
         reply["usage"].get("cached_input_tokens", 0))``, ``budget.charge`` it, record
         ``(name, "ok")``, store ``{"model": name, "reply": reply}`` in the cache, return.
    4. Every candidate skipped for budget → ``BudgetExceeded``. Otherwise nothing succeeded →
       ``AllModelsFailed(attempts)``.

    Retries *within* one provider and circuit breakers (P05) wrap the provider callables; the
    gateway only falls back *across* providers. Never retry at both layers without a budget.
    """

    def __init__(self, providers: dict[str, Provider], specs: list[ModelSpec], *,
                 retryable: tuple[type[BaseException], ...] = (TimeoutError, ConnectionError),
                 cache: ResponseCache | SemanticCache | None = None,
                 budget: Budget | None = None,
                 estimator: Callable[[list[dict], list[dict] | None], int] = rough_tokens):
        missing = [s.name for s in specs if s.name not in providers]
        if missing:
            raise ValueError(f"no provider for: {missing}")
        self.providers = providers
        self.specs = list(specs)
        self.retryable = retryable
        self.cache = cache
        self.budget = budget
        self.estimator = estimator

    def candidates(self, prompt_tokens: int, require: frozenset[str] = frozenset(),
                   prefer: str = "cheapest", max_output_tokens: int = 1024) -> list[ModelSpec]:
        """Step 1 of ``complete`` (``require`` must already include ``"tools"`` if needed)."""
        raise NotImplementedError

    def complete(self, messages: list[dict], tools: list[dict] | None = None,
                 require: frozenset[str] = frozenset(), prefer: str = "cheapest",
                 scope: str = "default", max_output_tokens: int = 1024) -> GatewayReply:
        raise NotImplementedError


# ============================================================================ cascade
@dataclass
class CascadeResult:
    """``reply``/``model``: the accepted reply, or the last one tried if none was accepted
    (``accepted=False``). ``tried``: model names in call order. ``cost_usd``: total of ALL calls,
    because the rejected cheap answers were paid for too."""

    reply: dict
    model: str
    accepted: bool
    tried: list[str]
    cost_usd: float


def cascade(models: list[tuple[ModelSpec, Provider]], messages: list[dict],
            accept: Callable[[dict], bool], tools: list[dict] | None = None) -> CascadeResult:
    """LLM cascade (FrugalGPT, arXiv 2305.05176): call models from cheapest to most expensive
    (by ``input_per_mtok + output_per_mtok``; ties keep the given order) and stop at the first
    reply for which ``accept(reply)`` is True. ``accept`` is your scorer: a cheap verifier model,
    a schema/unit check, or a confidence threshold. If none is accepted, return the last
    (most expensive) reply with ``accepted=False``. Provider exceptions propagate (compose with
    ``Gateway`` for availability). Empty ``models`` → ``ValueError``.
    The cost win depends on how often the cheap model is good enough AND on ``accept`` being
    reliable; a router (RouteLLM, arXiv 2406.18665) instead predicts the right model up front.
    """
    raise NotImplementedError


_ = (copy, hashlib)  # used by your implementation
