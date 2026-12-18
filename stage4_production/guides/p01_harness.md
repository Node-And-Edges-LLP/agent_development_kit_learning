# S4-P01 · Production Agent Harness

**Implement:** `src/prodkit/harness.py` · **Tests:** `uv run pytest -m p1` · **Deepens:** M17, S2-M4, S2-M10
**Concepts:** agent harness engineering (#1): execution lifecycle, middleware, hooks, interceptors, runtime policies · human-in-the-loop hooks (#14)

## 🎯 Objectives
- Separate the **loop** (S2-M4) from the **harness**: the lifecycle and extension points that every production concern plugs into.
- Build an onion middleware stack that can observe, short-circuit, rewrite or halt model and tool calls.
- Express runtime policies (tool allow/deny/ask, token budgets, timing) as middleware rather than if-statements in the loop.

## 🧠 Theory
Your S2-M4 `Agent.run` hard-codes guards and events. In production, every team bolts on more: tracing, PII redaction, approvals, budgets,
caching, kill switches. Harnesses solve this with **lifecycle hooks**. Each is a pure function of the context, and each can be tested on its own:

| Harness | Mechanism (verified 2026-12-18) |
|---|---|
| LangChain v1 ([docs](https://docs.langchain.com/oss/python/langchain/middleware/custom)) | `before_agent`, `before_model`, `after_model`, `after_agent` + wrap-style `wrap_model_call`, `wrap_tool_call` |
| Claude Agent SDK ([hooks](https://code.claude.com/docs/en/agent-sdk/hooks)) | `PreToolUse` returns `permissionDecision` allow / deny / ask / defer and can rewrite input (`updatedInput`); PostToolUse, PreCompact, Stop, … |
| OpenAI Agents SDK ([docs](https://openai.github.io/openai-agents-python/)) | input/output guardrails, tracing processors, sessions, human-in-the-loop |

**Onion vs. hooks.** A *wrap* hook gets `call_next`, so it can run code before **and** after the call, skip it (cache hit, deny),
retry it, or change its input or output. With the first middleware outermost, ordering becomes a design decision:
put the kill switch outside tracing, put tracing outside caching, and so on. *Hook order is policy.*

**Errors are data, crashes are not.** A tool exception becomes an observation, so the model can recover. A `SimulatedCrash` (a BaseException) must escape, because a
dead process can't "handle" its own death. That boundary is what P04 builds on.

A survey reportedly frames harnesses as seven layers (Execution, Tooling, Context, Lifecycle, Observability, Verification, Governance).
⚠️ That is **unverified**: see the research note. It's still a useful checklist, and Stage 4 covers each layer in some module.

## 🛠️ Build
`Harness.run`, `Harness.emit`, `ToolPolicy` (deny beats allow, allow beats ask; ask with no approver fails closed), `TokenBudget`, `StepTimer`.
Read the module docstring for the event order and the onion order. Hint: build the chain once per call, using `functools.reduce` over the reversed middleware list.

## 🔌 Production integration
1. Write `adapt(agentkit_llm)`, a ≤ 10-line function from your S2 `OpenAICompatLLM.generate(messages)` to the prodkit wire contract
   (`{"content", "tool_calls", "usage"}`). Plain `@tool` functions already work as `tools={name: fn}`.
2. Port your S2-M10 guards to middleware (`wrap_model` for input/output guards, `wrap_tool` for permissions).
3. Run S3-01 (docs Q&A) through the `Harness` with `ToolPolicy` + `TokenBudget` and compare its traces with the plain `Agent`.

## 💥 Failure drill
Write a `ChaosMiddleware(p)` that randomly raises `TransientError` from `wrap_tool` and `wrap_model`. Run 20 tasks at p = 0.2.
Journal: which failures did the model recover from (observations), and which ended the run (model errors)? Which belong in P05 (retry) instead?

## 🔍 Compare with
LangChain middleware, Claude Agent SDK hooks, OpenAI Agents SDK guardrails, ASGI/WSGI middleware (the same onion pattern on the web).

## 🤔 Reflect
1. Why are denials returned to the model as observations instead of raising? When would you rather halt?
2. Where should a response cache sit relative to `TokenBudget`, and why does the harness count usage at the *innermost* layer?
3. Which of S2-M4's `Agent` responsibilities would you now move into middleware?
