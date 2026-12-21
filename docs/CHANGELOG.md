# Curriculum changelog

Newest first. Each entry: what changed, why, sources, and **what to do if you're already in progress**.
How to add entries: [guides/updating-the-curriculum.md](guides/updating-the-curriculum.md).

## 2026-12-21: Richer explanations rolled out to all Stage 1 modules (M02–M17)

The M00/M01 pilot format now covers every Stage 1 notebook. Each module has a full concept section (why it matters, analogy, diagram, worked example, misconceptions, dated sources), a task card and three-level pseudo-code hints for every exercise, "try it first" cells, expected-vs-got checks with hints, and a takeaways/glossary wrap-up.
- **Unchanged:** every `%%writefile` cell (signatures, docstrings, TODO stubs) is byte-identical, and every check name is kept. Conditions became `expect(...)` comparisons without loosening.
- **Robustness:** setup lines that used to crash a whole check cell when an exercise was unfinished (M06, M07, M08, M10, M11, M12) now report "not implemented yet" instead, so the other checks still run.
- **Two checks tightened:** M05's overlap check now also tests overlap > size. M16's "PlanExecute re-raises" check no longer passes on the unimplemented stub.
- **Facts corrected (checked 2026-12-21):**
  - **M08** now teaches MCP revision **2026-07-28**: stateless, `server/discover`, no `Mcp-Session-Id`, tasks moved to an extension. The exercise still uses `session.initialize()` for mcp 1.x/2.x compatibility, and the notebook explains the difference. (This fixes the drift noted on 2026-12-18 for M08; S2-M6 is code-level and unaffected.)
  - **M14/M15** cite the OWASP Top 10 for LLM Applications **2026** (published 4 Aug 2026).
  - **M17:** the OpenAI Assistants API was **shut down on 2026-08-26**. Pydantic AI 2.x replaced `MCPServerStdio` with `MCPToolset`.
  - **M12:** A2A v1.0.1 details (full task states, Agent Card at `/.well-known/agent-card.json`).
  - **M10:** the Agent Skills spec requires lowercase-hyphen names that match the folder, so `meeting_notes` is flagged as a misconception.
  - **M07:** OpenAI now recommends the Responses API.
  - **M02:** `max_completion_tokens`, and provider-specific `reasoning_effort` values.
  - Plus many new primary citations (arXiv, vendor engineering posts).
- **Research notes updated:** `multi-agent-protocols.md`, `safety-red-teaming.md`, `frameworks-and-harnesses.md`, `llm-internals.md` (new Gemma 4 model-card URL), and `production-agent-engineering.md` (OWASP 2026).
- **Time estimates** grew to match the extra material (e.g. M15 90 → 110 min).
- **Open spec question (not changed):** M02's `think=False` maps to `reasoning_effort="none"`, which some providers reject. Decide when you reach M02 and S2-M1.
- **Verified:** hidden reference solutions pass every check in all 19 notebooks; unsolved runs don't crash.
- **If in progress:** nothing to redo; no module had been started.

## 2026-12-21: Richer explanations, pilot (M00, M01)

The learner asked for more explanation and better hints in Stage 1. Pilot of the new module format on M00 and M01:
- **Concept sections:** why it matters, an analogy, a diagram, a worked example (a real request and response; a step-by-step loop trace), common misconceptions, dated sources.
- **Task card per exercise** (`nbtools.task_card`): goal, input → output examples, a plain-English plan, the edge cases the checks test, and which checks apply.
- **Three-level collapsible hints** (`nbtools.hints`): what to think about → which tools to use → pseudo-code. Never a full solution.
- **"Try it first" cells** to explore the stdlib tools before each exercise, plus a **wrap-up** (`nbtools.takeaways`): key takeaways, a mini glossary, and a "you can now…" checklist.
- **Better feedback:** `_support.expect(actual, expected, what)` prints expected vs got; `check(..., hint=...)` prints a hint on failure, and a false result now says so instead of a bare ❌. Backward compatible with existing notebooks.
- Facts re-checked 2026-12-21: Ollama's OpenAI-compatible fields (`max_tokens`, `max_completion_tokens`, `stop`, `temperature`), and OpenAI's deprecation of `max_tokens` in favour of `max_completion_tokens`. Ollama's compatibility layer doesn't list logprobs; M02b's live cell already handles that.
- Verified: reference solutions pass all M00 (2) and M01 (5) checks. The notebooks behave cleanly when not yet implemented.
- **If in progress:** nothing to redo; M00 and M01 were regenerated before being started. Rollout to M02–M17 follows after review.

## 2026-12-18: Stage 4 · Production agent engineering (P01–P12)

From the learner's proposal ("Essential production-level AI agent concepts to add"). All 22 concepts were verified against primary sources and placed into 12 modules. Note: [research/production-agent-engineering.md](research/production-agent-engineering.md).
- **New stage** `stage4_production/` with the stdlib-only package **`prodkit`**: [DESIGN.md](../stage4_production/DESIGN.md) (contract), [README](../stage4_production/README.md), one guide per module in `stage4_production/guides/`, stubs in `src/prodkit/`, spec tests `tests/test_pNN_*.py` (markers `p1`…`p11`), provided helpers `prodkit.testing` (`ScriptedModel`, `FakeClock`, `Flaky`, `CrashAfter`, `SimulatedCrash`, …).
- Each module follows Theory → From-scratch implementation → Spec tests → Production integration → Failure simulation. Every test file ends with a failure-simulation section.
- **P12 capstone**: productionize a Stage 3 agent (S3-05 suggested), with a production-readiness review and a game day.
- **Tooling:** `pyproject.toml` packages `prodkit`, adds `stage4_production/tests` to `testpaths`, and registers markers `p1`…`p11`. `progress.py` gains a Stage 4 bar and `verify S4-Pnn`. `PROGRESS.md` gains `S4-P01`…`S4-P12`.
- **Corrections to the proposal's sources (⚠️ in the note):**
  - The OpenReview "Agent Harness Engineering: A Survey" link couldn't be verified. It is reported as a TMLR submission, so it is not yet accepted.
  - The Google PDF is titled "Startup guide to AI agents"; "A framework for production-ready agents" is the subtitle of Chapter 6.
  - The Google SRE page's real title is "AI in SRE: How Google is Engineering the Future of Reliable Operations".
  - The proposal's priority ranking is the author's own judgement, not sourced.
- **Drift found (not yet applied to older modules):**
  - The current MCP spec is **2026-07-28**: stateless Streamable HTTP, no `Mcp-Session-Id`, and tasks moved to an extension. M08 and S2-M6 still describe the earlier session-based flow at concept level.
  - OpenTelemetry GenAI semantic conventions moved to their own repo and are still in Development status.
  - EU AI Act high-risk dates were moved by the Digital Omnibus (Reg. (EU) 2026/1744).
- **Verified solvable:** hidden reference solutions pass every `p1`…`p11` test (kept outside the repo).
- **If in progress:** nothing in Stages 1–3 changed, so there's nothing to redo. Start Stage 4 after Stage 2 is green and at least two Stage 3 agents are done.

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
