# S3-07 · Log & Incident Investigator

**Type:** Specialized &nbsp;|&nbsp; **Status:** ⬜ not started &nbsp;|&nbsp; **Tick when done:** `uv run python scripts/progress.py done S3-07`

## 🎯 Goal
Point it at a folder of logs; it finds errors, correlates them in time, and writes an incident summary with a timeline.

## 🧠 What this project teaches
Inputs much larger than the context window: chunking, map-reduce summarisation, structured (JSON) outputs.

## 👤 User stories
- *"What happened around 14:00 yesterday?"* → timeline of relevant events with log line references.
- Handles a 50 MB log folder without stuffing it into the prompt.
- Outputs a JSON incident report that validates against a schema.

## 🔧 Tools to build
- `grep_logs(pattern, since, until)`, `count_by(field, pattern)`, `read_window(file, line, radius)`
- a map-reduce helper: summarise chunks in parallel, then combine

## 📦 `agentkit` features exercised
Tools returning compact results, `ReActPlanner` vs `NativePlanner` comparison, `eval.programmatic` with JSON-schema checks

> **Rule:** only `agentkit` + domain libraries. If something is missing or awkward in the SDK, fix it in
> `stage2_sdk/` first (with a test), then come back. Log each SDK change below.

## 🪜 Phases
- **v0:** grep + summarise
- **v1:** map-reduce over big files
- **v2:** structured report + eval against hand-labelled incidents

## ✅ Acceptance criteria
- [ ] Correct root-cause file and time window on ≥ 4/5 synthetic incidents you generate
- [ ] Report JSON always parses and has all required fields
- [ ] Peak prompt size stays under your chosen limit (check the traces)
- [ ] `evals/cases.jsonl` has ≥ 10 cases and a recorded baseline pass rate
- [ ] Tool unit tests pass without an LLM

## 🚀 Stretch
- Anomaly detection (error-rate spikes) as a tool
- Slack/Markdown-ready summary formatter

## 🗂️ Suggested layout
```
s3_07_log_investigator/
├── README.md            ← this brief (+ your design notes)
├── agent.py             ← builds the agent(s) from agentkit
├── tools.py             ← domain tools
├── main.py              ← CLI entry point: uv run python stage3_agents/03_specialized/s3_07_log_investigator/main.py
├── evals/
│   ├── cases.jsonl      ← ≥ 10 eval cases {"task": ..., "expected": ... | "check": ...}
│   └── run_evals.py     ← agentkit.eval → report.json
└── tests/test_tools.py  ← unit tests for tools (no LLM)
```

## 📝 Design notes & SDK changes
<!-- What did you decide, what broke, what did you add to agentkit and why? -->
