# S3-03 · Data Analyst

**Type:** Single agent &nbsp;|&nbsp; **Status:** ⬜ not started &nbsp;|&nbsp; **Tick when done:** `uv run python scripts/progress.py done S3-03`

## 🎯 Goal
Answer questions about CSV files by writing and running Python, and produce charts.

## 🧠 What this project teaches
Code-as-action, sandboxing, approval policies, verifying numeric answers.

## 👤 User stories
- *"Which month had the highest revenue in sales.csv?"* → correct number + the code used.
- *"Plot revenue by region"* → saves `out/revenue_by_region.png`.
- Code runs in a subprocess with a timeout, inside `workspace/` only.

## 🔧 Tools to build
- `list_files()`, `preview_csv(path, n)` (header + first rows, no LLM guessing)
- `run_python(code)`: subprocess + timeout + workspace cwd (reuse your M14 work, harden it)
- optional Docker executor behind the same interface

## 📦 `agentkit` features exercised
`@tool(requires_approval=True)`, `PermissionPolicy`, `ToolRegistry` validation, `eval.exact_match` on numeric answers

> **Rule:** only `agentkit` + domain libraries. If something is missing or awkward in the SDK, fix it in
> `stage2_sdk/` first (with a test), then come back. Log each SDK change below.

## 🪜 Phases
- **v0:** pandas-free (csv module) analysis
- **v1:** charts (matplotlib as a domain dependency)
- **v2:** pluggable executor (subprocess / Docker)

## ✅ Acceptance criteria
- [ ] ≥ 8/10 numeric eval questions exactly right on a bundled dataset
- [ ] Code that tries to read outside the workspace is blocked
- [ ] Infinite loops are killed by timeout and reported as an error observation
- [ ] `evals/cases.jsonl` has ≥ 10 cases and a recorded baseline pass rate
- [ ] Tool unit tests pass without an LLM

## 🚀 Stretch
- Self-check: re-run the computation a second way and compare
- Excel input
- Explain the chart in plain language

## 🗂️ Suggested layout
```
s3_03_data_analyst/
├── README.md            ← this brief (+ your design notes)
├── agent.py             ← builds the agent(s) from agentkit
├── tools.py             ← domain tools
├── main.py              ← CLI entry point: uv run python stage3_agents/01_single/s3_03_data_analyst/main.py
├── evals/
│   ├── cases.jsonl      ← ≥ 10 eval cases {"task": ..., "expected": ... | "check": ...}
│   └── run_evals.py     ← agentkit.eval → report.json
└── tests/test_tools.py  ← unit tests for tools (no LLM)
```

## 📝 Design notes & SDK changes
<!-- What did you decide, what broke, what did you add to agentkit and why? -->
