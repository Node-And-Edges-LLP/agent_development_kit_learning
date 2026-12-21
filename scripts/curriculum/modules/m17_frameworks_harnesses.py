"""M17 · Frameworks & Harnesses. Research: docs/research/frameworks-and-harnesses.md (verified 2026-12-17; facts re-checked 2026-12-21).

Run:  uv run python scripts/curriculum/modules/m17_frameworks_harnesses.py [--force]
Needs the notebooks group's `pydantic-ai-slim[openai]` (installed by `uv sync`).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nbtools import REF, code, footer, header, hints, md, takeaways, task_card, write_notebook  # noqa: E402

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

    ⚠️ The **OpenAI Assistants API** (named on roadmap.sh) is gone: OpenAI announced its deprecation on 26 August 2025 and shut it down on
    **26 August 2026**. Its replacement is the **Responses API** (plus the Conversations API). Treat any Assistants tutorial as historical.

    We use **Pydantic AI** here because it talks to any OpenAI-compatible server (your Ollama), and its `FunctionModel` plays the same role as your `ScriptedLLM`.

    **Why it matters:** in a job you'll usually work inside a framework. Knowing which parts are "your M01 loop with nicer types" and which are
    genuinely new (durable execution, tracing integrations, approval flows) lets you debug it, test it offline and decide when *not* to use it.

    **Analogy:** you've built a car engine from parts in a workshop. Now you're test-driving production cars. You'll recognise every component
    under the bonnet, and you can tell which features are real engineering and which are just a nicer dashboard.

    ```
    your tiny agent (M01–M15)                      the same agent in Pydantic AI
    ─────────────────────────                      ─────────────────────────────
    ScriptedLLM / LLM          ──── model ────►     FunctionModel / OpenAIChatModel
    function_schema(fn) (M07)  ──── tools ────►     Agent(model, tools=[fn])   (schema from type hints + docstring)
    TinyAgent.run loop         ──── loop  ────►     agent.run_sync(prompt)
    trajectory list (M11)      ◄─ to_trajectory ─   result.all_messages()   (ModelRequest / ModelResponse with parts)
    ```

    #### Common misconceptions
    - **"A framework makes the agent smarter."** The model is the same; the framework gives you structure, validation, retries and integrations. Bad prompts and bad tools stay bad.
    - **"Framework APIs are stable."** They move fast. Pydantic AI 2.x, for example, removed V1's `MCPServerStdio` in favour of `MCPToolset`. Always check the version you have installed.
    - **"Offline tests need a mock HTTP server."** Pydantic AI ships `TestModel` and `FunctionModel` (and an `ALLOW_MODEL_REQUESTS = False` switch), the same idea as your `ScriptedLLM`.

    > 📚 Sources: [OpenAI deprecations](https://developers.openai.com/api/docs/deprecations) (Assistants API row);
    > Pydantic AI [testing guide](https://pydantic.dev/docs/ai/guides/testing/) and [FunctionModel](https://pydantic.dev/docs/ai/models/function/);
    > the V2 removal of `MCPServerStdio` from the installed package's own `pydantic_ai/_removed_names.py` (v2.82.0; PyPI's latest is 2.83.0). All checked 2026-12-21.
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
    md("""
    ### How this notebook works
    The next cell saves **three exercises** into `tiny/framework_port.py` (17.1–17.3); exercise 17.4 is a table you fill in further down.
    Fill in one function at a time in the `tiny/framework_port.py` cell, re-run it, then run that exercise's ✅ checks.
    """),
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
    md("""
    ### 🧪 Try it first: Pydantic AI's message objects
    A conversation in Pydantic AI is a list of **messages**: a `ModelRequest` (what goes *to* the model) or a `ModelResponse` (what comes back).
    Each holds a list of **parts**. Run this: it builds the objects by hand, without running any agent.
    """),
    code('''
    from pydantic_ai.messages import ModelRequest, ModelResponse, TextPart, ToolCallPart, ToolReturnPart, UserPromptPart

    history = [
        ModelRequest(parts=[UserPromptPart("What is 10 * 4?")]),
        ModelResponse(parts=[ToolCallPart("multiply", {"a": 10, "b": 4}, tool_call_id="x1")]),
        ModelRequest(parts=[ToolReturnPart("multiply", 40, tool_call_id="x1")]),
        ModelResponse(parts=[TextPart("10 * 4 = 40")]),
    ]
    for msg in history:
        for part in msg.parts:
            print(f"{type(msg).__name__:14} {type(part).__name__:15} {part.part_kind}")

    call = history[1].parts[0]
    print(call.tool_name, call.args_as_dict(), call.tool_call_id)
    print(ToolCallPart("multiply", '{"a": 1, "b": 2}').args_as_dict())   # args may arrive as a JSON string: args_as_dict() handles both
    '''),
    md("""
    ### 🧪 Try it first: a closure that remembers where it is
    `FunctionModel` calls your function once per model request, with no "turn number" argument. A closure over a list (or a counter)
    remembers the position between calls. This demo hands out queue tickets, not model replies.
    """),
    code('''
    def make_ticket_machine(tickets):
        queue = list(tickets)                 # each machine gets its own copy
        def next_ticket():
            if not queue:
                raise RuntimeError("no tickets left")
            return queue.pop(0)
        return next_ticket

    machine = make_ticket_machine(["A1", "A2"])
    print(machine(), machine())
    try:
        machine()
    except RuntimeError as e:
        print("RuntimeError:", e)
    '''),
    task_card(
        "17.1", "a scripted model for Pydantic AI (`scripted_model`)",
        "Build a `FunctionModel` that plays back canned replies in order, like your `ScriptedLLM`.",
        [("[{'tool_call': {'name': 'add', 'arguments': {'a': 2, 'b': 3}, 'id': 'c1'}}, '2 + 3 = 5']",
          "1st request → a ToolCallPart for add(2, 3); 2nd request → TextPart '2 + 3 = 5'"),
         ("[] (no replies)", "the first request raises RuntimeError('scripted model ran out of replies')")],
        [
            "Copy the replies into a queue that lives in the enclosing function (a closure).",
            "Define an inner function taking `(messages, info)`: it's called once per model request.",
            "If the queue is empty, raise `RuntimeError` with the message from the docstring.",
            "Take the next reply. A string becomes a `ModelResponse` with one `TextPart`.",
            "A dict becomes a `ModelResponse` with one `ToolCallPart(name, arguments, tool_call_id=id)`.",
            "Return `FunctionModel(inner_function)`.",
        ],
        [
            "the error message must contain `ran out`",
            "each `scripted_model(...)` call needs its own queue (don't share state between models)",
            "the tool call's `id` becomes the `tool_call_id`",
        ],
        ["scripted_model fails loudly when out of replies", "tiny agent ported to Pydantic AI (offline)"],
        concepts="closures, `ModelResponse(parts=[...])`, `TextPart(text)`, `ToolCallPart(name, args, tool_call_id=...)`, `FunctionModel(fn)`",
    ),
    hints(
        """
        This is your `ScriptedLLM` again, but the framework now owns the loop: it calls *your* function whenever it needs the model's next turn.
        All you control is "given the conversation so far, what does the model say next?", and a scripted model ignores the conversation.
        """,
        """
        - The 🧪 ticket-machine cell above is the shape you need: a list copied in the outer function, `pop(0)` in the inner one.
        - `isinstance(reply, str)` tells the two reply kinds apart; for the dict, read `reply["tool_call"]`.
        - The inner function's arguments are `(messages, info)`; you don't need to use either.
        """,
        """
        ```
        function scripted_model(replies):
            queue ← copy of replies
            function respond(messages, info):
                if queue is empty: raise RuntimeError("scripted model ran out of replies")
                reply ← take the first item of queue
                if reply is a string: return ModelResponse with one TextPart(reply)
                call ← reply["tool_call"]
                return ModelResponse with one ToolCallPart(call.name, call.arguments, tool_call_id = call.id)
            return FunctionModel(respond)
        ```
        """,
    ),
    task_card(
        "17.2", "build the agent (`build_agent`)",
        "Create a Pydantic AI `Agent` from a model, a list of plain Python functions and instructions.",
        [("build_agent(model, [add], instructions='Use tools for arithmetic.')", "an Agent that offers the model an `add` tool with properties a and b")],
        [
            "Call `Agent` with the model as its first argument.",
            "Pass the instructions with the `instructions=` keyword.",
            "Pass the functions with `tools=`. Pydantic AI reads each function's type hints and docstring to build its schema.",
            "Return the agent.",
        ],
        [
            "the tool's description must be the docstring (`Add two integers.`)",
            "its JSON schema must have exactly the properties `a` and `b`",
        ],
        ["the framework builds the same tool schema you built in M07", "scripted_model fails loudly when out of replies"],
        concepts="`pydantic_ai.Agent(model, instructions=..., tools=[...])`",
    ),
    hints(
        """
        In M07 you wrote `function_schema(fn)` to turn type hints and a docstring into a JSON schema. The framework does exactly that for you.
        That's why this exercise is one line: the interesting part is the check, which looks at the schema the framework produced.
        """,
        """
        The stub's docstring names the call. `instructions` is the Pydantic AI name for what you called the system prompt.
        """,
        """
        ```
        function build_agent(model, tools, instructions):
            return Agent(model, instructions = instructions, tools = list of tools)
        ```
        """,
    ),
    code('''
    from tiny.framework_port import scripted_model, build_agent, to_trajectory

    def add(a: int, b: int) -> int:
        """Add two integers."""
        return a + b

    def _schema():
        seen = {}
        def spy(messages, info):
            seen["tools"] = {t.name: t for t in info.function_tools}
            from pydantic_ai.messages import ModelResponse, TextPart
            return ModelResponse(parts=[TextPart("ok")])
        from pydantic_ai.models.function import FunctionModel
        run_sync(build_agent(FunctionModel(spy), [add]), "hi")
        t = seen["tools"]["add"]
        return expect(t.description, "Add two integers.", "tool description") and expect(set(t.parameters_json_schema["properties"]), {"a", "b"}, "tool parameters")
    check("the framework builds the same tool schema you built in M07", _schema,
          hint="KeyError 'add'? Pass the functions themselves in tools=[...] (not their names or results).")

    def _runs_out():
        try:
            run_sync(build_agent(scripted_model([]), [add]), "hi")
        except RuntimeError as e:
            return "ran out" in str(e)
    check("scripted_model fails loudly when out of replies", _runs_out,
          hint="Raise RuntimeError('scripted model ran out of replies') inside the function FunctionModel calls, not when scripted_model() is built.")
    '''),
    md("""
    #### Worked example: what `result.all_messages()` contains for "What is 2+3?"
    | # | Message | Part(s) | Who produced it |
    |---|---|---|---|
    | 1 | `ModelRequest` | `UserPromptPart("What is 2+3?")` (the instructions travel on the request, not as a part) | your prompt |
    | 2 | `ModelResponse` | `ToolCallPart("add", {"a": 2, "b": 3}, tool_call_id="c1")` | your scripted model, request 1 |
    | 3 | `ModelRequest` | `ToolReturnPart("add", 5, tool_call_id="c1")` | the framework ran `add` for you |
    | 4 | `ModelResponse` | `TextPart("2 + 3 = 5")` | your scripted model, request 2 → `result.output` |

    Compare it with your own trajectory format from M11: `user → tool_call → observation → answer`. **Same four concepts, different class names.**
    That translation is exercise 17.3.
    """),
    task_card(
        "17.3", "translate the framework's history into your trajectory format (`to_trajectory`)",
        "Turn `result.all_messages()` into the list of dicts your M11 evaluation code understands.",
        [("the four messages in the table above", "[{'kind': 'user', ...}, {'kind': 'tool_call', 'tool': 'add', 'args': {'a': 2, 'b': 3}}, "
                                                  "{'kind': 'observation', 'tool': 'add', 'content': '5'}, {'kind': 'answer', 'content': '2 + 3 = 5'}]")],
        [
            "Go through the messages in order, and through each message's `.parts` in order.",
            "Look at the type of each part and build the matching dict from the docstring.",
            "Skip any other part types.",
            "Return the list.",
        ],
        [
            "the observation's content is a **string** (`'5'`, not `5`)",
            "tool-call args come out as a dict even if the model sent a JSON string",
            "order is preserved exactly",
        ],
        ["tiny agent ported to Pydantic AI (offline)"],
        concepts="nested `for` loops, `isinstance`, `part.tool_name`, `part.args_as_dict()`, `part.content`",
    ),
    hints(
        """
        You don't need to care whether a part sits in a request or a response: the **part type** alone tells you what kind of trajectory step it is.
        """,
        """
        - Use `isinstance(part, ToolCallPart)` and friends (already imported in the cell). `type(part).__name__` is handy for debugging.
        - The 🧪 message-objects cell shows `tool_name`, `args_as_dict()` and `content` on real parts.
        - Wrap the observation in `str(...)`; the tool returned an `int`.
        """,
        """
        ```
        function to_trajectory(messages):
            steps ← []
            for each message in messages:
                for each part in message.parts:
                    if part is a UserPromptPart:  append { kind: "user", content: string of part.content }
                    elif part is a ToolCallPart:  append { kind: "tool_call", tool: part.tool_name, args: part's args as a dict }
                    elif part is a ToolReturnPart: append { kind: "observation", tool: part.tool_name, content: string of part.content }
                    elif part is a TextPart:      append { kind: "answer", content: part.content }
            return steps
        ```
        """,
    ),
    code('''
    def _port():
        model = scripted_model([{"tool_call": {"name": "add", "arguments": {"a": 2, "b": 3}, "id": "c1"}}, "2 + 3 = 5"])
        result = run_sync(build_agent(model, [add], instructions="Use tools for arithmetic."), "What is 2+3?")
        return expect(result.output, "2 + 3 = 5", "result.output") and expect(to_trajectory(result.all_messages()), [
            {"kind": "user", "content": "What is 2+3?"},
            {"kind": "tool_call", "tool": "add", "args": {"a": 2, "b": 3}},
            {"kind": "observation", "tool": "add", "content": "5"},
            {"kind": "answer", "content": "2 + 3 = 5"},
        ], "to_trajectory(result.all_messages())")
    check("tiny agent ported to Pydantic AI (offline)", _port,
          hint="Compare the expected and actual lists step by step: a missing step usually means one part type isn't handled; '5' vs 5 means a missing str().")
    '''),
    md("""
    ## 🗺️ Map the framework back to your code

    Fill in `FEATURE_MAP`: for each feature, where it lives in **Pydantic AI**, in your **`tiny/`** and in **`agentkit`**.
    Use the Pydantic AI docs and your own files. `"missing"` is a valid answer, and the interesting one: decide whether you'd add it to agentkit.
    """),
    task_card(
        "17.4", "the feature map (`FEATURE_MAP`)",
        "For each of the 10 features, name where it lives in Pydantic AI, in your `tiny/` package and in `agentkit`.",
        [("\"agent loop\"", "(\"Agent.run / run_sync\", \"tiny/agent.py TinyAgent.run\", \"agentkit.agent.Agent.run\")  (given)")],
        [
            "For the Pydantic AI column, look the feature up in the Pydantic AI docs (the API names below are for the version printed at the top).",
            "For the `tiny/` column, find the file and function where you built it (search your `tiny/` folder), or write `missing`.",
            "For the `agentkit` column, look in `stage2_sdk/src/agentkit/` (stubs count: the spec is in the docstrings), or write `missing`.",
            "Replace every `\"TODO\"`. Keep three entries per feature.",
        ],
        [
            "at least 10 features, each a 3-tuple",
            "no empty strings and no `TODO` left anywhere",
            "`missing` is accepted: it's an honest answer, not a failure",
        ],
        ["FEATURE_MAP fully filled in"],
        concepts="the Pydantic AI docs, your own `tiny/` files, `stage2_sdk/src/agentkit/`",
    ),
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
    '''),
    hints(
        """
        This is a research exercise, not a coding one. The goal is to see that each framework feature is a concept you've met:
        M07 (schemas), the `ScriptedLLM` (offline tests), M04 (history), M08 (MCP), M12 (multi-agent), M15 (retries, tracing, approval).
        """,
        """
        Pydantic AI docs pages worth opening (titles from the docs index, checked 2026-12-21): *Function Tools*, *Retries*, *Testing*,
        *Messages and Chat History*, *Output*, *Observability* (Logfire / OpenTelemetry), *MCP → Client*, *Multi-Agent Patterns*,
        *Deferred Tools* (human approval). In this version MCP servers are `MCPToolset`s (V1's `MCPServerStdio` was removed), and a tool can be marked as
        needing approval. Then search your own code, e.g. `grep -rn "def " tiny/` in a terminal.
        """,
        """
        ```
        for each feature in FEATURE_MAP:
            pydantic_ai ← the class / argument / docs page that provides it
            tiny        ← "tiny/<file>.py <function or class>"  or  "missing"
            agentkit    ← "agentkit.<module> <name>"           or  "missing"
            replace the ("TODO", "TODO", "TODO") tuple with (pydantic_ai, tiny, agentkit)
        afterwards: every "missing" in the agentkit column is a backlog item or a deliberate non-goal
        ```
        """,
    ),
    code('''
    check("FEATURE_MAP fully filled in", lambda: len(FEATURE_MAP) >= 10 and all(
        len(v) == 3 and all(x.strip() and "TODO" not in x for x in v) for v in FEATURE_MAP.values()),
          hint="Every feature needs three non-empty strings and no 'TODO' left. 'missing' is a valid answer.")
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

    **Analogy:** the model is an engine; the harness is the rest of the vehicle. The same engine can power a scooter (Pi), a delivery van with a
    dispatch office (OpenCode) or a bus that runs a timetable on its own (OpenClaw).

    ```
    ┌──────────────────────────── harness ────────────────────────────┐
    │ channels / UI · session storage · context compaction · scheduler │
    │ tools + permissions · skills / memory · subagents · tracing      │
    │                     ┌──────────────┐                             │
    │                     │  model (LLM) │  ← the only part you rent   │
    │                     └──────────────┘                             │
    └──────────────────────────────────────────────────────────────────┘
    ```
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
    md("""
    ## 🔬 Explore (live): the same port against your local model

    Same `build_agent` and `to_trajectory`, but now with `OpenAIChatModel` pointed at your server instead of the scripted model.
    **What to look for:** does the model call `add` *and then* `multiply` (two tool calls), or try to do it in its head? Is the final answer 126?
    Compare `usage` (requests, tool calls, tokens) with what your own `tiny` agent spends on the same question.
    """),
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
    takeaways(
        [
            "Frameworks wrap the same pieces you built: a model interface, tool schemas from type hints, a loop, and a message history.",
            "`FunctionModel` is Pydantic AI's `ScriptedLLM`: script the model and test the whole agent offline.",
            "Translating a framework's history into your own trajectory format keeps your evaluation code framework-independent.",
            "The harness (storage, compaction, scheduling, channels, permissions) shapes an agent as much as the model does.",
            "Framework APIs move monthly (Pydantic AI 2.x renamed its MCP classes; OpenAI's Assistants API is shut down): check versions and dates.",
        ],
        {
            "Framework": "a library that provides the agent loop, tools and integrations (Pydantic AI, LangGraph, OpenAI Agents SDK…)",
            "Harness": "the full runtime around a model: UI or channels, storage, compaction, tools, scheduling",
            "FunctionModel": "a Pydantic AI model whose replies come from a Python function you write",
            "ModelRequest / ModelResponse": "Pydantic AI's messages to and from the model; each holds a list of parts",
            "Part": "one piece of a message: user prompt, text, tool call, tool return…",
            "OpenTelemetry": "the vendor-neutral standard for traces and spans that most tracing tools accept",
            "Responses API": "OpenAI's current API for agents and tools, which replaced the Assistants API",
        },
        [
            "Port a small agent to Pydantic AI and test it offline with a scripted model",
            "Read a framework's message history and map it onto your own trajectory format",
            "Say, for any framework feature, where you built the same idea in `tiny/` (or that it's missing)",
            "Compare harnesses on compaction, storage, tools, planning and delegation",
            "Check a framework's installed version and its docs before trusting a tutorial",
        ],
    ),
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
