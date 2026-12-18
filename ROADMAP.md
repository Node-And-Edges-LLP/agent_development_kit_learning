# 🗺️ Learning Roadmap: Build an Agentic SDK from Scratch

> **Goal:** Learn how AI agents work under the hood by **building them**.
> We follow *An Illustrated Guide to AI Agents* (Grootendorst & Alammar) and its `TinyAgent`. We add
> the topics from the [roadmap.sh AI Agents roadmap](docs/refs/ai-agents.pdf) that the book doesn't cover.

```
 STAGE 1 · FOUNDATIONS            STAGE 2 · THE SDK                 STAGE 3 · REAL AGENTS
 (notebooks, scrappy, fast)  ──▶  (package, tested, designed)  ──▶  (apps built on our SDK)
 stage1_foundations/              stage2_sdk/  → `agentkit`         stage3_agents/
 builds a prototype `tiny/`       re-engineers `tiny/` properly     single · multi · specialized
                                                                          │
                                                                          ▼
                                                    STAGE 4 · PRODUCTION
                                                    (operate it for real)
                                                    stage4_production/ → `prodkit`
                                                    harness · durability · security · evals · ops · serving
```

Each stage has a different job:

| Stage | You are… | Optimise for | Output | "Done" means |
|---|---|---|---|---|
| **1. Foundations** | a student | understanding | 19 notebooks plus a throwaway prototype package `stage1_foundations/tiny/` | every notebook's checks are green ✅ |
| **2. SDK** | a library engineer | design, correctness, ergonomics | the `agentkit` package with tests | `pytest -m mN` is green for each milestone |
| **3. Agents** | an application engineer | solving real problems | 8 agents built **only** on `agentkit` | acceptance criteria + eval set pass |
| **4. Production** | a production / platform engineer | reliability, security, operability | `prodkit` (11 modules) + a productionized Stage 3 agent | `pytest -m pN` green + capstone game day passed |

Progress is tracked in [PROGRESS.md](PROGRESS.md). Run `uv run python scripts/progress.py` to see where you are.

---

## Stage 1: Foundations (notebooks)

Every notebook follows the same rhythm:

1. **🎯 Objectives**: what you'll be able to do afterwards.
2. **🧠 Concepts**: short explanations, in our own words.
3. **📖 Read**: which book chapter and reference notebook to look at (`docs/refs/illustrated-guide-to-ai-agents/`).
4. **🛠️ Build**: `TODO` exercises. Core pieces are written to `tiny/*.py` with `%%writefile`, so later notebooks can import them.
5. **✅ Check**: offline checks using a `ScriptedLLM` (no model needed), plus a live run against your real LLM.
6. **🤔 Reflect**: questions to answer in your [learning journal](docs/notes/).
7. **🏁 Complete**: `complete("Mxx")` ticks the module in PROGRESS.md when all checks pass.

