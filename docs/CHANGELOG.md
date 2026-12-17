# Curriculum changelog

Newest first. Each entry: what changed, why, sources, and **what to do if you're already in progress**.
How to add entries: [guides/updating-the-curriculum.md](guides/updating-the-curriculum.md).

## 2026-12-17: Closing the coverage gaps (M02b, M17, extended M03/M05/M12/M15)

From the coverage audit against roadmap.sh and the book glossary. Every claim was checked against primary sources (see the research notes).
- **New M02b · Inside the LLM** (`02b_llm_internals.ipynb` → `tiny/internals.py`): BPE tokenizer, causal attention, temperature/top-p sampler, MoE router.
  Concepts: attention variants (MHA/MQA/GQA/MLA, sliding window, RoPE), training pipeline (SFT → RLHF/DPO → RLVR/GRPO, ORM/PRM, TTRL, LoRA), open vs closed weights, fine-tuning vs prompting. Note: [research/llm-internals.md](research/llm-internals.md).
- **M03 extended:** chain of draft, least-to-most, tool-integrated reasoning (ToRA), process-reward-model best-of-N, plus multimodal CoT as a concept. Note: [research/reasoning-techniques.md](research/reasoning-techniques.md).
- **M05 extended:** MMR (`mmr`, `VectorStore.search_mmr`). Note: [research/retrieval-mmr.md](research/retrieval-mmr.md).
- **M12 extended:** handoffs (`Team`), A2A v1.0 concepts plus Agent Card discovery (`match_agent_card`), and IoA/ToM/ETO as concepts. Note: [research/multi-agent-protocols.md](research/multi-agent-protocols.md).
- **M15 extended:** layered `ToxicityGuard`, counterfactual `bias_probe`, red-team regression suite (`RedTeamCase`, `run_red_team`). Note: [research/safety-red-teaming.md](research/safety-red-teaming.md).
- **New M17 · Frameworks & harnesses** (`17_frameworks_harnesses.ipynb` → `tiny/framework_port.py`): port the tiny agent to Pydantic AI (offline via `FunctionModel`), translate its messages to our trajectory format, a feature map back to `agentkit`, the bonus harness guide, observability/eval tools and use cases. Adds `pydantic-ai-slim[openai]` to the `notebooks` dependency group. Note: [research/frameworks-and-harnesses.md](research/frameworks-and-harnesses.md).
- **Tooling:** all original module sources moved into `scripts/curriculum/modules/core_m*.py` (verified to reproduce the notebooks byte for byte). `progress.py` accepts lettered IDs (`M02b`).
- **If in progress:** M03, M05, M12 and M15 were regenerated. That was safe because no module had been started. If you'd already started one, copy the 🆕 cells from the new version instead.

## 2026-12-17: Agentic loop patterns (M16, S2-M12)

- **Added** Stage 1 module **M16 · Agentic Loop Patterns** (`stage1_foundations/16_agentic_loops.ipynb` → `tiny/loops.py`):
  - production loops: Plan-and-Execute with replanning, Evaluator-Optimizer, state-machine/graph loops with checkpoints and approval gates, event-driven polling
  - research loops: cross-trial Reflexion, CodeAct, ReWOO, beam search (ToT/LATS simplified), Voyager skill library
  - concepts: CoALA, System-2 test-time compute, Darwin Gödel Machine
- **Added** Stage 2 milestone **S2-M12** (`agentkit/loops.py`, `tests/test_m12_loops.py`, marker `m12`): `Graph` with checkpoint stores, interrupts and resume; `evaluator_optimizer`; `PlanExecute`; `ReWOO`; `CodeActPlanner` + `python_tool`.
- **Added** research note [research/agentic-loops.md](research/agentic-loops.md) (learner research, verified against primary papers; corrections marked ⚠️).
- **Added** this changelog, the update guide, `scripts/curriculum/` authoring tools, and a *Keep the material current* rule in CLAUDE.md.
- **If in progress:** nothing breaks. Do M16 after M12 (it uses your M09/M12 ideas), and S2-M12 after S2-M11.

## 2026-12-17: Initial curriculum

- Stage 1 M00–M15, Stage 2 S2-M1…M11 (104 spec tests), Stage 3 S3-01…08, progress tracking.
- Verified solvable with hidden reference solutions. Fixes from verification: mcp 1.x/2.x compatibility, `NativePlanner` shipped with M4, clarified `chunk_text`, skill descriptions, PII and final-step specs.
