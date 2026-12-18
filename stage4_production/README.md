# Stage 4: Production Agent Engineering (`prodkit`)

> Stage 1 taught you what an agent is. Stage 2 made it a library. Stage 3 made it useful.
> Stage 4 makes it **survive production**: crashes, flaky providers, hostile inputs, many tenants,
> many workers, deploys, audits and on-call.

You won't learn new agent *fundamentals* here. You'll take what you already built to production standard.
Every module follows the same five beats:

```
 🧠 Theory ─► 🛠️ From-scratch implementation ─► ✅ Spec tests ─► 🔌 Production integration ─► 💥 Failure simulation
 (guide +     (stub in src/prodkit, stdlib    (pytest -m pN)  (wire it into your agentkit   (fault-injection tests
  sources)     only, TODO bodies)                               agent / a Stage 3 agent)      + a drill you run)
```

**Before you start:** finish Stage 2 (`agentkit` green) and at least two Stage 3 agents. Read [DESIGN.md](DESIGN.md).
All sources are in the research note [docs/research/production-agent-engineering.md](../docs/research/production-agent-engineering.md), verified 2026-12-18.

## How it works

Same spec-driven loop as Stage 2. Each module in `src/prodkit/` is a stub: the signatures and docstrings are the spec, and the bodies
`raise NotImplementedError`. `prodkit.testing` is provided: `ScriptedModel`, `FakeClock`, `Flaky`, `CrashAfter`,
`SimulatedCrash`, `TransientError`, `PermanentError`.

```powershell
uv run pytest -m p1
```

```powershell
uv run pytest -m p1 -x --tb=short
```

```powershell
uv run python scripts/progress.py verify S4-P01
```

## Modules

| # | Module | Implement | Guide | Concepts covered |
|---|---|---|---|---|
| **P01** | Production agent harness | `harness.py` | [guide](guides/p01_harness.md) | lifecycle, onion middleware, hooks/interceptors, runtime policies, approvals |
| **P02** | Advanced context & memory engineering | `context.py`, `memory.py` | [guide](guides/p02_context_memory.md) | token budgeting, dynamic assembly, compaction, tool-result clearing, memory scoring/decay/conflicts/provenance |
| **P03** | Async runtime & concurrency | `aruntime.py` | [guide](guides/p03_async_runtime.md) | async tools, bounded parallelism, timeouts, cancellation, backpressure, hedging |
| **P04** | Durable execution & state management | `durable.py` | [guide](guides/p04_durable.md) | event sourcing, optimistic concurrency, journaled steps, replay, pause/resume, persistent approvals, state migrations |
| **P05** | Fault tolerance & reliable tool execution | `reliability.py` | [guide](guides/p05_reliability.md) | full-jitter backoff, retry budgets, circuit breakers, idempotency keys, sagas/compensation |
| **P06** | Model gateway & performance optimization | `gateway.py` | [guide](guides/p06_gateway.md) | provider abstraction, capability negotiation, fallback, caching (exact + semantic), cascades, execution budgets |
| **P07** | Security, identity & governance | `security.py`, `identity.py`, `governance.py` | [guide](guides/p07_security.md) | Rule of Two / lethal trifecta, tool poisoning & pinning, exfiltration, RBAC, audience-bound scoped tokens, tenant boundaries, audit chains, kill switches, autonomy levels |
| **P08** | Advanced evaluation & verification | `evals.py` | [guide](guides/p08_evals.md) | pass@k vs pass^k, trajectory eval, outcome graders, confidence intervals, regression gates, adversarial/metamorphic tests |
| **P09** | Observability & AgentOps | `observability.py`, `agentops.py` | [guide](guides/p09_observability.md) | spans + W3C trace context, GenAI semconv, structured logs, metrics, versioning, shadow, canary, rollback |
| **P10** | Distributed agents, MCP & A2A | `distributed.py`, `protocols.py` | [guide](guides/p10_distributed.md) | durable task queue, leases, fencing tokens, DLQ, worker pools, JSON-RPC, A2A cards & task states, MCP auth discovery |
| **P11** | Deployment, scaling & reliability | `serving.py`, `sre.py` | [guide](guides/p11_serving.md) | REST + SSE serving, background runs, tenant quotas, health/readiness, graceful drain, SLOs, burn-rate alerts, load & chaos tests |
| **P12** | Enterprise production capstone | your Stage 3 agent | [brief](guides/p12_capstone.md) | everything, plus a production-readiness review and a game day |

**Order:** P01 → P05 are the core; do them in order. After that, P06–P11 are mostly independent, so follow your interest.
P12 comes last.

## Rules of the road

1. **Stdlib only** (`asyncio`, `sqlite3`, `http.server`, `hmac`, `contextvars`, …). Each guide's 🔍 *Compare with* section
   points to the production tool that does the same job (Temporal, LangGraph, LiteLLM, OpenTelemetry, …), so you learn what
   you'd reach for at work *and* why it works.
2. **Failure is a feature.** Every test file ends with a `failure simulation` section. Every guide has a 💥 drill that you run
   against your own Stage 3 agent and write up in your journal.
3. **Deterministic guardrails.** Safety and reliability decisions are plain code that you can unit test. Never let the model decide whether it may act.
4. **Hints, not solutions.** Ask Claude Code for hints (see [../CLAUDE.md](../CLAUDE.md)), e.g. *"P04 test_replay_after_crash fails, what does the journal need to store?"*
5. Disagree with a design? Change it, update the test, log it in [DESIGN.md](DESIGN.md) → Decision log.

## Stage 4 exit criteria

- `uv run pytest -m "p1 or p2 or p3 or p4 or p5 or p6 or p7 or p8 or p9 or p10 or p11"` is green.
- The P12 capstone passes its production-readiness review and game day, with a written report in `docs/notes/P12.md`.