| # | Module | Book | roadmap.sh topics | You build (`tiny/…`) |
|---|---|---|---|---|
| M00 | Setup & your first raw LLM call | Ch2 (engines) | Prerequisites · REST APIs · Open/closed models | a raw `urllib` chat call |
| M01 | Anatomy of an agent | Ch1 | AI Agents 101 · Agent loop (perceive→reason→act→observe) | `agent.py` skeleton, a toy rule-based agent |
| M02 | The brain: LLM wrapper | Ch2 | Tokenization · Context windows · Pricing · **Generation controls** · **Streaming** | `llm.py` (`Response`, `LLM`), `trajectory.py` |
| M02b | Inside the LLM *([research note](docs/research/llm-internals.md))* | Ch2 theory · bonus Gemma 4 | **Transformers · Tokenization (BPE) · Attention variants · Sampling (temperature/top-p) · MoE · SFT/RLHF/DPO/GRPO · Open vs closed models · Fine-tuning vs prompting** | `internals.py` |
| M03 | Reasoning strategies | Ch3 | CoT · Reasoning vs standard models · 🆕 Chain of Draft · Least-to-most · Tool-integrated reasoning · Process reward models | `reasoning.py` (zero-shot CoT, self-consistency, best-of-N, 🆕 chain-of-draft, least-to-most, TIR, PRM verifier) |
| M04 | Short-term memory | Ch4 | Short-term memory · Summarization/compression · Forgetting | `memory.py` (`Memory`, `TrimmingMemory`, `SummarizationMemory`) |
| M05 | Long-term memory & RAG | Ch4 (LTM) | Embeddings · Vector search · RAG · Episodic vs semantic | `rag.py` (`EmbeddingModel`, `VectorStore`, `RAGMemory`, chunking, 🆕 MMR) |
| M06 | Tools (prompt-based) | Ch5 | Tool definition · I/O schema · **Error handling** | `tools.py` (`Tools`: registry, parse, execute, observe) |
| M07 | Native function calling | Ch5 (native) | LLM-native function calling · Input/output schema | `native_tools.py` (`tool_to_schema`, `NativeTools`) |
| M08 | Model Context Protocol | Ch5 (MCP) | MCP hosts / clients / servers · Deployment modes | an MCP server + `MCPTools` adapter |
| M09 | Planning & autonomy | Ch6 | ReAct · Planner-executor · Reflection · *DAG / Tree-of-Thought (stretch)* | `planning.py` (`ReAct`, `NativeReAct`, `PlanAndSolve`, `Reflexion`), autonomous loop |
| M10 | Skills | Ch5/6 (skills) | Prompt engineering · Progressive context | `skills.py` (`Skills`, `SKILL.md` loader) |
| M11 | Evaluation | Ch7 | Metrics to track · Unit tests for tools · LLM-as-judge · Human in the loop | `evaluation.py` (`Benchmark`, `Evaluator`, scorers, metrics) |
| M12 | Multi-agent collaboration | Ch8 | Agents as tools · Orchestrator · Router · 🆕 Handoffs · A2A protocol | `multi_agent.py` |
| M13 | Multimodal understanding | Ch9 | Perception / user input | `MultimodalMemory` |
| M14 | Coding agent & CLI | Ch10 | Code execution / REPL · File system access · **Tool sandboxing / permissioning** | `coding_tools.py`, `cli.py` |
| M15 | Production concerns *(beyond the book)* | n/a | **Error & rate-limit handling · Structured logging & tracing · Prompt injection · PII redaction · Guardrails · 🆕 Bias & toxicity · Red-team testing** | `production.py` (retry, tracer, guards, 🆕 toxicity/bias guard, red-team suite) |
| M16 | Agentic loop patterns *(beyond the book, [research note](docs/research/agentic-loops.md))* | Ch6/8 extended | Planner-executor · DAG agents · Tree-of-Thought · Human in the loop · **Plan-and-Execute, Evaluator-Optimizer, graph/state-machine loops, event-driven loops, Reflexion, CodeAct, ReWOO, LATS, Voyager, CoALA, test-time compute, DGM** | `loops.py` |
| M17 | Frameworks & harnesses *(bonus guide, [research note](docs/research/frameworks-and-harnesses.md))* | bonus: Agent Harnesses (Ch10) | **Frameworks (LangChain, LlamaIndex, CrewAI, AutoGen, smolagents…) · OpenAI Assistants API · Observability & eval tools · Use cases** | `framework_port.py` (Pydantic AI port) |

**Stage 1 exit criteria:** all 19 modules ticked. `tiny/` can run an autonomous ReAct agent with memory and
native tools against your local model, and you can explain every line of it.

---

## Stage 2: The `agentkit` SDK

Stage 1 code is supposed to be scrappy: global state, no tests, copy-paste. In Stage 2 we **re-engineer** it
into a real library. The milestones follow the same concepts, now treated as API design.
See [stage2_sdk/DESIGN.md](stage2_sdk/DESIGN.md).

