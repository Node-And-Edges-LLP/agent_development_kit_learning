# S4-P05 · Fault Tolerance & Reliable Tool Execution

**Implement:** `src/prodkit/reliability.py` · **Tests:** `uv run pytest -m p5` · **Deepens:** M15, S2-M1 (`RetryPolicy`), S2-M3
**Concepts:** fault tolerance (#5): retries, exponential backoff, circuit breakers, graceful degradation · reliable tool execution (#7): idempotency, transaction boundaries, compensation

## 🎯 Objectives
- Retry correctly, with full-jitter backoff, `Retry-After`, a retry **budget**, and retries at only one layer.
- Stop hammering a dead dependency with a circuit breaker.
- Make tool side effects safe to retry with idempotency keys, and undo multi-step work with sagas.

## 🧠 Theory
- **Rate limits are the #1 production failure.** Datadog's *[State of AI Engineering](https://www.datadoghq.com/state-of-ai-engineering/)* found that in Feb 2026,
  60% of LLM span errors were rate limits. Providers use token buckets and return 429 with `retry-after` ([Anthropic rate limits](https://platform.claude.com/docs/en/api/rate-limits)).
- **Backoff + jitter** ([Brooker, AWS 2015](https://aws.amazon.com/blogs/architecture/exponential-backoff-and-jitter/)): *full jitter* = `random(0, min(cap, base·2^attempt))`
  de-synchronises clients. S2-M1's multiplicative jitter keeps clients in lock-step; compare the two.
- **Retries amplify load.** Retry at one layer: 3 retries across 5 layers is 243× load ([Builders' Library](https://builder.aws.com/content/3EumjoZascWd1oZiEgL8ORlv3qE/timeouts-retries-and-backoff-with-jitter)).
  Google SRE uses at most 3 attempts and a per-client budget of retries < 10% of requests ([Handling Overload](https://sre.google/sre-book/handling-overload/)).
- **Circuit breaker** ([Fowler 2014](https://martinfowler.com/bliki/CircuitBreaker.html); [Azure](https://learn.microsoft.com/en-us/azure/architecture/patterns/circuit-breaker)):
  closed → (failures) → open (fail fast) → (timeout) → half-open (trial calls) → closed or open again. Graceful degradation is what you do *while* it's open:
  fall back to a cheaper model (P06), a cached answer, or "I can't do that right now".
- **Idempotency** ([Stripe](https://docs.stripe.com/api/idempotent_requests)): the same key and the same parameters give the stored result; the same key with different parameters is an error.
  We store only successes. Stripe also stores 500s; decide which you'd want, and why.
- **Sagas** (Garcia-Molina & Salem, SIGMOD 1987): with no distributed transaction across tools, each step has a **compensation** that runs in reverse order on failure.

## 🛠️ Build
`full_jitter`, `RetryBudget`, `retry_call`, `CircuitBreaker` (state computed from the clock), `fingerprint`, `IdempotencyStore`, `idempotent`, `Saga.step / run`.

## 🔌 Production integration
1. Replace S2-M1's `RetryPolicy` in your LLM client with `retry_call` + a shared `RetryBudget`, and wrap each provider in a `CircuitBreaker`.
2. Write P01 middleware that derives an idempotency key from `run_id + tool_call_id` and wraps every side-effecting tool with `idempotent`.
3. Model S3-05's "refund + notify + close ticket" as a `Saga` with compensations.

## 💥 Failure drill
Point your agent at a fake provider that returns `TransientError(retry_after=2)` 50% of the time for 60 simulated seconds (FakeClock). Measure total attempts with
and without the budget, and how quickly the breaker opens and recovers. Journal the numbers and the retry-amplification maths for your own stack.

## 🔍 Compare with
`tenacity` / `backoff` (Python), resilience4j, Envoy/Istio retries and outlier detection, LiteLLM cooldowns, Stripe-style idempotency middleware.

## 🤔 Reflect
1. Your LLM SDK retries, your gateway retries, and your durable step retries. Which one should, and how do you turn the others off?
2. Which of your Stage 3 tools are *not* safe to retry? How do you make them safe?
3. What should the user see while a breaker is open?
