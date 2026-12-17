# Stage 2: Build `agentkit`, our own agentic SDK

> In Stage 1 you learned *what* each part of an agent does. Now you'll design a library someone else could use:
> clean APIs, provider-neutral types, tests, error handling, observability.

## How it works: spec-driven (TDD)

Every module in `src/agentkit/` is a **stub**. The signatures and docstrings are the spec, and the body is
`raise NotImplementedError`. Each milestone has a spec test file. Your job: **make it green.**

```powershell
uv run pytest -m m1                                  # run one milestone's tests
uv run pytest -m m1 -x --tb=short                    # stop at first failure
uv run python scripts/progress.py verify S2-M1       # run + tick PROGRESS.md when green
```

| Milestone | Implement | Tests | Draws on Stage 1 |
|---|---|---|---|
| **M1** core types & LLM client | `types.py`, `retry.py`, `llm.py` | `test_m01_core.py` | M00, M02, M15 |
| **M2** memory | `memory.py`, `rag.py` (minus `retrieval_tool`) | `test_m02_memory.py` | M04, M05 |
| **M3** tools | `tools.py`, `rag.retrieval_tool` | `test_m03_tools.py` | M06, M07 |
| **M4** agent loop | `events.py`, `agent.py` (minus guards) | `test_m04_agent.py` | M01, M09 |
| **M5** planners | `planning.py` (ReAct, PlanAndSolve, Reflector) | `test_m05_planning.py` | M03, M09 |
| **M6** skills & MCP | `skills.py`, `mcp.py` | `test_m06_skills_mcp.py` | M08, M10 |
| **M7** tracing | `tracing.py` | `test_m07_tracing.py` | M02 (trajectory), M15 |
| **M8** evaluation | `eval.py` | `test_m08_eval.py` | M11 |
| **M9** multi-agent | `multi_agent.py` (+ `CURRENT_RUN` linking in `agent.py`) | `test_m09_multi_agent.py` | M12 |
| **M10** guardrails | `guardrails.py` + guard hooks in `agent.py` | `test_m10_guardrails.py` | M14, M15 |
| **M11** packaging & DX | `__init__.py` exports, `cli.py`, `examples/` | `test_m11_dx.py` | M14 |
| **M12** agentic loop patterns | `loops.py` | `test_m12_loops.py` | M16 |

Do them **in order**: later milestones build on earlier ones (M4 needs M1–M3, and so on).

## What's different from `tiny/`?

| `tiny/` (Stage 1) | `agentkit` (Stage 2) | Why |
|---|---|---|
| dict messages | `Message`, `ToolCall`, `Usage`, `Response` dataclasses | type safety, one place to change the wire format |
| `urllib` inline | injectable `transport` + `RetryPolicy` | offline tests, resilience |
| `Tools` + `NativeTools` subclassing | `@tool` decorator + `ToolRegistry` + planner decides the protocol | composition over inheritance |
| one tool call per step | parallel tool calls | modern models call several tools at once |
| `print` / `on_event` callback | `EventBus` + typed `Event`s | tracing, UIs and eval are subscribers |
| `input()` for approval | `approve=` callable / `PermissionPolicy` | works in servers, tests and UIs |
| string returns | `RunResult(output, steps, usage, stopped_reason, run_id)` | evaluation and cost tracking need structure |

## Rules of the road

1. **Read [DESIGN.md](DESIGN.md) first.** If you disagree with a design decision, change it, update the tests,
   and log the reason in its *Decision log*. Disagreeing with a good reason is how you learn API design.
2. **Stdlib only** in the core. `mcp` is the only optional dependency.
3. Write *extra* tests for edge cases you discover, in `tests/test_mXX_*.py` with the same marker.
4. After M4, write a 10-line example agent in `examples/` and run it against your real model. Do this again after every milestone.
5. Commit after every green milestone.

## Getting help

Ask Claude Code for **hints, not solutions** (see [../CLAUDE.md](../CLAUDE.md)), e.g. *"S2-M3 test_validation_errors fails,
explain what the test expects without writing the code."*
