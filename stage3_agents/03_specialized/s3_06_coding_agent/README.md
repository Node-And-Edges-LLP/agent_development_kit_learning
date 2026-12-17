# S3-06 · Coding Agent CLI

**Type:** Specialized &nbsp;|&nbsp; **Status:** ⬜ not started &nbsp;|&nbsp; **Tick when done:** `uv run python scripts/progress.py done S3-06`

## 🎯 Goal
A terminal coding assistant for your own repositories: read and search code, edit files, run tests, iterate until green.

## 🧠 What this project teaches
Tool design for code (search/patch vs whole-file writes), test-driven loops, permissions, very long contexts.

## 👤 User stories
- *"Add a --json flag to scripts/progress.py and a test for it"* → edits + runs pytest + reports.
- Every write and command needs my approval unless I pass `--auto-approve-reads`.
- I can see a diff before accepting changes.

## 🔧 Tools to build
- `list_files`, `read_file(path, start, end)`, `search(pattern)` (pure-Python grep)
- `apply_patch(path, old, new)`: exact-match replace, safer than rewriting whole files
- `run_command(cmd)` with an allow-list (`pytest`, `ruff`, `git diff`)

## 📦 `agentkit` features exercised
`PermissionPolicy` (allow reads, ask writes, deny everything else), `TokenBudgetMemory`, `PlanAndSolvePlanner`, `agentkit` CLI

> **Rule:** only `agentkit` + domain libraries. If something is missing or awkward in the SDK, fix it in
> `stage2_sdk/` first (with a test), then come back. Log each SDK change below.

## 🪜 Phases
- **v0:** read/search + answer questions about code
- **v1:** patch + run tests loop
- **v2:** skills (`SKILL.md`) for repo conventions

## ✅ Acceptance criteria
- [ ] Solves ≥ 3 of 5 small tasks you prepare in a sandbox repo (tests must pass)
- [ ] Never touches files outside the target repo
- [ ] Every command it ran is in the trace
- [ ] `evals/cases.jsonl` has ≥ 10 cases and a recorded baseline pass rate
- [ ] Tool unit tests pass without an LLM

## 🚀 Stretch
- Git worktree isolation per task
- MCP server exposing your tools to other hosts

## 🗂️ Suggested layout
```
s3_06_coding_agent/
├── README.md            ← this brief (+ your design notes)
├── agent.py             ← builds the agent(s) from agentkit
├── tools.py             ← domain tools
├── main.py              ← CLI entry point: uv run python stage3_agents/03_specialized/s3_06_coding_agent/main.py
├── evals/
│   ├── cases.jsonl      ← ≥ 10 eval cases {"task": ..., "expected": ... | "check": ...}
│   └── run_evals.py     ← agentkit.eval → report.json
└── tests/test_tools.py  ← unit tests for tools (no LLM)
```

## 📝 Design notes & SDK changes
<!-- What did you decide, what broke, what did you add to agentkit and why? -->
