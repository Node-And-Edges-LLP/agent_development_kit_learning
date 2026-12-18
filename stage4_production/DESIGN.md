# `prodkit` Design: production engineering for agents

Stage 2 gave you a correct agent. Stage 4 makes it **survive production**: crashes, flaky providers, hostile
inputs, many tenants, many workers, deploys and audits. This document is the **contract**: the stubs in
`src/prodkit/` follow it, and the spec tests in `tests/` enforce it. You can change the design, but if you do,
update the tests and record *why* in the decision log at the bottom.

## Principles

1. **Stdlib only.** That means `asyncio`, `sqlite3`, `http.server`, `hmac`, `hashlib`, `contextvars` and `threading`.
   Production frameworks (Temporal, LangGraph, LiteLLM, OpenTelemetry SDK) are covered in the module guides as *things to compare against*, not as dependencies.
2. **Self-contained milestones.** `prodkit` doesn't import `agentkit`. Everything talks through the small
   **wire contract** in `prodkit.testing`, so each milestone can be tested on its own:
   `model(messages: list[dict], tools: list[dict] | None) -> {"content", "tool_calls", "usage"}`.
   Hooking it up to your `agentkit.Agent` and a Stage 3 agent is the *Production integration* step of each module, and that's what the P12 capstone does.
3. **Time and failure are injected.** Every component that waits, expires or retries takes a `clock=` / `sleep=`.
   Every failure mode is reproducible with `prodkit.testing` (`FakeClock`, `Flaky`, `CrashAfter`,
   `SimulatedCrash`, `TransientError`, `PermanentError`, `ScriptedModel`).
4. **Deterministic first.** Safety and reliability decisions (policies, breakers, budgets, authz, gates) are plain
   code you can unit test. The LLM never gets to decide whether it may do something.
5. **Failure simulation is part of the spec.** Every test file has a `# --- failure simulation` section.

## Module map

| Milestone | File(s) | Concepts (from the Stage 4 concept list) | Builds on |
|---|---|---|---|
| **P01** harness | `harness.py` | 1 harness engineering · 14 HITL hooks | S2-M4, S2-M10 |
| **P02** context & memory | `context.py`, `memory.py` | 2 context engineering · 15 advanced memory | S2-M2, M04/M05 |
| **P03** async runtime | `aruntime.py` | 3 asynchronous execution | S2-M3 (parallel tool calls) |
| **P04** durable execution & state | `durable.py` | 4 durable execution · 6 state management · 14 persistent approvals | S2-M12 (checkpoints) |
| **P05** fault tolerance & reliable tools | `reliability.py` | 5 fault tolerance · 7 reliable tool execution | S2-M1 (`RetryPolicy`) |
| **P06** gateway & performance | `gateway.py` | 12 model gateway · 13 cost & latency | S2-M1, S2-M7 (`cost_usd`) |
| **P07** security, identity & governance | `security.py`, `identity.py`, `governance.py` | 8 security · 9 identity & authz · 18 multi-tenancy (data boundaries) · 22 governance | S2-M10 |
| **P08** advanced evaluation | `evals.py` | 10 advanced evaluation | S2-M8 |
| **P09** observability & AgentOps | `observability.py`, `agentops.py` | 11 observability · 20 AgentOps & lifecycle | S2-M7 |
| **P10** distributed, MCP & A2A | `distributed.py`, `protocols.py` | 16 distributed orchestration · 17 production MCP & A2A | S2-M6, S2-M9 |
| **P11** deployment & reliability | `serving.py`, `sre.py` | 19 deployment & serving · 18 multi-tenancy (quotas) · 21 reliability engineering | everything |
| **P12** capstone | (your Stage 3 agent) | all of the above | everything |

Run a milestone with `uv run pytest -m p1` (… `p11`), or tick it with `uv run python scripts/progress.py verify S4-P01`.

## Architecture: where each piece sits at runtime

```
 client ─► serving (P11: auth → tenant quota → 202 + SSE) ─► task queue (P10: leases, DLQ) ─► worker
                                                                                              │
   ┌──────────────────────────── durable run (P04: journal, signals, replay) ─────────────────┘
   │  Harness (P01) lifecycle: before_run → [wrap_model → model] → [wrap_tool → tool] … → after_run
   │     middleware stack:  kill switch · authz (P07) · taint/Rule-of-Two (P07) · approvals (P04)
   │                        context assembly & compaction (P02) · tracing spans (P09) · budgets (P06)
   │     model calls ─► Gateway (P06: capability routing, cache, fallback) ─► breaker+retry (P05) ─► provider
   │     tool calls  ─► async executor (P03: bounded, timeouts, cancel) ─► idempotency/saga (P05)
   └─ events ─► traces/metrics/logs (P09) ─► evals & release gates (P08, P09) ─► SLOs & alerts (P11)
```

## Conventions

- Messages are OpenAI-style dicts. Tool calls are `{"id", "name", "arguments": dict}`.
- Tool **errors are data**: a failed or denied tool call becomes a tool message whose content starts with `"error:"`.
  Only programmer errors and `SimulatedCrash` propagate.
- Every public class has a docstring stating its spec. Read it before you read the test.
- Tests for async code use `asyncio.run(...)` (no pytest plugin needed).

## Decision log

Record design changes here, e.g.:
- *2026-12-18: `prodkit` is a separate package and doesn't import `agentkit`, so Stage 4 milestones can be verified on their own. The capstone does the integration.*
