# Research note: Production agent engineering (Stage 4)

> **Last verified:** 2026-12-18 · **Status:** current · **Feeds:** Stage 4 **P01–P12** (`stage4_production/`)
> **Origin:** a learner-supplied proposal ("Essential production-level AI agent concepts to add": 22 concepts
> consolidated into 12 modules). Every source and claim was checked against primary sources on 2026-12-18.
> Corrections are marked ⚠️. Where only a secondary source or a search snippet was available, the claim says **unverified**.

## 1. What the proposal got right, and what we changed

The proposal had two core ideas, and we adopted both:
- Production engineering should **deepen** concepts already in Stages 1–3 rather than repeat them.
- Every module should follow **Theory → From-scratch implementation → Specification tests → Production integration → Failure simulation**.

It also suggested consolidating the 22 concepts into 12 modules, and we kept those 12 modules (P01–P12).
Here is how the 22 concepts map onto them:

| # | Concept | Module | Already introduced in |
|---|---|---|---|
| 1 | Agent harness engineering | P01 | M17 (harnesses), S2-M4 (loop), S2-M10 (hooks) |
| 2 | Context engineering | P02 | M04, S2-M2 |
| 3 | Asynchronous execution | P03 | S2-M3 (parallel tool calls) |
| 4 | Durable execution | P04 | M16, S2-M12 (graph checkpoints) |
| 5 | Fault tolerance | P05 | M15, S2-M1 (`RetryPolicy`) |
| 6 | State management | P04 | S2-M12 |
| 7 | Reliable tool execution | P05 | S2-M3 (validation, errors as data) |
| 8 | Agent security | P07 | M15, S2-M10 |
| 9 | Agent identity & authorization | P07 | S2-M10 (`PermissionPolicy`) |
| 10 | Advanced agent evaluation | P08 | M11, S2-M8, S3-08 |
| 11 | Agent observability | P09 | M15, S2-M7 |
| 12 | Model gateway engineering | P06 | S2-M1 |
| 13 | Cost & latency optimization | P06 | M02, S2-M7 (`cost_usd`) |
| 14 | Human-in-the-loop engineering | P01 (approval hooks), P04 (persistent approvals), P07 (risk-based autonomy) | M16, S2-M12 (interrupts) |
| 15 | Advanced memory engineering | P02 | M05, S2-M2 |
| 16 | Distributed agent orchestration | P10 | M12, S2-M9 |
| 17 | Production MCP & A2A | P10 | M08, M12, S2-M6 |
| 18 | Multi-tenancy | P07 (data boundaries), P11 (quotas, isolation) | none |
| 19 | Deployment & serving | P11 | none |
| 20 | AgentOps & lifecycle | P09 | S3-08 |
| 21 | Agent reliability engineering | P11 | none |
| 22 | Agent governance | P07 | none |

⚠️ **The "Critical / High" priorities are the proposal author's own judgement.** None of the cited sources ranks these
concepts, and the proposal says so itself. We kept the module order but don't present the ranking as sourced.

## 2. Verification of the proposal's five references

