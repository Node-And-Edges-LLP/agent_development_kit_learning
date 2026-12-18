# docs/

| Path | What |
|---|---|
| [refs/illustrated-guide-to-ai-agents/](refs/illustrated-guide-to-ai-agents/) | Clone of the book's official repo (MIT): chapter notebooks + `src/illustrated_agents` (the reference `TinyAgent`). Read-only reference. Not tracked by our git. Refresh with `git -C docs/refs/illustrated-guide-to-ai-agents pull` |
| [refs/ai-agents.pdf](refs/ai-agents.pdf) | roadmap.sh *AI Agents* roadmap. [ROADMAP.md](../ROADMAP.md) maps every module to its topics |
| [guides/llm-setup.md](guides/llm-setup.md) | Install a local LLM (Ollama / LM Studio / llama.cpp) or configure a cloud endpoint |
| [notes/](notes/) | **Your** learning journal: one file per module |
| [research/](research/) | Verified research notes behind newer modules (with `Last verified` dates and primary sources) |
| [guides/updating-the-curriculum.md](guides/updating-the-curriculum.md) | How to add or refresh topics as the field evolves |
| [CHANGELOG.md](CHANGELOG.md) | What changed in the curriculum, when, and what in-progress learners should do |

## Book chapter → our modules

| Book chapter | Reference notebook(s) | Our Stage 1 module(s) | Our SDK milestone |
|---|---|---|---|
| 1 Introduction to Agents | `chapter01` | M01 | M4 |
| 2 Large Language Models | `chapter02` | M00, M02, M02b | M1 |
| 3 Reasoning LLMs | `chapter03` | M03 | M5 |
| 4 Memory | `chapter04*` | M04, M05 | M2 |
| 5 Tools & MCP | `chapter05*` | M06, M07, M08, M10 | M3, M6 |
| 6 Planning & Reflection | `chapter06*` | M09 | M4, M5 |
| 7 Evaluation | `chapter07` | M11 | M8 |
| 8 Multi-Agent | `chapter08` | M12 | M9 |
| 9 Multimodal | `chapter09` | M13 | (typed content parts) |
| 10 Coding Agents | `chapter10` | M14 | M10, M11 |
| *(roadmap.sh only)* | n/a | M15 | M1 (retry), M7, M10 |
| *(learner research: agentic loops)* | [research/agentic-loops.md](research/agentic-loops.md) | M16 | M12 |
| *(audit gaps: LLM internals, training)* | [research/llm-internals.md](research/llm-internals.md) | M02b | n/a |
| *(audit gaps: reasoning techniques)* | [research/reasoning-techniques.md](research/reasoning-techniques.md) | M03 | M5 |
| *(audit gap: MMR)* | [research/retrieval-mmr.md](research/retrieval-mmr.md) | M05 | M2 |
| *(audit gaps: A2A, IoA, ToM, ETO)* | [research/multi-agent-protocols.md](research/multi-agent-protocols.md) | M12 | M9 |
| *(audit gaps: red-teaming, toxicity/bias)* | [research/safety-red-teaming.md](research/safety-red-teaming.md) | M15 | M10 |
| bonus guides (harnesses, Gemma 4) + frameworks | [research/frameworks-and-harnesses.md](research/frameworks-and-harnesses.md) | M17, M02b | n/a |
| *(learner proposal: production agent engineering)* | [research/production-agent-engineering.md](research/production-agent-engineering.md) | n/a | Stage 4 P01–P12 (`prodkit`) |