| # | Milestone | Key design questions | Spec tests |
|---|---|---|---|
| S2-M1 | Core types & LLM client | Which types are provider-neutral? How do you test I/O code? Timeouts? | `pytest -m m1` |
| S2-M2 | Memory | One `Memory` protocol, many strategies. Who owns the system prompt? | `pytest -m m2` |
| S2-M3 | Tools | `@tool` decorator, schema from type hints, validation, errors as observations, approval policy | `pytest -m m3` |
| S2-M4 | The Agent loop | Stop conditions, `max_steps`, hooks/events, sync API | `pytest -m m4` |
| S2-M5 | Planners | Strategy pattern: `ReActPlanner`, `NativePlanner`, plan-and-solve, reflection | `pytest -m m5` |
| S2-M6 | Skills & MCP | Progressive disclosure, adapters for external tool sources | `pytest -m m6` |
| S2-M7 | Tracing & trajectories | Event model, JSONL export, token/cost accounting | `pytest -m m7` |
| S2-M8 | Evaluation | Benchmarks, scorers, fresh-agent factories, reports | `pytest -m m8` |
| S2-M9 | Multi-agent | Agent-as-tool, orchestrator, router/handoff | `pytest -m m9` |
| S2-M10 | Guardrails & safety | Input/output guards, tool permissions, sandboxing | `pytest -m m10` |
| S2-M11 | Packaging & DX | Public API, CLI, docs, examples, versioning | `pytest -m m11` |
| S2-M12 | Agentic loop patterns | Graph runtime with checkpoints & interrupts, evaluator-optimizer, plan-execute, ReWOO, CodeAct as a planner | `pytest -m m12` |

**Stage 2 exit criteria:** `uv run pytest` is fully green, the package has a clean public API
(`from agentkit import Agent, tool, ...`), and the examples run against a real model.

---

## Stage 3: Real-world agents (built on `agentkit`)

Rule: **only import `agentkit`** (plus domain libraries). If you need something the SDK can't do, add it
to the SDK (with tests) first. This feedback loop is where the SDK design gets tested for real.

| # | Agent | Type | Exercises SDK features |
|---|---|---|---|
| S3-01 | Docs Q&A assistant (RAG over your own notes) | Single | RAG memory, citations, eval |
| S3-02 | Research assistant (web search + fetch + notes) | Single | Tools, ReAct, summarization memory |
| S3-03 | Data analyst (CSV → answers + charts) | Single | Code execution sandbox, approval |
| S3-04 | Research team (planner → researchers → writer → critic) | Multi | Orchestrator, reflection, tracing |
| S3-05 | Support triage desk (router → specialists → human escalation) | Multi | Router/handoff, guardrails, HITL |
| S3-06 | Coding agent CLI for your repos | Specialized | File tools, tests runner, permissions |
| S3-07 | Log & incident investigator | Specialized | Long inputs, chunking, structured output |
| S3-08 | AgentOps: eval harness for all your agents | Specialized | Evaluation, regression tracking, cost |

**Stage 3 exit criteria:** each agent meets its acceptance criteria and has an eval set with a recorded
baseline pass rate.

---

## Stage 4: Production agent engineering (`prodkit`)

*([research note](docs/research/production-agent-engineering.md), [stage README](stage4_production/README.md))*

Stage 4 deepens concepts you already met (M15, S2-M1/M7/M10/M12, S3-08) to production standard. It doesn't repeat fundamentals.
Every module follows **🧠 Theory → 🛠️ From-scratch implementation → ✅ Spec tests → 🔌 Production integration → 💥 Failure simulation**.
`prodkit` is stdlib-only and talks to models through a tiny wire contract, so each module is testable on its own. The capstone wires it all into your `agentkit` agent.

