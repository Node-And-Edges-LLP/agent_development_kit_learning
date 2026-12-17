# S3-01 · Docs Q&A Assistant

**Type:** Single agent &nbsp;|&nbsp; **Status:** ⬜ not started &nbsp;|&nbsp; **Tick when done:** `uv run python scripts/progress.py done S3-01`

## 🎯 Goal
Answer questions about a folder of documents (start with this repo's `docs/` and your learning journal) with **citations**.

## 🧠 What this project teaches
RAG design trade-offs: RAG-as-memory vs RAG-as-tool, chunking, citations, saying "I don't know".

## 👤 User stories
- As a learner, I ask *"What did I write about tool_call_id?"* and get an answer quoting my notes with file names.
- When the answer isn't in the docs, the agent says so instead of making something up.
- I can re-index after adding notes with `main.py index`.

## 🔧 Tools to build
- `search_docs(query)` via `agentkit.rag.retrieval_tool` (store metadata: source file + chunk number)
- `read_document(source)` to open a full file when a chunk isn't enough
- an `index` command: walk a folder, `chunk_text`, embed, persist vectors to JSON so you don't re-embed every run

## 📦 `agentkit` features exercised
`OpenAICompatEmbedder`, `InMemoryVectorStore`, `retrieval_tool`, `NativePlanner`, `eval.contains` + `llm_judge`

> **Rule:** only `agentkit` + domain libraries. If something is missing or awkward in the SDK, fix it in
> `stage2_sdk/` first (with a test), then come back. Log each SDK change below.

## 🪜 Phases
- **v0:** RAG-as-memory (always retrieve), answer + sources
- **v1:** RAG-as-tool (the agent decides when to search), persisted index
- **v2:** compare v0 and v1 on your eval set: accuracy, tokens, latency. Write up the result in the README.

## ✅ Acceptance criteria
- [ ] Every answer cites at least one `source` that actually contains the supporting text
- [ ] Says "not found in the documents" for ≥ 3 unanswerable eval questions
- [ ] Index of ~50 files builds in one command and is reused between runs
- [ ] `evals/cases.jsonl` has ≥ 10 cases and a recorded baseline pass rate
- [ ] Tool unit tests pass without an LLM

## 🚀 Stretch
- Hybrid search (keyword BM25 + vectors)
- Re-ranking hits with an LLM
- Episodic memory: remember which questions you asked before

## 🗂️ Suggested layout
```
s3_01_docs_qa/
├── README.md            ← this brief (+ your design notes)
├── agent.py             ← builds the agent(s) from agentkit
├── tools.py             ← domain tools
├── main.py              ← CLI entry point: uv run python stage3_agents/01_single/s3_01_docs_qa/main.py
├── evals/
│   ├── cases.jsonl      ← ≥ 10 eval cases {"task": ..., "expected": ... | "check": ...}
│   └── run_evals.py     ← agentkit.eval → report.json
└── tests/test_tools.py  ← unit tests for tools (no LLM)
```

## 📝 Design notes & SDK changes
<!-- What did you decide, what broke, what did you add to agentkit and why? -->
