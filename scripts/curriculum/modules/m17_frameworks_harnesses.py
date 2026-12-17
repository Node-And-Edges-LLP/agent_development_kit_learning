"""M17 · Frameworks & Harnesses. Research: docs/research/frameworks-and-harnesses.md (verified 2026-12-17).

Run:  uv run python scripts/curriculum/modules/m17_frameworks_harnesses.py [--force]
Needs the notebooks group's `pydantic-ai-slim[openai]` (installed by `uv sync`).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nbtools import REF, code, footer, header, md, write_notebook  # noqa: E402

cells = header(
    "M17", "Frameworks & Harnesses: map what you built onto the ecosystem", "bonus: Agent Harnesses (extends Ch10)", 90,
    [
        "Rebuild your `tiny` agent in a real framework (**Pydantic AI**) and test it **offline** with a scripted model",
        "Translate the framework's message history into your own trajectory format, and see they're the same concepts",
        "Map every framework feature back to `tiny/` and `agentkit` (what you'd reuse, what you'd build)",
        "Compare production **harnesses** (Pi, OpenCode, Hermes, OpenClaw) using the book's bonus guide",
        "Know the landscape: LangGraph, OpenAI Agents SDK, smolagents, CrewAI, LlamaIndex…; observability and eval tools; typical use cases",
    ],
    [
        "[docs/research/frameworks-and-harnesses.md](../docs/research/frameworks-and-harnesses.md): versions checked 2026-12-17 (re-check: they move monthly)",
        f"Book bonus: [{REF}/bonus/agent-harnesses.md]({REF}/bonus/agent-harnesses.md) → *A Visual Guide to Agent Harnesses*",
        "Pydantic AI docs: [models](https://pydantic.dev/docs/ai/models/overview/), [testing](https://pydantic.dev/docs/ai/guides/testing/), [FunctionModel](https://pydantic.dev/docs/ai/models/function/)",
    ],
    "Agent frameworks (LangChain, LlamaIndex, CrewAI, AutoGen, smolagents…) · OpenAI Assistants API · Observability tools · Use cases",
) + [
    md("""
    ## 🧠 Why look at frameworks *after* building your own?

    Now you know what every box does, so a framework stops being magic. You can judge it: *what does it give me that `tiny` doesn't, and what does it hide?*

    | Framework | Core idea | Closest thing you built |
    |---|---|---|
    | **Pydantic AI** | typed agents, tools from type hints, swap models, offline test models | M07 schemas + M01 loop + `ScriptedLLM` |
    | **LangGraph** | graph/state-machine runtime with checkpoints and interrupts | M16 `Graph` |
    | **OpenAI Agents SDK** | agents + **handoffs** + guardrails + tracing | M12 `Team`, M15 guards |
    | **smolagents** | CodeAct-style agents that write Python | M16 `codeact_loop` |
    | **CrewAI / AutoGen (AG2)** | role-based multi-agent crews / conversations | M12 orchestrator |
    | **LlamaIndex / Haystack** | RAG and data pipelines | M05 |
    | **Claude Agent SDK / Google ADK** | vendor agent harnesses with tools, subagents, MCP | M08, M14 |

    ⚠️ The **OpenAI Assistants API** (named on roadmap.sh) is deprecated in favour of the **Responses API**. Check OpenAI's deprecations page for the shutdown date before using it.

    We use **Pydantic AI** here because it talks to any OpenAI-compatible server (your Ollama), and its `FunctionModel` plays the same role as your `ScriptedLLM`.
    """),
    code('''
    import os
    os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")          # no startup banner
    os.environ.setdefault("PYDANTIC_AI_NO_VERSION_CHECK", "1")   # no network call to check for updates
    import pydantic_ai
    from concurrent.futures import ThreadPoolExecutor
    print("pydantic-ai", pydantic_ai.__version__)

    def run_sync(agent, prompt):
        """Jupyter already runs an asyncio event loop, so Agent.run_sync() can't start its own here.
        Run it in a worker thread instead. (In a normal script you'd just call agent.run_sync(prompt).)"""
        with ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(agent.run_sync, prompt).result()
    '''),
    code('''
    %%writefile tiny/framework_port.py
    """Port of the tiny agent to Pydantic AI (M17)."""
    from typing import Callable

    from pydantic_ai import Agent
    from pydantic_ai.messages import ModelRequest, ModelResponse, TextPart, ToolCallPart, ToolReturnPart, UserPromptPart
    from pydantic_ai.models.function import AgentInfo, FunctionModel


    def scripted_model(replies: list) -> FunctionModel:
        """A FunctionModel that plays back `replies` in order, like our ScriptedLLM:
        - a str → ModelResponse(parts=[TextPart(text)])
        - {"tool_call": {"name": ..., "arguments": {...}, "id": "c1"}} → ModelResponse(parts=[ToolCallPart(name, arguments, tool_call_id=id)])
        Running out of replies → raise RuntimeError("scripted model ran out of replies").
        (FunctionModel calls fn(messages, info) once per model request; keep a counter in a closure.)"""
        # TODO
        raise NotImplementedError


    def build_agent(model, tools: list[Callable], instructions: str = "You are a helpful assistant.") -> Agent:
        """Create a pydantic_ai.Agent with these instructions and plain-function tools
        (hint: Agent(model, instructions=..., tools=[...]) builds each tool's schema from its type hints and docstring, as your M07 code did)."""
        # TODO
        raise NotImplementedError


    def to_trajectory(messages) -> list[dict]:
        """Translate result.all_messages() into OUR trajectory format, in order:
        UserPromptPart → {"kind": "user", "content": str}
        ToolCallPart   → {"kind": "tool_call", "tool": name, "args": dict}     (hint: part.args_as_dict())
        ToolReturnPart → {"kind": "observation", "tool": name, "content": str(content)}
        TextPart       → {"kind": "answer", "content": str}
        Ignore other part types. Requests are ModelRequest, responses are ModelResponse; both have .parts."""
        # TODO
        raise NotImplementedError
    '''),
    code('''
    from tiny.framework_port import scripted_model, build_agent, to_trajectory

    def add(a: int, b: int) -> int:
        """Add two integers."""
        return a + b

    def _port():
        model = scripted_model([{"tool_call": {"name": "add", "arguments": {"a": 2, "b": 3}, "id": "c1"}}, "2 + 3 = 5"])
        result = run_sync(build_agent(model, [add], instructions="Use tools for arithmetic."), "What is 2+3?")
        return result.output == "2 + 3 = 5" and to_trajectory(result.all_messages()) == [
            {"kind": "user", "content": "What is 2+3?"},
            {"kind": "tool_call", "tool": "add", "args": {"a": 2, "b": 3}},
            {"kind": "observation", "tool": "add", "content": "5"},
            {"kind": "answer", "content": "2 + 3 = 5"},
        ]
    check("tiny agent ported to Pydantic AI (offline)", _port)

    def _schema():
        seen = {}
        def spy(messages, info):
            seen["tools"] = {t.name: t for t in info.function_tools}
            from pydantic_ai.messages import ModelResponse, TextPart
            return ModelResponse(parts=[TextPart("ok")])
        from pydantic_ai.models.function import FunctionModel
        run_sync(build_agent(FunctionModel(spy), [add]), "hi")
        t = seen["tools"]["add"]
        return t.description == "Add two integers." and set(t.parameters_json_schema["properties"]) == {"a", "b"}
    check("the framework builds the same tool schema you built in M07", _schema)

    def _runs_out():
        try:
            run_sync(build_agent(scripted_model([]), [add]), "hi")
        except RuntimeError as e:
            return "ran out" in str(e)
    check("scripted_model fails loudly when out of replies", _runs_out)
    '''),
    md("""
    ## 🗺️ Map the framework back to your code

    Fill in `FEATURE_MAP`: for each feature, where it lives in **Pydantic AI**, in your **`tiny/`** and in **`agentkit`**.
    Use the Pydantic AI docs and your own files. `"missing"` is a valid answer, and the interesting one: decide whether you'd add it to agentkit.
    """),
    code('''
    FEATURE_MAP = {
        # feature:              (pydantic_ai,                         tiny/,                              agentkit)
        "agent loop":           ("Agent.run / run_sync",               "tiny/agent.py TinyAgent.run",       "agentkit.agent.Agent.run"),
        "tool schema from hints": ("TODO", "TODO", "TODO"),
        "offline test model":   ("TODO", "TODO", "TODO"),
        "message history":      ("TODO", "TODO", "TODO"),
        "structured output":    ("TODO", "TODO", "TODO"),
        "retries":              ("TODO", "TODO", "TODO"),
        "tracing/observability": ("TODO", "TODO", "TODO"),
        "MCP":                  ("TODO", "TODO", "TODO"),
        "multi-agent":          ("TODO", "TODO", "TODO"),
        "human approval":       ("TODO", "TODO", "TODO"),
    }
    check("FEATURE_MAP fully filled in", lambda: len(FEATURE_MAP) >= 10 and all(
        len(v) == 3 and all(x.strip() and "TODO" not in x for x in v) for v in FEATURE_MAP.values()))
    '''),
    md(f"""
    ## 🧠 Harnesses: same model, different agent

    Read the book's bonus guide ([{REF}/bonus/agent-harnesses.md]({REF}/bonus/agent-harnesses.md) → the linked visual guide). Its point: **the harness, not just the model, shapes the agent.**

    | Harness | Signature idea | Your `tiny` equivalent | Gap to close |
    |---|---|---|---|
    | **Pi** | minimal terminal coding agent | M14 CLI | n/a |
    | **OpenCode** | client-server architecture, subagents | M12 agent-as-tool | a server process + UI clients |
    | **Hermes** | self-learning skills, persistent memory | M10 skills, M05 memory, M16 skill library | skills written *by the agent* |
    | **OpenClaw** | always-on gateway, many channels, scheduled heartbeats | M16 `poll_until` | multi-channel I/O, a scheduler |

    Dimensions the guide compares, which you should be able to explain for `tiny`: **context compaction · session storage · tool design · planning modes · multi-agent delegation**.
    """),
    md("""
    ## 🧠 Observability & evaluation tools

    Your JSONL `Tracer` (M15) and `evaluation.py` (M11) are minimal versions of:
    - **Tracing:** Langfuse, LangSmith, Arize Phoenix, Helicone, Pydantic Logfire. Most speak **OpenTelemetry**, so one trace format works with many backends.
    - **Evals:** Ragas (RAG metrics), DeepEval (pytest-style LLM tests), promptfoo (prompt and red-team suites).

    *Stretch:* convert your JSONL trace events into OpenTelemetry-style spans (`trace_id`, `span_id`, `parent_span_id`, `name`, `start`/`end`, `attributes`).

    ## 🧠 Use cases (roadmap.sh)
    | Use case | Pattern you'd use | Key risks |
    |---|---|---|
    | **Web scraping / extraction** | fetch → parse → structured output (Pydantic model) → validate | site terms and robots.txt, injection in page text (M15) |
    | **NPC / game AI** | persona + memory + a *small* action set, often a state machine with an LLM inside the nodes (M16) | latency, staying in character, cost per player |
    | **Personal assistant** | always-on harness + scheduled checks + approvals | privacy, excessive agency |
    | Docs Q&A, research, data analysis, coding, support triage… | see the Stage 3 briefs | n/a |
    """),
    md("## 🔬 Explore (live): the same port against your local model"),
    code('''
    def _live():
        from pydantic_ai.models.openai import OpenAIChatModel
        from pydantic_ai.providers.openai import OpenAIProvider
        cfg = llm_config()
        model = OpenAIChatModel(cfg["model"], provider=OpenAIProvider(base_url=cfg["base_url"], api_key=cfg["api_key"]))

        def multiply(a: float, b: float) -> float:
            """Multiply two numbers."""
            return a * b

        result = run_sync(build_agent(model, [add, multiply], "Use the tools for arithmetic."), "What is (17 + 25) * 3?")
        for step in to_trajectory(result.all_messages()):
            print(step)
        print("usage:", result.usage)
    live(_live)
    '''),
] + footer(
    "M17",
    [
        "Name two things Pydantic AI gave you for free and two things it hid that you understood only because you'd built them.",
        "If you started a production agent tomorrow, would you use a framework, `agentkit`, or both? Where exactly is the boundary?",
        "Pick one harness from the guide. Which single feature would you port into `agentkit` first, and why?",
        "Your trace has to go to Langfuse *and* your JSONL files. What abstraction makes that easy? (Hint: S2-M7's `EventBus`.)",
    ],
    "Use `FEATURE_MAP` as a backlog: every `missing` entry is a candidate for an `agentkit` feature, or a deliberate non-goal. Record the decision in `stage2_sdk/DESIGN.md` → Decision log.",
)

if __name__ == "__main__":
    write_notebook("17_frameworks_harnesses", cells)
