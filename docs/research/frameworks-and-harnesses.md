# Research note: Agent frameworks, harnesses and observability

> **Last verified:** 2026-12-17 · **Status:** current · **Feeds:** Stage 1 **M17** · Closes gaps 4, 5, 7, 14
> Versions change monthly: re-check PyPI before teaching.

## Frameworks (PyPI versions checked 2026-12-17)
| Framework | Style | Version |
|---|---|---|
| **Pydantic AI** (used in M17) | typed agents, `@agent.tool`, `FunctionModel`/`TestModel` for offline tests, any OpenAI-compatible endpoint incl. Ollama | `pydantic-ai-slim` 2.82.0 installed; 2.83.0 on PyPI (checked 2026-12-21). V2 replaced `MCPServerStdio` with `pydantic_ai.mcp.MCPToolset` (needs the `[mcp]` extra) |
| LangGraph | graph/state-machine runtime with checkpoints (cf. M16 `Graph`) | 1.3.4 |
| OpenAI Agents SDK | agents, handoffs, guardrails, tracing | `openai-agents` 0.27.0 |
| smolagents | CodeAct-style code agents (cf. M16) | 1.26.1 |
| also: LlamaIndex, CrewAI, AutoGen/AG2, Haystack, Google ADK, Claude Agent SDK | n/a | not pinned |

⚠️ The **OpenAI Assistants API** (named in roadmap.sh) was deprecated on 2025-08-26 and **shut down on 2026-08-26**. Its replacements are the Responses API plus the Conversations API ([deprecations](https://developers.openai.com/api/docs/deprecations), checked 2026-12-21).
Why Pydantic AI for the exercise: it runs fully offline in tests (`FunctionModel` ≈ our `ScriptedLLM`), it talks to Ollama, and it is small enough to read.

## Harnesses (book bonus guide)
[bonus/agent-harnesses.md](../refs/illustrated-guide-to-ai-agents/bonus/agent-harnesses.md) → Grootendorst's *A Visual Guide to Agent Harnesses* compares
**Pi** (minimal terminal coding), **OpenCode** (client-server, subagents), **Hermes** (self-learning skills, persistent memory) and **OpenClaw**
(always-on multi-channel gateway, scheduled heartbeats) on: context compaction, session storage, tool design, planning modes, delegation.
Other bonus guides: Gemma 4 (see the [llm-internals](llm-internals.md) note) and multimodal *generation* (image/audio/video output).

## Observability & eval tools (gap 7)
Langfuse, LangSmith, Helicone, Arize Phoenix, Pydantic Logfire (tracing); Ragas, DeepEval, promptfoo (evals). Most accept **OpenTelemetry**
traces. Our JSONL tracer (M15/S2-M7) is the minimal version of the same idea.

## Use cases (gap 4)
Web scraping and extraction agents (fetch → parse → structured output), NPC/game AI (persona + memory + a limited action set, often a state machine with an LLM inside the nodes),
plus the Stage 3 briefs.