| # | Module | Concepts (of the 22 in the research note) | Deepens | Spec tests |
|---|---|---|---|---|
| S4-P01 | Production agent harness | harness engineering (lifecycle, middleware, hooks, interceptors, runtime policies) | M17, S2-M4, S2-M10 | `pytest -m p1` |
| S4-P02 | Advanced context & memory engineering | context engineering (budgeting, assembly, compaction, isolation) · memory consolidation, decay, conflicts, provenance | M04, M05, S2-M2 | `pytest -m p2` |
| S4-P03 | Async runtime & concurrency | async tools, parallel execution, cancellation, backpressure | S2-M3 | `pytest -m p3` |
| S4-P04 | Durable execution & state management | checkpointing, pause/resume, crash recovery, replay · event sourcing, versioning, concurrency control · persistent approvals | M16, S2-M12 | `pytest -m p4` |
| S4-P05 | Fault tolerance & reliable tool execution | backoff + jitter, retry budgets, circuit breakers, degradation · idempotency, sagas/compensation | M15, S2-M1, S2-M3 | `pytest -m p5` |
| S4-P06 | Model gateway & performance optimization | routing, fallback, provider abstraction, capability negotiation · caching, cascades, execution budgets | S2-M1, S2-M7 | `pytest -m p6` |
| S4-P07 | Security, identity & governance | prompt-injection defence by design, exfiltration, tool poisoning · RBAC, scoped audience-bound credentials, agent identities, tenant boundaries · audit trails, retention, autonomy levels, kill switches | M15, S2-M10 | `pytest -m p7` |
| S4-P08 | Advanced evaluation & verification | trajectory evaluation, repeated trials (pass@k vs pass^k), regression gates, adversarial testing | M11, S2-M8, S3-08 | `pytest -m p8` |
| S4-P09 | Observability & AgentOps | distributed tracing, structured logging, metrics · versioning, shadow, canary, rollback | M15, S2-M7 | `pytest -m p9` |
| S4-P10 | Distributed agents, MCP & A2A | task queues, worker pools, leases, scheduling · JSON-RPC, A2A Agent Cards & task states, MCP authorization discovery | M08, M12, S2-M6, S2-M9 | `pytest -m p10` |
| S4-P11 | Deployment, scaling & reliability | REST + SSE serving, background jobs, horizontal-scaling readiness, tenant quotas · SLOs/SLIs, burn-rate alerts, load & chaos testing | none (new) | `pytest -m p11` |
| S4-P12 | Enterprise production capstone | all of the above, applied to a Stage 3 agent + game day | Stage 3 | manual (`done S4-P12`) |

**Stage 4 exit criteria:** all `p1`…`p11` tests green, and the capstone passes its production-readiness review and game day.

---

## Suggested pacing (≈ 10–12 weeks at 6–8 h/week for Stages 1–3, plus ≈ 6 weeks for Stage 4)

| Weeks | Focus |
|---|---|
| 1–2 | M00–M05 (LLM, reasoning, memory) |
| 3–4 | M06–M10 (tools, MCP, planning, skills) |
| 5 | M11–M17 (eval, multi-agent, multimodal, coding, production, loop patterns, frameworks) |
| 6–8 | Stage 2 milestones M1–M12 |
| 9–12 | Stage 3: two single agents, one multi-agent system, one specialized agent (do the rest as you like) |
| 13–18 | Stage 4: P01–P05 in order, then P06–P11 by interest, then the P12 capstone |

> 🔄 **This roadmap is a living document.** The field moves fast. New topics are added following
> [docs/guides/updating-the-curriculum.md](docs/guides/updating-the-curriculum.md) and logged in [docs/CHANGELOG.md](docs/CHANGELOG.md).

## How the stages connect

```
tiny/llm.py ───────► agentkit/llm.py ───────► every Stage 3 agent
tiny/memory.py ────► agentkit/memory.py ────► S3-01 (RAG), S3-02 (summaries)
tiny/tools.py ─────► agentkit/tools.py ─────► S3-03, S3-06 (sandboxed tools)
tiny/planning.py ──► agentkit/planning.py ──► S3-04 (plan & reflect)
tiny/multi_agent ──► agentkit/multi_agent ──► S3-04, S3-05
tiny/production ───► agentkit/guardrails ───► S3-05, S3-06
agentkit + Stage 3 ─► prodkit (Stage 4) ────► P12 capstone: a productionized Stage 3 agent
```
