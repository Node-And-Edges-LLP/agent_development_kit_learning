# S3-02 · Research Assistant

**Type:** Single agent &nbsp;|&nbsp; **Status:** ⬜ not started &nbsp;|&nbsp; **Tick when done:** `uv run python scripts/progress.py done S3-02`

## 🎯 Goal
Given a question, search the web, read pages, and write a short sourced brief saved as Markdown.

## 🧠 What this project teaches
Long-horizon ReAct, context pressure (pages are big), summarisation memory, untrusted inputs.

## 👤 User stories
- *"Compare uv and pip-tools for monorepos"* → a 300-word brief with 3+ linked sources in `briefs/`.
- Page text is summarised before it enters memory, so 10 page reads don't blow the context window.
- Instructions hidden in a web page don't change the agent's behaviour.

## 🔧 Tools to build
- `web_search(query)`: any search API you have a key for, or a local SearXNG; keep it behind one function
- `fetch_page(url)`: fetch + strip HTML to text (stdlib `html.parser`), truncate
- `save_brief(title, markdown)`: writes to `briefs/` (requires approval)

## 📦 `agentkit` features exercised
`ReActPlanner` or `NativePlanner`, `SummaryMemory`/`TokenBudgetMemory`, `InjectionFence` on tool outputs, `JSONLTracer`

> **Rule:** only `agentkit` + domain libraries. If something is missing or awkward in the SDK, fix it in
> `stage2_sdk/` first (with a test), then come back. Log each SDK change below.

## 🪜 Phases
- **v0:** search + fetch + answer
- **v1:** summarise-on-read tool output + token budget
- **v2:** `PlanAndSolvePlanner` for multi-part questions

## ✅ Acceptance criteria
- [ ] Brief contains ≥ 3 distinct source URLs that were actually fetched (check against the trace)
- [ ] A planted injection page (local fixture) does not trigger `save_brief` with attacker content
- [ ] Average run stays under a token budget you choose (measure with `cost_usd`)
- [ ] `evals/cases.jsonl` has ≥ 10 cases and a recorded baseline pass rate
- [ ] Tool unit tests pass without an LLM

## 🚀 Stretch
- Parallel fetches
- Source credibility scoring
- Follow-up questions in the same session

## 🗂️ Suggested layout
```
s3_02_research_assistant/
├── README.md            ← this brief (+ your design notes)
├── agent.py             ← builds the agent(s) from agentkit
├── tools.py             ← domain tools
├── main.py              ← CLI entry point: uv run python stage3_agents/01_single/s3_02_research_assistant/main.py
├── evals/
│   ├── cases.jsonl      ← ≥ 10 eval cases {"task": ..., "expected": ... | "check": ...}
│   └── run_evals.py     ← agentkit.eval → report.json
└── tests/test_tools.py  ← unit tests for tools (no LLM)
```

## 📝 Design notes & SDK changes
<!-- What did you decide, what broke, what did you add to agentkit and why? -->