| Proposal says | Verified | Notes |
|---|---|---|
| *Agent Harness Engineering: A Survey*, OpenReview `eONq7FdiHa`, "seven architectural layers" | ⚠️ **unverified** | The OpenReview PDF and forum pages return a browser-verification wall to automated fetches. A secondary page ([agentic-ai.readthedocs.io](https://agentic-ai.readthedocs.io/en/latest/AgentHarness/llm-harness-survey/)) describes a paper with this title as a **TMLR submission** (so **not yet accepted**), under a *different* OpenReview ID (`3hXEPbG0dh`), with seven layers: **Execution, Tooling, Context, Lifecycle, Observability, Verification, Governance**. Open it in a browser before citing it. Don't confuse it with *Agent Harness for Large Language Model Agents: A Survey* (Meng et al., arXiv:2605.29682, six components), also unverified. |
| Google, *A Framework for Production-Ready Agents* ([PDF](https://services.google.com/fh/files/misc/gfs_aiagentguide.pdf)) | ✅ ⚠️ title wrong | The document is **"Startup guide to AI agents: technical deep-dive into code-first development"** (Google Cloud, undated; mentions ADK, so a 2026 edition). "A framework for production-ready agents" is the subtitle of **Chapter 6, "Manage in production with AgentOps"**. AgentOps "adapts the principles of DevOps, MLOps, and DataOps" to agents. It lists **four layers of agent evaluation**: component (deterministic unit tests), trajectory ("the most critical layer"), outcome (semantic and factual correctness, LLM-as-judge + human), and system-level monitoring (OpenTelemetry). Feeds P08, P09. |
| Google SRE, *AI Engineering for Reliable Operations* ([page](https://sre.google/resources/practices-and-processes/ai-engineering-reliable-operations/)) | ✅ ⚠️ title | The real title is **"AI in SRE: How Google is Engineering the Future of Reliable Operations"** (Papapanagiotou, Malesevic, Heiser, Meshenberg; **undated**). Agent principals need "unique, machine-distinguishable identities separate from human principals", with just-in-time least-privilege access. A **progressive-autonomy** ladder runs from L0 (manual) to L4 (full autonomy), and moving up requires human-verified "Golden" evals. **Deterministic safety:** safe tools only, mandatory dry-run for blast radius, and a control plane that can downgrade an L3 request to L2 (a human). Agent-specific rate limits and circuit breakers. "Red Button" pause/revoke controls. Feeds P05, P07. |
| Datadog, *State of AI Engineering* ([page](https://www.datadoghq.com/state-of-ai-engineering/)) | ✅ (undated) | Data runs through March 2026. In Feb 2026, 5% of LLM spans errored and **60% of those errors were rate limits**. System prompts are **69% of input tokens**, yet only **28%** of LLM call spans showed cache reads. **>70%** of organisations use three or more models. Feeds P05, P06. |
| NIST AI RMF ([AI 100-1](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf)) | ✅ | AI RMF 1.0, released 26 Jan 2023. Four functions: **Govern, Map, Measure, Manage**. Also relevant: [NIST AI 600-1](https://www.nist.gov/publications/artificial-intelligence-risk-management-framework-generative-artificial-intelligence) *Generative AI Profile* (26 Jul 2024), and the [CAISI AI Agent Standards Initiative](https://www.nist.gov/caisi/ai-agent-standards-initiative) (announced 17 Feb 2026: standards, protocols, research on agent identity and security; an NCCoE concept paper on agent identity and authorization). Feeds P07. |

## 3. Primary sources per module

### P01 Harness: lifecycle, middleware, hooks, runtime policies
- **LangChain v1 middleware** ([docs](https://docs.langchain.com/oss/python/langchain/middleware/custom), `langchain` 1.7.0): node hooks `before_agent`, `before_model`, `after_model`, `after_agent`, and wrap hooks `wrap_model_call`, `wrap_tool_call`. Built-ins include summarization, human-in-the-loop, tool retry, model fallback, call limits and PII.
- **Claude Agent SDK hooks** ([docs](https://code.claude.com/docs/en/agent-sdk/hooks), `claude-agent-sdk` 0.2.199): PreToolUse, PostToolUse, PostToolUseFailure, UserPromptSubmit, Stop, SubagentStart/Stop, PreCompact, PermissionRequest, Notification. A PreToolUse hook returns `permissionDecision` = allow / deny / ask / defer and can rewrite input (`updatedInput`).
- **OpenAI Agents SDK** ([docs](https://openai.github.io/openai-agents-python/), `openai-agents` 0.27.0): input and output guardrails, sessions, tracing, human-in-the-loop.
- Anthropic, *[Building effective agents](https://www.anthropic.com/engineering/building-effective-agents)* (19 Dec 2024): workflows vs agents.

### P02 Context & memory
- Anthropic, *[Effective context engineering for AI agents](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)* (29 Sep 2025): compaction, structured note-taking, sub-agent architectures that return condensed summaries, just-in-time retrieval, and **context rot**.
- Chroma, *[Context Rot](https://www.trychroma.com/research/context-rot)* (14 Jul 2025): 18 models, performance drops as input length grows, even on simple tasks.
- Liu et al., *Lost in the Middle*, [arXiv:2307.03172](https://arxiv.org/abs/2307.03172) (TACL): accuracy is best when the relevant information is at the start or end of the context.
- Park et al., *Generative Agents*, [arXiv:2304.03442](https://arxiv.org/abs/2304.03442) §4.1: retrieval score = recency + importance + relevance, each min-max normalised. Recency decays by 0.995 per game hour since last retrieval. Importance is an LLM-rated 1–10.
- Mem0, [arXiv:2504.19413](https://arxiv.org/abs/2504.19413): an LLM chooses **ADD / UPDATE / DELETE / NOOP** against similar existing memories. MemGPT, [arXiv:2310.08560](https://arxiv.org/abs/2310.08560): OS-style memory tiers. A-MEM, [arXiv:2502.12110](https://arxiv.org/abs/2502.12110) (NeurIPS 2025): Zettelkasten notes and memory evolution.

### P03 Async runtime
- Python [asyncio tasks](https://docs.python.org/3/library/asyncio-task.html): `TaskGroup` and `asyncio.timeout()` were added in 3.11. In a TaskGroup the first failing child cancels its siblings and errors surface as an `ExceptionGroup`. [Queues](https://docs.python.org/3/library/asyncio-queue.html): with `maxsize > 0`, `put()` blocks (backpressure) and `put_nowait()` raises `QueueFull`. `Queue.shutdown()` was added in 3.13.
- Dean & Barroso, *The Tail at Scale*, CACM 2013: hedged requests (cited from the paper, not re-fetched).

### P04 Durable execution & state
- **Temporal** ([workflows](https://docs.temporal.io/workflows)): durable execution resumes after failure by **replaying the event history**. Workflow code must be **deterministic** (no wall clock, randomness or direct I/O); side effects go in Activities, whose recorded results are reused on replay.
- **LangGraph** [`Durability`](https://reference.langchain.com/python/langgraph/types/Durability): `sync` / `async` / `exit` persistence modes, with checkpointers keyed by `thread_id` ([persistence](https://docs.langchain.com/oss/python/langgraph/persistence)).
- Fowler, *[Event Sourcing](https://martinfowler.com/eaaDev/EventSourcing.html)* (2005); Azure *[Event Sourcing pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/event-sourcing)*: optimistic concurrency on append, snapshots, versioned and upcast events, idempotent consumers.

### P05 Fault tolerance & reliable tools
- Brooker, *[Exponential Backoff And Jitter](https://aws.amazon.com/blogs/architecture/exponential-backoff-and-jitter/)* (AWS, 2015). The *full jitter* formula `random(0, min(cap, base·2^attempt))` is ⚠️ partially verified: the article body didn't load, but the formula matches multiple sources.
- Brooker, *[Timeouts, retries, and backoff with jitter](https://builder.aws.com/content/3EumjoZascWd1oZiEgL8ORlv3qE/timeouts-retries-and-backoff-with-jitter)* (Builders' Library): retry at **one** layer (3 retries across 5 layers = 243× load), and limit retries with a token bucket.
- Google SRE book, *[Handling Overload](https://sre.google/sre-book/handling-overload/)*: at most 3 attempts per request, and a per-client retry budget of retries < 10% of requests. *[Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/)*: load shedding, graceful degradation, deadline propagation.
- Fowler, *[CircuitBreaker](https://martinfowler.com/bliki/CircuitBreaker.html)* (2014); Azure *[Circuit Breaker pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/circuit-breaker)*: closed / open / half-open.
- Stripe, *[Idempotent requests](https://docs.stripe.com/api/idempotent_requests)*: the first result is saved and replayed, *including 500s*. Reusing a key with different parameters is an error. Keys are pruned after 24 h.
- Garcia-Molina & Salem, *Sagas*, SIGMOD 1987: compensating transactions.

### P06 Gateway, cost & latency
- Anthropic [prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching): TTL is 5 min by default, or 1 h. Cache writes cost 1.25× base input (5 min) or 2× (1 h). Reads cost 0.1× base on most models (lower on the newest ones). The minimum cacheable prefix depends on the model (512–4,096 tokens).
- OpenAI [prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching): automatic, with a 1,024-token minimum on GPT-5.6+. ⚠️ Cache writes are **no longer free** on GPT-5.6+ (1.25× for 30 min, 2.5× for 12 h), so older "free automatic caching" claims are outdated.
- FrugalGPT, [arXiv:2305.05176](https://arxiv.org/abs/2305.05176): an LLM cascade that matches GPT-4 at up to 98% lower cost. RouteLLM, [arXiv:2406.18665](https://arxiv.org/abs/2406.18665): strong/weak routing, more than 2× cost reduction in some settings.
- Semantic-cache risk: *Key Collision Attack on LLM Semantic Caching*, [arXiv:2601.23088](https://arxiv.org/abs/2601.23088) (Jan 2026): semantic caches have no collision resistance, so crafted queries can cause false hits. The hit-rate figure differs between versions, so we don't quote it.
- Gateway examples (not dependencies): [LiteLLM reliability](https://docs.litellm.ai/docs/proxy/reliability) (fallbacks, cooldowns), [OpenRouter fallbacks](https://openrouter.ai/docs/guides/routing/model-fallbacks.md).

### P07 Security, identity, governance
- OWASP **Top 10 for LLM Applications**: ⚠️ the **[2026 edition](https://genai.owasp.org/resource/owasp-genai-llm-top-10-2026/)** (published 4 Aug 2026, checked 2026-12-21) replaces the [2025 list](https://genai.owasp.org/llm-top-10/) (LLM01 Prompt Injection … LLM10 Unbounded Consumption) and updates the ordering and scope, so cite items as `LLMxx:2026`. Also OWASP **[Top 10 for Agentic Applications for 2026](https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/)** (9 Dec 2025): ASI01 Agent Goal Hijack, ASI02 Tool Misuse, ASI03 Identity & Privilege Abuse, ASI04 Agentic Supply Chain, ASI05 Unexpected Code Execution, ASI06 Memory & Context Poisoning, ASI07 Insecure Inter-Agent Communication, ASI08 Cascading Failures, ASI09 Human-Agent Trust Exploitation, ASI10 Rogue Agents.
- Willison, *[The lethal trifecta](https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/)* (16 Jun 2025): private data + untrusted content + external communication. Meta, *[Agents Rule of Two](https://ai.meta.com/blog/practical-ai-agent-security/)* (31 Oct 2025): within a session, satisfy at most two of [A] untrusted input, [B] sensitive data or systems, [C] state change or external communication.
- CaMeL, *Defeating Prompt Injections by Design*, [arXiv:2503.18813](https://arxiv.org/abs/2503.18813): a privileged LLM plans and a quarantined LLM parses untrusted data, with per-value capabilities and policies checked before each tool call. It solves 77% of AgentDojo tasks with provable security, against 84% undefended.
- Beurer-Kellner et al., [arXiv:2506.08837](https://arxiv.org/abs/2506.08837): six patterns: **Action-Selector, Plan-Then-Execute, LLM Map-Reduce, Dual LLM, Code-Then-Execute, Context-Minimization**.
- AgentDojo, [arXiv:2406.13352](https://arxiv.org/abs/2406.13352): 97 tasks and 629 injection test cases (NeurIPS venue unverified).
- Invariant Labs, *[Tool Poisoning Attacks](https://invariantlabs.ai/blog/mcp-security-notification-tool-poisoning-attacks)* (1 Apr 2025): hidden instructions in tool descriptions and "rug pulls". Fix: show full descriptions and pin them by hash.
- **MCP authorization, spec [2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization):** OAuth 2.1; RFC 9728 protected resource metadata (MUST); RFC 8707 `resource` parameter (MUST); tokens must be audience-bound and **no token passthrough**. Dynamic Client Registration is now MAY and deprecated in favour of Client ID Metadata Documents.
- Identity: OpenID Foundation, *[Identity Management for Agentic AI](https://openid.net/new-whitepaper-tackles-ai-agent-identity-challenges/)* (7 Oct 2025; content partly from snippets). IETF [draft-ietf-wimse-aims](https://datatracker.ietf.org/doc/draft-ietf-wimse-aims/) (a draft, not an RFC). [Microsoft Entra Agent ID](https://learn.microsoft.com/en-us/entra/agent-id/whats-new-agent-id) (GA, exact date unverified). [SPIFFE](https://spiffe.io/docs/latest/spiffe-about/overview/) workload identity.
- Sandboxing: Anthropic, *[Beyond permission prompts](https://www.anthropic.com/engineering/claude-code-sandboxing)* (20 Oct 2025): filesystem and network isolation (bubblewrap / Seatbelt), 84% fewer prompts. [gVisor](https://gvisor.dev/docs/), [Firecracker](https://firecracker-microvm.github.io/).
- Governance: **EU AI Act**. In force 1 Aug 2024; prohibitions from 2 Feb 2025; GPAI from 2 Aug 2025; generally applicable from 2 Aug 2026. ⚠️ The **Digital Omnibus on AI** (Regulation (EU) 2026/1744, in force 27 Jul 2026) **moved high-risk obligations** to 2 Dec 2027 (Annex III) and 2 Aug 2028 (Annex I) ([EP legislative train](https://www.europarl.europa.eu/legislative-train/package-digital-package/file-digital-omnibus-on-ai)). [ISO/IEC 42001:2023](https://www.iso.org/standard/42001): AI management system.

### P08 Evaluation
- τ-bench, [arXiv:2406.12045](https://arxiv.org/abs/2406.12045): **pass^k** reliability across k trials. GPT-4o's retail pass^8 is below 25%.
- Anthropic, *[Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)* (9 Jan 2026): defines task, trial, grader, **outcome** (the final environment state, not the agent's claim) and transcript. It names code, model and human graders. pass@k = P(at least one success in k); pass^k = P(all k succeed); for example, 75% per trial gives ≈42% at k=3.
- Chen et al. 2021 (Codex), [arXiv:2107.03374](https://arxiv.org/abs/2107.03374): the unbiased pass@k estimator.
- Cemri et al., *Why Do Multi-Agent LLM Systems Fail?*, [arXiv:2503.13657](https://arxiv.org/abs/2503.13657): MAST, with 14 failure modes in 3 categories (system design, inter-agent misalignment, task verification).

### P09 Observability & AgentOps
- ⚠️ **OpenTelemetry GenAI semantic conventions have moved** to [open-telemetry/semantic-conventions-genai](https://github.com/open-telemetry/semantic-conventions-genai) (first release v0.1.0). Their status is **Development**, not stable. Operation names such as `invoke_agent`, `execute_tool`, `chat` and attributes `gen_ai.*` are partly verified, so treat names as subject to change.
- W3C *[Trace Context](https://www.w3.org/TR/trace-context/)*: `traceparent` header.
- SRE workbook *[Canarying Releases](https://sre.google/workbook/canarying-releases/)*: "a partial and time-limited deployment of a change", compared against a control group, not before vs after.

### P10 Distributed, MCP & A2A
- ⚠️ **The current MCP revision is [2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/changelog)**, not 2025-11-25. The protocol is now **stateless**: no initialize handshake and no `Mcp-Session-Id`. Every request is its own POST, answered with JSON or a request-scoped SSE stream. `server/discover` is required. New headers are `MCP-Protocol-Version`, `Mcp-Method` and `Mcp-Name`. Servers MUST validate `Origin`. Long-running **tasks** moved to an official extension (`io.modelcontextprotocol/tasks`). Roots, Sampling and Logging are deprecated. `traceparent` goes in `_meta`.
- **A2A [1.0.0](https://a2a-protocol.org/latest/specification/)**: Agent Card at `/.well-known/agent-card.json`; JSON-RPC, gRPC and HTTP+JSON bindings; task states submitted, working, input-required, auth-required, completed, failed, canceled, rejected. Governed by the Linux Foundation, now joining the Agentic AI Foundation (AAIF).
- [JSON-RPC 2.0](https://www.jsonrpc.org/specification) error codes.

### P11 Deployment, scaling, reliability
- WHATWG HTML [§9.2 Server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html): `text/event-stream`, `event` / `data` / `id` / `retry` fields, `Last-Event-ID`, `:` comment keep-alives.
- SRE book *[Service Level Objectives](https://sre.google/sre-book/service-level-objectives/)*; workbook *[Implementing SLOs](https://sre.google/workbook/implementing-slos/)*: error budget = 1 − SLO (99.9% over 3M requests allows 3,000 errors). Workbook *Alerting on SLOs*: multiwindow, multi-burn-rate alerts (cited from the workbook, not re-fetched).
- *[Principles of Chaos Engineering](https://principlesofchaos.org/)*: steady state → hypothesis → inject real-world events → try to disprove; minimise blast radius.
- Anthropic [rate limits](https://platform.claude.com/docs/en/api/rate-limits): token bucket, 429 with `retry-after`.

## 4. Open questions to re-check (next review ≤ 2027-03-18)

- [ ] Open the *Agent Harness Engineering* survey on OpenReview in a browser: real ID, authors, acceptance status, layer names.
- [ ] OTel GenAI semconv: has it reached a stable release? Have span and attribute names changed?
- [ ] MCP: is there a revision after 2026-07-28? Has the tasks extension stabilised?
- [ ] A2A: is there a release after 1.0.x? Is the AAIF move complete?
- [ ] OWASP Agentic Top 10: the full ASI02 wording from the PDF.
- [ ] Prompt-caching prices and TTLs: vendors change these often.
- [ ] A fetched NIST AI RMF page mentioned a December 2026 draft RMF revision. Confirm it in a browser before teaching it.
