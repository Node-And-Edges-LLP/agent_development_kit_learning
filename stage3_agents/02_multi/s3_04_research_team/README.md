# S3-04 · Research Team

**Type:** Multi-agent &nbsp;|&nbsp; **Status:** ⬜ not started &nbsp;|&nbsp; **Tick when done:** `uv run python scripts/progress.py done S3-04`

## 🎯 Goal
A planner breaks a topic into sub-questions, researcher agents answer them, a writer drafts, a critic reviews and requests revisions.

## 🧠 What this project teaches
Orchestrator-workers, critic loops, trace linking across agents, the cost of multi-agent systems.

## 👤 User stories
- *"Write a 1-page explainer on MCP for my team"* → plan → 3 research answers → draft → critique → final.
- I can open one trace and see which sub-agent did what (parent/child run ids).
- The critic can send the draft back at most twice.

## 🔧 Tools to build
- reuse S3-02 tools for researchers
- `Agent.as_tool()` for each specialist
- a `Pipeline` for writer → critic → writer

## 📦 `agentkit` features exercised
`multi_agent.agent_as_tool`, `Pipeline`, `Reflector`, `TrajectoryRecorder.children`, `cost_usd` per agent

> **Rule:** only `agentkit` + domain libraries. If something is missing or awkward in the SDK, fix it in
> `stage2_sdk/` first (with a test), then come back. Log each SDK change below.

## 🪜 Phases
- **v0:** orchestrator + 2 researchers via `as_tool`
- **v1:** add writer + critic loop
- **v2:** compare with a single agent holding all tools: quality (judge) vs tokens

## ✅ Acceptance criteria
- [ ] Trace shows ≥ 3 child runs linked to the orchestrator run
- [ ] Critic loop terminates (max 2 revisions)
- [ ] Write-up in README: when was the team worth its extra cost?
- [ ] `evals/cases.jsonl` has ≥ 10 cases and a recorded baseline pass rate
- [ ] Tool unit tests pass without an LLM

## 🚀 Stretch
- Run researchers in parallel threads
- Debate pattern (two researchers argue, judge decides)

## 🗂️ Suggested layout
```
s3_04_research_team/
├── README.md            ← this brief (+ your design notes)
├── agent.py             ← builds the agent(s) from agentkit
├── tools.py             ← domain tools
├── main.py              ← CLI entry point: uv run python stage3_agents/02_multi/s3_04_research_team/main.py
├── evals/
│   ├── cases.jsonl      ← ≥ 10 eval cases {"task": ..., "expected": ... | "check": ...}
│   └── run_evals.py     ← agentkit.eval → report.json
└── tests/test_tools.py  ← unit tests for tools (no LLM)
```

## 📝 Design notes & SDK changes
<!-- What did you decide, what broke, what did you add to agentkit and why? -->
