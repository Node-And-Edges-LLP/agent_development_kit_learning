# S3-08 · AgentOps: Eval Harness for All Your Agents

**Type:** Specialized &nbsp;|&nbsp; **Status:** ⬜ not started &nbsp;|&nbsp; **Tick when done:** `uv run python scripts/progress.py done S3-08`

## 🎯 Goal
One command that runs every Stage 3 agent's eval set, tracks pass rate, tokens, cost and latency over time, and flags regressions.

## 🧠 What this project teaches
Evaluation as engineering: baselines, repeated trials, variance, regression gates, cost dashboards.

## 👤 User stories
- `uv run python stage3_agents/03_specialized/s3_08_agentops/main.py` → a table per agent plus a diff against the last baseline.
- A prompt change that drops pass rate by > 5 points is flagged as a regression.
- An HTML report I can open in the browser.

## 🔧 Tools to build
- discovers `evals/cases.jsonl` + agent factories in every project
- stores reports in `reports/<date>/<agent>.json`
- compares runs; renders a static HTML report (stdlib only)

## 📦 `agentkit` features exercised
`agentkit.eval.Evaluator` (trials > 1), `Report.to_json`, `cost_usd`, `JSONLTracer`

> **Rule:** only `agentkit` + domain libraries. If something is missing or awkward in the SDK, fix it in
> `stage2_sdk/` first (with a test), then come back. Log each SDK change below.

## 🪜 Phases
- **v0:** run all evals, print a table
- **v1:** baselines + regression detection
- **v2:** HTML report with history charts

## ✅ Acceptance criteria
- [ ] Runs ≥ 4 agents' evals with 3 trials each
- [ ] Detects an intentionally injected regression
- [ ] Report shows pass rate ± spread, avg tokens, est. cost
- [ ] `evals/cases.jsonl` has ≥ 10 cases and a recorded baseline pass rate
- [ ] Tool unit tests pass without an LLM

## 🚀 Stretch
- CI integration (GitHub Actions)
- Pairwise judge comparisons between agent versions

## 🗂️ Suggested layout
```
s3_08_agentops/
├── README.md            ← this brief (+ your design notes)
├── agent.py             ← builds the agent(s) from agentkit
├── tools.py             ← domain tools
├── main.py              ← CLI entry point: uv run python stage3_agents/03_specialized/s3_08_agentops/main.py
├── evals/
│   ├── cases.jsonl      ← ≥ 10 eval cases {"task": ..., "expected": ... | "check": ...}
│   └── run_evals.py     ← agentkit.eval → report.json
└── tests/test_tools.py  ← unit tests for tools (no LLM)
```

## 📝 Design notes & SDK changes
<!-- What did you decide, what broke, what did you add to agentkit and why? -->
