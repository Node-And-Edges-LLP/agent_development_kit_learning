# S4-P02 · Advanced Context & Memory Engineering

**Implement:** `src/prodkit/context.py`, `memory.py` · **Tests:** `uv run pytest -m p2` · **Deepens:** M04, M05, S2-M2
**Concepts:** context engineering (#2): compaction, token budgeting, dynamic assembly, isolation · advanced memory (#15): consolidation, decay, conflict resolution, provenance, retrieval

## 🎯 Objectives
- Treat the context window as a **budget** that you assemble on every call, not as a log you append to.
- Compact long histories without breaking tool-call/tool-result pairs, and clear stale tool output.
- Score memories by recency, importance and relevance, resolve conflicting facts, and keep provenance so poisoned memories can be filtered out.

## 🧠 Theory
- **More context isn't free.** Chroma's *[Context Rot](https://www.trychroma.com/research/context-rot)* (2025-07-14, 18 models) shows accuracy falling as input grows,
  even on simple tasks. *Lost in the Middle* ([arXiv:2307.03172](https://arxiv.org/abs/2307.03172)) shows information in the middle is used worst.
- **Context engineering** ([Anthropic, 2025-09-29](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)): find the smallest high-signal
  set of tokens. Its techniques are **compaction** (summarise and restart), **structured note-taking** (memory outside the window),
  **sub-agents** (context isolation: each returns a condensed summary) and **just-in-time retrieval** (keep references, load on demand).
  Clearing old tool results is the cheapest compaction of all.
- **Atomic groups.** An assistant message with `tool_calls` plus its tool replies must be kept or dropped *together*. Providers reject orphaned tool messages.
- **Memory scoring** ([Generative Agents §4.1](https://arxiv.org/abs/2304.03442)): score = recency + importance + relevance, each min-max normalised.
  Recency decays by 0.995 per hour since the memory was last retrieved.
- **Memory updates** ([Mem0, arXiv:2504.19413](https://arxiv.org/abs/2504.19413)): each new fact becomes ADD / UPDATE / DELETE / NOOP against similar memories.
  Our `remember(key, …)` does UPDATE by **superseding**: the old record stays for provenance, so you can answer "since when do we believe this?"
- **Memory poisoning** is OWASP ASI06. Record each memory's `source` and recall only from trusted sources for sensitive decisions.

## 🛠️ Build
`ContextAssembler.assemble` (system + task mandatory; memories, then history newest-first; stop at the first item that doesn't fit), `tool_groups`, `compact`,
`clear_tool_results`, `MemoryStore.remember / active / history / recall / prune`. `estimate_tokens` is provided.

## 🔌 Production integration
1. In a P01 `wrap_model` middleware, rebuild `request["messages"]` with `ContextAssembler` on every call. Log `dropped` as a span attribute (P09).
2. Give S3-02 (research assistant) a `MemoryStore` for user preferences. Feed `recall()` results into `assemble(memories=…)`.
3. Context isolation: run the research sub-task in a fresh harness and return only its summary to the parent (M12/S2-M9 agent-as-tool).

## 💥 Failure drill
Run S3-07 (log investigator) on a log 5× your model's context window, with and without assembly + compaction. Then plant a false fact from an "untrusted" source
and check whether recall with `sources={"user","system"}` keeps it out. Journal both results.

## 🔍 Compare with
Anthropic context editing / compaction, LangChain `SummarizationMiddleware`, LangGraph stores, Mem0, Letta (MemGPT), A-MEM ([arXiv:2502.12110](https://arxiv.org/abs/2502.12110)).

## 🤔 Reflect
1. Why stop filling history at the first item that doesn't fit instead of skipping it and trying older ones?
2. When is superseding better than deleting a memory? Think about audit (P07) and "right to be forgotten" (retention).
3. Is a summary written by the model trusted or untrusted content?
