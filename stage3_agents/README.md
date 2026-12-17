# Stage 3: Real-World Agents (built on `agentkit`)

> Stage 1 taught the concepts. Stage 2 turned them into an SDK. Stage 3 checks whether that SDK
> actually holds up when you build real things with it.

## The one rule

**Only `agentkit` + domain libraries.** If an agent needs something the SDK can't do cleanly, improve the SDK
first (`stage2_sdk/`, with a test), then use it. Every project ends with a short note on what changed in the SDK and why.
This feedback loop is the most valuable part of Stage 3.

## Projects

| # | Project | Type | Key lesson |
|---|---|---|---|
| [S3-01](01_single/s3_01_docs_qa/) | Docs Q&A assistant | Single | RAG-as-memory vs RAG-as-tool, citations |
| [S3-02](01_single/s3_02_research_assistant/) | Research assistant | Single | long ReAct runs, context pressure, untrusted web input |
| [S3-03](01_single/s3_03_data_analyst/) | Data analyst | Single | code-as-action, sandboxing, verifying numbers |
| [S3-04](02_multi/s3_04_research_team/) | Research team | Multi | orchestrator-workers, critic loops, linked traces |
| [S3-05](02_multi/s3_05_support_triage/) | Support triage desk | Multi | routing, guardrails, human escalation |
| [S3-06](03_specialized/s3_06_coding_agent/) | Coding agent CLI | Specialized | code tools, permissions, test-driven loops |
| [S3-07](03_specialized/s3_07_log_investigator/) | Log & incident investigator | Specialized | inputs larger than the context, map-reduce, structured output |
| [S3-08](03_specialized/s3_08_agentops/) | AgentOps eval harness | Specialized | baselines, regressions, cost tracking for all agents |

**Suggested order:** S3-01 → S3-03 → S3-04 → S3-06, then the rest. S3-08 is most useful once you have 3–4 agents.

## Definition of done (every project)

- [ ] Meets the acceptance criteria in its brief
- [ ] `evals/cases.jsonl` (≥ 10 cases) with a **recorded baseline** pass rate, tokens and cost
- [ ] Tool unit tests run without an LLM
- [ ] Runs from one command (`main.py`)
- [ ] README updated with design notes + SDK changes
- [ ] Ticked: `uv run python scripts/progress.py done S3-0X`
