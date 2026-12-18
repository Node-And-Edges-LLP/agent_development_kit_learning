# S4-P06 · Model Gateway & Performance Optimization

**Implement:** `src/prodkit/gateway.py` · **Tests:** `uv run pytest -m p6` · **Deepens:** S2-M1 (LLM client), S2-M7 (`cost_usd`)
**Concepts:** model gateway (#12): routing, fallback, provider abstraction, capability negotiation · cost & latency (#13): prompt and semantic caching, model selection, execution budgets

## 🎯 Objectives
- Put one interface in front of many providers, and pick a model by **capability**, context window, price or quality.
- Fail over between providers, and degrade to cheaper models under budget pressure.
- Cut cost with caching (exact and semantic) and cascades, without leaking data across tenants.

## 🧠 Theory
- **Teams run many models.** Over 70% of organisations use three or more models, and system prompts are 69% of input tokens, yet only 28% of calls showed cache reads
  ([Datadog](https://www.datadoghq.com/state-of-ai-engineering/)). A gateway centralises routing, keys, fallbacks, budgets and caching.
- **Capability negotiation.** Not every model supports tools, vision, JSON mode or long context. Filter first, then rank. If nothing qualifies, raise `NoCapableModel` and
  never silently send tools to a model that will ignore them.
- **Provider prompt caching** (verified 2026-12-18, so check again before you quote prices):
  [Anthropic](https://platform.claude.com/docs/en/build-with-claude/prompt-caching) has a 5 min (or 1 h) TTL; writes cost 1.25× (or 2×) input; reads cost ~0.1× (less on the newest models).
  [OpenAI](https://developers.openai.com/api/docs/guides/prompt-caching) is automatic at ≥ 1,024 tokens; ⚠️ writes are no longer free on GPT-5.6+.
  **Design for it:** put stable content (system prompt, tools) first and volatile content (the task) last, because caches match on prefixes.
- **Application caches.** An exact cache is safe but rarely hits. A *semantic* cache hits more, but it's a fuzzy hash with no collision resistance: crafted queries can force
  false hits ([arXiv:2601.23088](https://arxiv.org/abs/2601.23088)). Always scope by tenant, model and tools.
- **Routing and cascades.** FrugalGPT ([arXiv:2305.05176](https://arxiv.org/abs/2305.05176)) tries cheap models first and escalates when a scorer rejects the answer
  (up to 98% lower cost than GPT-4 alone). RouteLLM ([arXiv:2406.18665](https://arxiv.org/abs/2406.18665)) learns a strong/weak router.
- **Execution budgets** turn "the agent looped all night" into a bounded cost: check a worst-case estimate *before* the call, and charge the actual cost after it.

## 🛠️ Build
`cost_usd`, `Budget`, `cache_key`, `ResponseCache`, `SemanticCache`, `Gateway.candidates / complete`, `cascade`. Read the docstring on `over_budget` skipping and `model_group`.

## 🔌 Production integration
1. Make your Stage 3 agents call a `Gateway` (wrapping your S2 LLM clients: local Ollama + one cloud model) instead of a single LLM.
2. Wrap each provider callable with P05's `CircuitBreaker`, so a tripped breaker becomes a retryable error and triggers fallback.
3. Add per-tenant `Budget`s and report cost per run as a span attribute (P09).
4. Reorder your system prompt so the cacheable prefix is stable, and measure cached tokens.

## 💥 Failure drill
Kill the primary provider halfway through S3-08's eval run. Record pass rate, cost and latency per model before and after failover.
Then send two tenants the same question and prove that the semantic cache doesn't cross them. Journal the quality cost of degradation.

## 🔍 Compare with
[LiteLLM](https://docs.litellm.ai/docs/proxy/reliability) (fallbacks, cooldowns, routing strategies), [OpenRouter](https://openrouter.ai/docs/guides/routing/model-fallbacks.md)
(model lists, auto router), cloud AI gateways (Cloudflare, Kong, Azure APIM), GPTCache (now a teaching example, not maintained for new APIs).

## 🤔 Reflect
1. When is falling back to a weaker model *worse* than failing? Think about S3-03's numbers.
2. What must be part of the cache key for correctness, and what must be part of it for security?
3. Your cascade accepts cheap answers via an LLM judge. What does the judge cost, and when does the cascade stop paying off?
