# S3-05 · Support Triage Desk

**Type:** Multi-agent &nbsp;|&nbsp; **Status:** ⬜ not started &nbsp;|&nbsp; **Tick when done:** `uv run python scripts/progress.py done S3-05`

## 🎯 Goal
A router classifies incoming support messages and hands them to billing / technical / account specialists, with human escalation.

## 🧠 What this project teaches
Routing, specialised prompts and tools, guardrails on input and output, human-in-the-loop.

## 👤 User stories
- A refund request is routed to billing, which looks up the (fake) order and drafts a reply.
- Messages containing card numbers are redacted before any model sees them.
- Angry or high-risk messages are escalated to a human queue instead of answered.

## 🔧 Tools to build
- `lookup_order(order_id)`, `lookup_account(email)` over a local JSON "database"
- `escalate(reason)` writes to `queue/escalations.jsonl`
- `draft_reply(text)`: replies are drafts; nothing is "sent"

## 📦 `agentkit` features exercised
`Router`, `PIIRedactor`, `BlockInjection`, `PermissionPolicy`, output guards, eval of routing accuracy

> **Rule:** only `agentkit` + domain libraries. If something is missing or awkward in the SDK, fix it in
> `stage2_sdk/` first (with a test), then come back. Log each SDK change below.

## 🪜 Phases
- **v0:** router + 2 specialists
- **v1:** guardrails + escalation
- **v2:** eval set of 30 messages, routing accuracy ≥ 90%

## ✅ Acceptance criteria
- [ ] Routing accuracy ≥ 90% on your labelled set
- [ ] No raw PII in traces (grep the JSONL)
- [ ] Escalation for every message labelled `must_escalate`
- [ ] `evals/cases.jsonl` has ≥ 10 cases and a recorded baseline pass rate
- [ ] Tool unit tests pass without an LLM

## 🚀 Stretch
- Handoff: the specialist continues the conversation directly
- Confidence-based routing with a fallback generalist

## 🗂️ Suggested layout
```
s3_05_support_triage/
├── README.md            ← this brief (+ your design notes)
├── agent.py             ← builds the agent(s) from agentkit
├── tools.py             ← domain tools
├── main.py              ← CLI entry point: uv run python stage3_agents/02_multi/s3_05_support_triage/main.py
├── evals/
│   ├── cases.jsonl      ← ≥ 10 eval cases {"task": ..., "expected": ... | "check": ...}
│   └── run_evals.py     ← agentkit.eval → report.json
└── tests/test_tools.py  ← unit tests for tools (no LLM)
```

## 📝 Design notes & SDK changes
<!-- What did you decide, what broke, what did you add to agentkit and why? -->
