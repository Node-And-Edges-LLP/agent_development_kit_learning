# Research note: Agentic loop patterns

> **Last verified:** 2026-12-17 · **Status:** current · **Feeds:** Stage 1 **M16**, Stage 2 **S2-M12**
> **Origin:** the learner's own research (secondary blog sources), checked against primary papers and docs.
> Corrections made during verification are marked ⚠️.

The field has split into two families of loops:
- **Production loops:** bounded, predictable and cheap. They're built for reliability, latency and cost.
- **Research loops:** spend more compute at inference time on search, self-improvement and code-as-action.

## 1. Production loops

Used in frameworks such as LangGraph, OpenAI Agents SDK, Claude Agent SDK, Google ADK and Pydantic AI.

| Loop | Shape | Use when | In this repo |
|---|---|---|---|
| **ReAct** | Thought → Action → Observation → repeat | the next step depends on the last tool result (exploration, troubleshooting, RAG) | M09, S2-M5 |
| **Plan-and-Execute + Replanning** | Planner makes a list or DAG → Executor runs steps → Replanner revises *only* on error or new info | long tasks: less reasoning drift, independent steps can run in parallel | M16, S2-M12 (M09 has basic PlanAndSolve) |
| **Evaluator-Optimizer** (generator-critic) | generate → evaluate (tests or rubric) → revise until a threshold or max rounds | code, SQL, extraction, compliance work where quality is checkable | M16, S2-M12 |
| **Orchestrator-Worker** (supervisor) | coordinator splits the task → sub-agents each run their own loop → coordinator combines results | complex tasks that decompose | M12, S2-M9 |
| **State-machine / graph loops** | explicit nodes and edges (cycles allowed), conditional routing, checkpoints, human approval gates before irreversible actions | you need control, resumability and auditability | M16, S2-M12 |
| **Event-driven / background loops** | wake on a schedule, webhook or CI status → check a condition → act or sleep | monitoring PRs, builds, queues; "keep going until X is true" | M16 |

⚠️ *Claude Code examples, corrected:* `/loop` re-runs a prompt on a time interval, or at a pace the model picks. `/goal` sets a **completion condition**; after each turn a small fast model checks whether it holds, and Claude keeps working until it does. That makes `/goal` a worker + evaluator loop, not a cron loop. ([docs](https://code.claude.com/docs/en/goal), [changelog](https://claude.com/changelog/claude-code-goal-command))

## 2. Research loops (primary sources)

| Loop | Paper | Core mechanism | In this repo |
|---|---|---|---|
| ReAct | Yao et al., 2022, [arXiv:2210.03629](https://arxiv.org/abs/2210.03629) | interleave reasoning traces with tool actions | M09 |
| Reflexion | Shinn et al., 2023, [arXiv:2303.11366](https://arxiv.org/abs/2303.11366) | after a failed **trial**, write a verbal self-critique to episodic memory and retry with it. No weight updates | M16 (cross-trial), M09 (in-run variant) |
| CodeAct | Wang et al., ICML 2024, [arXiv:2402.01030](https://arxiv.org/abs/2402.01030) | actions are executable Python, not JSON. Run in a sandbox, read stdout/stderr, iterate. Reports up to 20% higher success with fewer actions | M16 |
| Tree of Thoughts | Yao et al., 2023, [arXiv:2305.10601](https://arxiv.org/abs/2305.10601) | branch candidate thoughts, evaluate, search with BFS/DFS and backtracking | M03 / M09 stretch, M16 |
| LATS | Zhou et al., 2023, [arXiv:2310.04406](https://arxiv.org/abs/2310.04406) | Monte Carlo Tree Search over agent actions. The LLM is policy, value function and reflector, with environment feedback | M16 (concept + simplified search) |
| Plan-and-Solve | Wang et al., 2023, [arXiv:2305.04091](https://arxiv.org/abs/2305.04091) | ⚠️ a **zero-shot prompting** method: "devise a plan, then carry it out". No tools | M03/M09 |
| ReWOO | Xu et al., 2023, [arXiv:2305.18323](https://arxiv.org/abs/2305.18323) | Planner writes the whole tool plan up front with evidence variables (`#E1 = Search[...]`, `#E2 = Calc[#E1]`), Worker runs it, Solver answers. Reports about 5× fewer tokens on HotpotQA | M16, S2-M12 |
| Voyager | Wang et al., 2023, [arXiv:2305.16291](https://arxiv.org/abs/2305.16291) | automatic curriculum: propose task → write code → run and verify → save working code to a **skill library** for reuse | M16 (skill-library loop) |
| CoALA | Sumers et al., 2023, [arXiv:2309.02427](https://arxiv.org/abs/2309.02427) | a framework, not a loop: working memory + episodic / semantic / procedural long-term memory + a decision cycle (retrieve → reason/plan → act) | M16 (mapping exercise) |
| Test-time compute / "System-2" | DeepSeek-R1, 2025, [arXiv:2501.12948](https://arxiv.org/abs/2501.12948); OpenAI o-series | the search-and-verify loop happens *inside* the model's chain of thought, learned with RL (DeepSeek-R1 uses GRPO). ⚠️ OpenAI hasn't published o1/o3 training details | M03 |
| Darwin Gödel Machine | Zhang, Hu, Lu, Lange, Clune, 2025 (ICLR 2026), [arXiv:2505.22954](https://arxiv.org/abs/2505.22954) | a coding agent edits its **own** scaffold code, benchmarks each variant, keeps an archive of improving agents (open-ended evolution). Run in sandboxes with human oversight | M16 (concept) |

## 3. Trade-offs

| Dimension | Production (ReAct, Plan-Execute, Graph) | Research (LATS, Voyager, self-evolving) |
|---|---|---|
| Control flow | deterministic state machines, strict iteration caps | open-ended tree search, MCTS, evolution |
| Cost & latency | optimised: prompt caching, parallel calls, small executor models | high: many rollouts and backtracking per query |
| Failure handling | fallback parsers, schema validation, human approval gates | verbal reinforcement in memory, backtracking |

## Open questions to re-check at the next review
- Have graph/state-machine runtimes converged on a standard checkpoint format?
- Are CodeAct-style agents (code as action) replacing JSON tool calling in mainstream SDKs?
- New self-improving agent results after the DGM?

## Sources
Primary papers and docs are linked inline. The original secondary sources from the learner's research: futureagi.com, towardsai.net,
augmentcode.com, uvik.net, sitepoint.com, cloudsoftsol.com, apamastery.com, aibuilderclub.com, explainx.ai (2026 blog posts).
