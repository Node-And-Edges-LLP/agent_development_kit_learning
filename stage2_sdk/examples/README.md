# agentkit examples

Write small runnable scripts here as you complete milestones (M11 requires at least three, each using `from agentkit import ...`).

Suggested:

| File | After | Shows |
|---|---|---|
| `01_hello_agent.py` | M4 | `Agent` + `OpenAICompatLLM.from_env()`, one question |
| `02_tools.py` | M4 | `@tool` functions, parallel tool calls |
| `03_react_text_model.py` | M5 | `ReActPlanner` with a model that has no native tool calling |
| `04_rag_docs.py` | M3 | `InMemoryVectorStore` + `retrieval_tool` over `docs/` |
| `05_traced_run.py` | M7 | `JSONLTracer` + cost estimate |
| `06_team.py` | M9 | orchestrator with two `as_tool()` specialists |

Run with: `uv run python stage2_sdk/examples/01_hello_agent.py`
