# `agentkit` Design

Stage 1's `tiny/` proved the ideas. `agentkit` turns them into a library someone else could use.
This document is the **contract**: the stubs in `src/agentkit/` follow it, and the spec tests in `tests/` enforce it.
You are free to change the design. If you do, change the tests and record *why* in the decision log below.

## Principles

1. **Zero runtime dependencies** in the core (stdlib only, like `TinyAgent`). Extras (`mcp`, `rich`) are optional.
2. **Provider-neutral types.** Everything inside the agent speaks `Message` / `Response` / `ToolCall`. Only `llm.py` knows the OpenAI wire format.
3. **Testable by construction.** I/O is injected (`transport=`, `sleep=`, `approve=`), and `agentkit.testing.ScriptedLLM` ships with the SDK.
4. **Errors are data.** Tool failures become `ToolResult(is_error=True)` observations. Only programmer errors raise.
5. **Strategies behind protocols.** Memory, Planner, Guard, Embedder and VectorStore are `Protocol`s with swappable implementations.
6. **Observable.** Every meaningful thing the agent does is an `Event` on an `EventBus`. Tracing, UIs and eval are just subscribers.

## Architecture

```
                         ┌───────────────────────── Agent ─────────────────────────┐
 task ─► input guards ─► │ memory.add(user) ─► loop(max_steps):                     │ ─► output guards ─► RunResult
                         │   llm.generate(memory.messages(), planner.tool_schemas)  │
                         │   planner.parse(response) ─► is_final? ──yes──► answer   │
                         │        │ no                                              │
                         │   tools.execute(call) for each call (approval, validate) │
                         │   tool-output guards ─► planner.observation(result)      │
                         └──────────────────────────────┬───────────────────────────┘
                                                        │ events
                                 EventBus ──► JSONLTracer · TrajectoryRecorder · console UI · Evaluator
```

## Module map (milestone → files)

| Milestone | Files | Replaces (Stage 1) |
|---|---|---|
| M1 core | `types.py`, `errors.py`, `retry.py`, `llm.py`, (`testing.py` is provided) | `tiny/llm.py`, `tiny/production.py` (retry) |
| M2 memory | `memory.py`, `rag.py` | `tiny/memory.py`, `tiny/rag.py` |
| M3 tools | `tools.py` (+ `rag.retrieval_tool`) | `tiny/tools.py`, `tiny/native_tools.py` |
| M4 loop | `agent.py`, `events.py` (`NativePlanner` is provided) | `tiny/agent.py` |
| M5 planners | `planning.py` | `tiny/planning.py` |
| M6 skills/MCP | `skills.py`, `mcp.py` | `tiny/skills.py`, `tiny/mcp_tools.py` |
| M7 tracing | `tracing.py` | `tiny/trajectory.py`, `tiny/production.py` (tracer, cost) |
| M8 eval | `eval.py` | `tiny/evaluation.py` |
| M9 multi-agent | `multi_agent.py` | `tiny/multi_agent.py` |
| M10 guardrails | `guardrails.py` | `tiny/production.py` (PII, injection), approval |
| M11 DX | `__init__.py`, `cli.py`, `examples/` | `tiny/cli.py` |
| M12 loops | `loops.py` (Graph + checkpoint stores, evaluator_optimizer, PlanExecute, ReWOO, CodeActPlanner) | `tiny/loops.py` |

## Key types (M1)

```python
ToolCall(id: str, name: str, arguments: dict)
Message(role, content=None, tool_calls=[], tool_call_id=None)  # .to_openai(), Message.user("hi"), Message.tool("42", "call_1")
Usage(prompt_tokens=0, completion_tokens=0)                   # .total, usage_a + usage_b
Response(content, reasoning, tool_calls, usage, finish_reason, model)  # .to_message()
```

## Target user experience (M11)

```python
from agentkit import Agent, OpenAICompatLLM, tool

@tool
def get_weather(city: str, unit: Literal["c", "f"] = "c") -> str:
    """Get the current weather for a city."""
    ...

agent = Agent(OpenAICompatLLM("gemma4:e4b"), tools=[get_weather], max_steps=8)
result = agent.run("Is it warmer in Lima or Oslo?")
print(result.output, result.usage.total, len(result.steps))
```

Public API contract (`agentkit.__all__`, checked by `test_m11_dx.py`): `Agent, RunResult, tool, Tool, ToolRegistry,
OpenAICompatLLM, Message, Response, ToolCall, Usage, BufferMemory, WindowMemory, NativePlanner, ReActPlanner,
EventBus, RetryPolicy, JSONLTracer` (+ `__version__`).

## Event kinds (M4/M7)

| kind | data |
|---|---|
| `run_start` | `task` |
| `llm_response` | `content`, `reasoning`, `tool_calls` (list of `{name, arguments}`), `usage` |
| `tool_call` | `name`, `arguments` |
| `tool_result` | `name`, `output`, `is_error` |
| `run_end` | `output`, `stopped_reason`, `usage` |

## Decision log

Record design changes here, e.g.:
- *2026-12-xx: Agent stores the **raw** response in memory before parsing, so text-ReAct transcripts stay valid for the provider.*
