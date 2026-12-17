"""Original Stage 1 modules (generated 2026-12-17). Edit here, then regenerate one notebook:

    uv run python scripts/curriculum/modules/core_m06_m10.py 03_reasoning [--force]

`--force` overwrites the notebook: only do that if the learner hasn't started it (it holds their solutions).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nbtools import REF, code, footer, header, md, write_notebook  # noqa: E402

MODULES = {}

TOOLBOX = '''
def multiply(a: float, b: float) -> float:
    """Multiply two numbers."""
    return float(a) * float(b)


def get_weather(location: str) -> str:
    """Get the current weather for a location."""
    return f"Weather in {location}: Sunny, 24°C"   # fake but deterministic
'''

# =============================================================================== M06
MODULES["06_tools"] = header(
    "M06", "Tools (Prompt-Based)", "Ch5 · Tools", 75,
    [
        "Explain how an LLM 'uses' a tool: it only **writes text asking for a call**, and *your code* runs it",
        "Build a `Tools` registry: describe → parse → execute → observe",
        "Handle failures (bad JSON, unknown tools, exceptions) as **observations** the model can recover from",
        "Add human-in-the-loop approval for dangerous tools",
        "Give `TinyAgent` hands: one tool round-trip",
    ],
    [
        f"Book Ch5 · reference: [{REF}/chapter05/chapter05.ipynb]({REF}/chapter05/chapter05.ipynb) and `src/illustrated_agents/tools.py`",
        "Use a model **without** native tool calling here (`LLM_MODEL_TEXT_ONLY`, e.g. Gemma 3) to see the raw mechanics",
    ],
    "Tool definition (name, description, I/O schema, error handling, usage examples) · Examples of tools",
) + [
    md("""
    ## 🧠 Concepts: the tool-use cycle

    ```
    1. DEFINE    system prompt lists tools: `multiply`: Multiply two numbers…
    2. CALL      model writes:  {"tool": "multiply", "kwargs": {"a": 6, "b": 7}}
    3. PARSE     your code extracts the JSON from free text
    4. EXECUTE   your code runs multiply(a=6, b=7) → 42
    5. OBSERVE   result goes back into memory: "OBSERVATION: 42"
    6. ANSWER    model reads the observation and answers
    ```

    **Errors are observations too.** If the model calls a tool that doesn't exist or passes bad arguments, don't crash.
    Return the error as text so the model can correct itself. This one decision makes agents much more robust.

    **A good tool definition has** a clear name, a description saying *when* to use it, typed parameters,
    predictable output, and error messages written for the model.
    """),
    code(TOOLBOX),
    code('''
    %%writefile tiny/tools.py
    import json
    from typing import Any, Callable

    from tiny.llm import Response


    class Tools:
        """Prompt-based tool registry: tools are described in the system prompt, calls are parsed from text."""

        def __init__(self, requires_approval: list[str] | None = None,
                     approve: Callable[[str, dict], bool] | None = None):
            self.registry: dict[str, dict] = {}
            self.requires_approval = requires_approval or []
            self.approve = approve or (lambda name, kwargs: input(f"Allow {name}({kwargs})? [y/N] ").strip().lower() in ("y", "yes"))

        def add_tool(self, name: str, func: Callable, description: str = "") -> None:
            """Register a tool. If no description is given, use the function's docstring."""
            # TODO
            raise NotImplementedError

        @property
        def descriptions(self) -> str:
            """One line per tool: `name`: description"""
            # TODO
            raise NotImplementedError

        @property
        def prompt(self) -> str:
            return (
                "\\n# Tools\\n\\nIf needed, you can use ONLY these tools:\\n\\n"
                f"{self.descriptions}\\n\\n"
                'To use a tool, respond with JSON only: {"tool": "name", "kwargs": {"param": "value"}}\\n'
            )

        def parse(self, response: Response) -> Response:
            """If the text contains '"tool"', take the substring from the first '{' to the last '}' and json.loads it
            into response.tool_call. If that fails, set tool_call = {"error": "<why>"} instead of crashing.
            Return the response."""
            # TODO
            raise NotImplementedError

        def execute(self, response: Response) -> Any:
            """Run the tool. Never raise. Return a helpful string instead:
            - tool_call has "error"        → "Invalid tool call: <error>. Reply with valid JSON."
            - unknown tool                 → "Tool '<name>' not found. Available: a, b"
            - needs approval, not approved → "Tool '<name>' was denied by the user."
            - the function raises          → "Error running <name>: <ExcType>: <msg>"
            """
            # TODO
            raise NotImplementedError

        def observation(self, result: Any) -> tuple[str, str]:
            return "user", f"OBSERVATION: {result}"

        def is_done(self, response: Response) -> bool:
            """Done when there is no tool_call, or the tool is "final_answer"
            (then put its kwargs into response.content: a str as-is, or a dict's "answer" value)."""
            # TODO
            raise NotImplementedError

        @property
        def schemas(self) -> list | None:
            return None  # only used by native tool calling (M07)
    '''),
    code('''
    from tiny.llm import Response
    from tiny.tools import Tools

    t = Tools(requires_approval=["get_weather"], approve=lambda n, k: False)
    t.add_tool("multiply", multiply)
    t.add_tool("get_weather", get_weather, "Weather lookup")
    t.add_tool("boom", lambda: 1 / 0, "explodes")

    check("descriptions use docstring fallback", lambda: "`multiply`: Multiply two numbers." in t.descriptions)
    check("parse finds JSON inside chatter", lambda: t.parse(Response(content='Sure! {"tool": "multiply", "kwargs": {"a": 6, "b": 7}} :)')).tool_call
          == {"tool": "multiply", "kwargs": {"a": 6, "b": 7}})
    check("parse leaves plain text alone", lambda: t.parse(Response(content="Hello there")).tool_call is None)
    check("bad JSON becomes an error, not a crash", lambda: "error" in t.parse(Response(content='{"tool": "multiply", kwargs}')).tool_call)
    check("execute runs the tool", lambda: t.execute(Response(tool_call={"tool": "multiply", "kwargs": {"a": 6, "b": 7}})) == 42)
    check("unknown tool → helpful message", lambda: "not found" in t.execute(Response(tool_call={"tool": "nope"})))
    check("exceptions → observation", lambda: "ZeroDivisionError" in t.execute(Response(tool_call={"tool": "boom", "kwargs": {}})))
    check("approval can deny", lambda: "denied" in t.execute(Response(tool_call={"tool": "get_weather", "kwargs": {"location": "x"}})))
    check("final_answer ends the loop", lambda: (
        t.is_done(r := Response(tool_call={"tool": "final_answer", "kwargs": "42"})) and r.content == "42"))
    '''),
    md("## 🛠️ Exercise 6.2: `TinyAgent` with one tool round-trip"),
    code('''
    %%writefile tiny/agent.py
    from tiny.llm import LLM, Response
    from tiny.memory import Memory
    from tiny.tools import Tools
    from tiny.trajectory import Trajectory


    class TinyAgent:
        def __init__(self, llm: LLM, tools: Tools, memory: Memory | None = None,
                     system_prompt: str = "You are a helpful assistant."):
            self.llm, self.tools = llm, tools
            self.memory = memory if memory is not None else Memory()
            self.trajectory = Trajectory()
            self.memory.add("system", system_prompt + "\\n" + self.tools.prompt)

        def _generate(self) -> Response:
            """Call the LLM with all messages AND tools=self.tools.schemas; store the assistant reply
            (content + raw tool_call) in memory; then return self.tools.parse(response)."""
            # TODO
            raise NotImplementedError

        def run(self, task: str) -> str:
            """user msg → generate → if done: record & return content.
            Else: execute, add the observation to memory (pass tool_call_id=response.tool_call.get("id"); it's None
            for prompt-based tools and needed in M07), record the step, generate once more, check is_done, record, return."""
            # TODO
            raise NotImplementedError
    '''),
    code('''
    from tiny.agent import TinyAgent

    def _agent():
        fake = ScriptedLLM(['{"tool": "multiply", "kwargs": {"a": 6, "b": 7}}', "6 × 7 = 42."])
        tools = Tools(); tools.add_tool("multiply", multiply)
        agent = TinyAgent(fake, tools)
        out = agent.run("What is 6 times 7?")
        second = fake.calls[1]["messages"]
        return out == "6 × 7 = 42." and second[-1] == {"role": "user", "content": "OBSERVATION: 42.0"} \\
            and "`multiply`" in second[0]["content"] and len(agent.trajectory.steps) == 2
    check("agent: call → observe → answer", _agent)

    def _live():
        from tiny.llm import LLM
        tools = Tools(); tools.add_tool("multiply", multiply); tools.add_tool("get_weather", get_weather)
        agent = TinyAgent(LLM(**llm_config(text_only=True)), tools)
        print(agent.run("What's 12.5 times 8?"))
        for m in agent.memory.get_messages(): print(m["role"].upper(), "→", str(m["content"])[:200])
    live(_live)
    '''),
] + footer(
    "M06",
    [
        "The model never *runs* anything. So what exactly is 'tool use' from the model's point of view?",
        "Why turn exceptions into observations instead of raising? When *should* the agent crash instead?",
        "Rewrite the `get_weather` description so the model knows *when* to use it and what it returns.",
        "What can go wrong with 'first `{` to last `}`' parsing? Find an input that breaks it.",
    ],
    "`agentkit` uses an `@tool` decorator, validates arguments against the schema *before* calling, and makes approval a pluggable policy instead of `input()`.",
)

# =============================================================================== M07
MODULES["07_native_tool_calling"] = header(
    "M07", "Native Function Calling", "Ch5 · Tools (native)", 60,
    [
        "Generate JSON-Schema tool definitions from Python type hints and docstrings",
        "Understand the native protocol: `tools` in the request, `tool_calls` in the reply, `role: tool` results with `tool_call_id`",
        "Build `NativeTools` as a drop-in replacement for `Tools`",
    ],
    [f"Book Ch5 · reference: [{REF}/chapter05/chapter05_native_tool_calling.ipynb]({REF}/chapter05/chapter05_native_tool_calling.ipynb)"],
    "LLM native function calling · Input/output schema",
) + [
    md("""
    ## 🧠 Concepts: what the "magic" really is

    Models fine-tuned for tool use receive tool **schemas** (JSON Schema) in the request. The server's chat template
    renders them into the prompt, and the model emits a *structured* `tool_calls` field instead of free text:

    ```json
    {"role": "assistant", "content": null,
     "tool_calls": [{"id": "call_1", "type": "function",
                     "function": {"name": "multiply", "arguments": "{\\"a\\": 6, \\"b\\": 7}"}}]}
    ```

    You execute it and reply with `{"role": "tool", "tool_call_id": "call_1", "content": "42"}`.
    The `tool_call_id` links results to calls. That matters when a model makes **parallel** calls.

    Same cycle as M06, but parsing is done by the model and server instead of your regex.
    """),
    code(TOOLBOX),
    code('''
    %%writefile tiny/native_tools.py
    import inspect
    import json
    import typing
    from typing import Callable

    from tiny.llm import Response
    from tiny.tools import Tools

    TYPE_MAP = {str: "string", int: "integer", float: "number", bool: "boolean", list: "array", dict: "object"}


    def tool_to_schema(func: Callable, name: str | None = None) -> dict:
        """OpenAI-style schema:
        {"type": "function", "function": {"name", "description" (docstring), "parameters":
            {"type": "object", "properties": {p: {"type": ...}}, "required": [params without defaults]}}}
        Unknown annotations → "string". typing.Literal["a", "b"] → {"type": "string", "enum": ["a", "b"]}.
        """
        # TODO (hints: inspect.signature, typing.get_origin / typing.get_args)
        raise NotImplementedError


    class NativeTools(Tools):
        @property
        def schemas(self) -> list[dict]:
            """One schema per registered tool, using the REGISTERED name and the REGISTERED description
            (fall back to the docstring if the registered description is empty)."""
            # TODO
            raise NotImplementedError

        @property
        def prompt(self) -> str:
            return ""  # the schemas travel in the request, not the prompt

        def parse(self, response: Response) -> Response:
            """Raw OpenAI tool_call → {"tool": name, "kwargs": dict, "id": call id}.
            "arguments" may be a JSON string OR already a dict (Ollama). No tool_call → unchanged.
            Return a NEW Response. Don't mutate the raw tool_call dict: memory already stores it."""
            # TODO
            raise NotImplementedError

        def observation(self, result) -> tuple[str, str]:
            return "tool", str(result)

        def is_done(self, response: Response) -> bool:
            return not response.tool_call
    '''),
    code('''
    from typing import Literal
    from tiny.llm import Response
    from tiny.native_tools import tool_to_schema, NativeTools

    def get_forecast(location: str, days: int = 3, unit: Literal["celsius", "fahrenheit"] = "celsius") -> str:
        """Get a multi-day weather forecast."""

    check("schema from signature + docstring", lambda: tool_to_schema(get_forecast) == {
        "type": "function", "function": {"name": "get_forecast", "description": "Get a multi-day weather forecast.",
        "parameters": {"type": "object", "properties": {"location": {"type": "string"}, "days": {"type": "integer"},
                       "unit": {"type": "string", "enum": ["celsius", "fahrenheit"]}}, "required": ["location"]}}})

    nt = NativeTools(); nt.add_tool("times", multiply)
    check("schemas use the registered name", lambda: nt.schemas[0]["function"]["name"] == "times")
    RAW_CALL = {"id": "c1", "type": "function", "function": {"name": "times", "arguments": '{"a": 6, "b": 7}'}}
    check("parse a native tool call (string args)", lambda: nt.parse(Response(tool_call=RAW_CALL)).tool_call == {"tool": "times", "kwargs": {"a": 6, "b": 7}, "id": "c1"})
    check("parse a native tool call (dict args)", lambda: nt.parse(Response(tool_call={"id": "c2", "function": {"name": "times", "arguments": {"a": 1, "b": 2}}})).tool_call["kwargs"] == {"a": 1, "b": 2})
    '''),
    md("## ✅ Your M06 `TinyAgent` works unchanged with `NativeTools`. Check it:"),
    code('''
    from tiny.agent import TinyAgent

    def _agent():
        fake = ScriptedLLM([{"content": "", "tool_call": RAW_CALL}, "It's 42."])
        agent = TinyAgent(fake, nt)
        out = agent.run("6 times 7?")
        msgs = fake.calls[1]["messages"]
        return (out == "It's 42." and fake.calls[0]["tools"] == nt.schemas
                and msgs[-2]["tool_calls"] == [RAW_CALL]
                and msgs[-1] == {"role": "tool", "content": "42.0", "tool_call_id": "c1"})
    check("native round-trip with tool_call_id", _agent)

    def _live():
        from tiny.llm import LLM
        tools = NativeTools(); tools.add_tool("multiply", multiply); tools.add_tool("get_weather", get_weather)
        agent = TinyAgent(LLM(**llm_config()), tools)
        print(agent.run("What's the weather in Chennai?"))
        print(agent.trajectory.steps)
    live(_live)
    '''),
] + footer(
    "M07",
    [
        "Compare prompt-based (M06) vs native tool calling: reliability, portability, token cost, debuggability.",
        "Why does `tool_call_id` exist? Describe a parallel-tool-call scenario where it's essential.",
        "Our agent only handles the *first* tool call. What would you change to support parallel calls?",
    ],
    "`agentkit` builds schemas once at registration (`@tool`), supports nested types / dataclasses, handles parallel tool calls, and validates arguments against the schema.",
)

# =============================================================================== M08
MODULES["08_mcp"] = header(
    "M08", "Model Context Protocol (MCP)", "Ch5 · Tools & MCP", 60,
    [
        "Explain MCP hosts, clients and servers, and why a standard protocol helps",
        "Write an MCP server exposing tools",
        "Write an `MCPTools` adapter so *any* MCP server's tools plug into `TinyAgent`",
    ],
    [
        f"Book Ch5 · reference: [{REF}/chapter05/chapter05_mcp.ipynb]({REF}/chapter05/chapter05_mcp.ipynb) and `src/illustrated_agents/mcp.py`",
        "Spec: https://modelcontextprotocol.io",
    ],
    "MCP hosts · MCP client · MCP servers · Creating MCP servers · Deployment modes (local / remote)",
) + [
    md("""
    ## 🧠 Concepts

    Without a standard, every agent framework writes its own integration for every service (N×M work).
    **MCP** defines one protocol so that any **host** (your agent app) uses a **client** to talk to any **server**
    (which exposes *tools*, *resources* and *prompts*).

    ```
    TinyAgent (host) ── MCPTools (client) ──stdio / HTTP──► MCP server ──► files, DBs, APIs…
    ```

    - **stdio transport:** the server is a local subprocess (desktop use).
    - **Streamable HTTP transport:** the server runs remotely (cloud deployment).
    - Servers send their tools **with JSON schemas**, so the client gets native tool definitions for free.

    Requires the `mcp` package (installed with the `notebooks` dependency group).
    """),
    code('''
    %%writefile mcp_servers/toolbox_server.py
    try:                                   # mcp 2.x
        from mcp.server.mcpserver import MCPServer as Server
    except ImportError:                    # mcp 1.x (what the book uses)
        from mcp.server.fastmcp import FastMCP as Server

    mcp = Server("toolbox")


    @mcp.tool()
    def add(a: float, b: float) -> float:
        """Add two numbers."""
        return a + b


    # TODO: add a `multiply(a: float, b: float) -> float` tool
    # TODO: add a `word_count(text: str) -> int` tool


    if __name__ == "__main__":
        mcp.run()  # stdio transport by default
    '''),
    code('''
    %%writefile tiny/mcp_tools.py
    import asyncio
    import sys
    from concurrent.futures import ThreadPoolExecutor

    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    from tiny.native_tools import NativeTools


    def run_sync(coro):
        """Run a coroutine from sync code, even inside Jupyter's already-running event loop."""
        with ThreadPoolExecutor(1) as pool:
            return pool.submit(asyncio.run, coro).result()


    class MCPTools(NativeTools):
        """Registers every tool of a stdio MCP server, using the server's own JSON schemas."""

        def __init__(self, server_script: str, **kwargs):
            super().__init__(**kwargs)
            self.params = StdioServerParameters(command=sys.executable, args=[server_script])
            self.mcp_schemas: dict[str, dict] = {}
            self._load()

        async def _session_call(self, fn):
            async with stdio_client(self.params, errlog=None) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    return await fn(session)

        def _load(self) -> None:
            """List the server's tools; for each: store its input schema in self.mcp_schemas[tool.name]
            and add_tool(tool.name, <a caller>, tool.description).
            The schema attribute is `tool.input_schema` in mcp 2.x and `tool.inputSchema` in 1.x:
            use getattr(tool, "input_schema", None) or tool.inputSchema"""
            # TODO (hint: run_sync(self._session_call(lambda s: s.list_tools())).tools)
            raise NotImplementedError

        def _make_caller(self, name: str):
            """Return a function(**kwargs) that calls the MCP tool and returns result.content[0].text"""
            # TODO (hint: s.call_tool(name, kwargs))
            raise NotImplementedError

        @property
        def schemas(self) -> list[dict]:
            """Native schemas built from the server's inputSchema (not from Python signatures)."""
            # TODO
            raise NotImplementedError
    '''),
    md("Pre-flight: if your server file has an error, the MCP client only says *connection closed*. This shows the real error."),
    code('''
    import subprocess, sys
    r = subprocess.run([sys.executable, "-c", "import runpy; runpy.run_path('mcp_servers/toolbox_server.py', run_name='check')"],
                       capture_output=True, text=True)
    print(r.stderr or "✅ server file imports OK")
    '''),
    code('''
    from tiny.llm import Response
    from tiny.mcp_tools import MCPTools

    mt = MCPTools("mcp_servers/toolbox_server.py")
    print(mt.descriptions)
    check("server exposes add, multiply, word_count", lambda: {"add", "multiply", "word_count"} <= set(mt.registry))
    check("MCP tool call works", lambda: float(mt.execute(Response(tool_call={"tool": "multiply", "kwargs": {"a": 6, "b": 7}}))) == 42)
    check("schemas come from the server", lambda: next(s for s in mt.schemas if s["function"]["name"] == "word_count")
          ["function"]["parameters"]["properties"]["text"]["type"] == "string")
    '''),
    code('''
    def _live():
        from tiny.agent import TinyAgent
        from tiny.llm import LLM
        agent = TinyAgent(LLM(**llm_config()), mt)
        print(agent.run("How many words are in: 'the quick brown fox jumps over the lazy dog'?"))
    live(_live)
    '''),
] + footer(
    "M08",
    [
        "What does MCP standardise, and what does it deliberately leave to the host (e.g. approval, which tools to expose)?",
        "Our adapter opens a new subprocess per call. Why is that slow, and how would a long-lived session fix it?",
        "MCP servers can be written by third parties. What are the security implications of plugging one into your agent?",
    ],
    "`agentkit.mcp` will keep one persistent session, support stdio **and** HTTP transports, and expose MCP tools through the same `ToolRegistry` interface as local tools (S2-M6).",
)

# =============================================================================== M09
MODULES["09_planning_autonomy"] = header(
    "M09", "Planning & Autonomy", "Ch6 · Planning & Reflection", 90,
    [
        "Turn single-shot tool use into an **autonomous loop** with a stopping mechanism",
        "Implement **ReAct** (THOUGHT → ACTION → OBSERVATION) with text parsing",
        "Implement `NativeReAct` for models with native reasoning + tools",
        "Add explicit planning (`PlanAndSolve`) and self-critique (`Reflexion`)",
        "Know the wider architecture zoo: planner-executor, DAG agents, Tree-of-Thought",
    ],
    [
        f"Book Ch6 · reference: [{REF}/chapter06/chapter06.ipynb]({REF}/chapter06/chapter06.ipynb), [{REF}/chapter06/chapter06_native_react.ipynb]({REF}/chapter06/chapter06_native_react.ipynb) and `src/illustrated_agents/planning.py`",
    ],
    "ReAct · Planner-executor · DAG agents · Tree-of-Thought · Observation & reflection",
) + [
    md("""
    ## 🧠 Concepts

    **ReAct** makes the model alternate between *reasoning* and *acting*, one step per turn:

    ```
    THOUGHT: I need the weather first.
    ACTION: {"tool": "get_weather", "kwargs": {"location": "Paris"}}
    OBSERVATION: Sunny, 24°C            ← added by OUR code, never by the model
    THOUGHT: Now I can answer.
    ACTION: {"tool": "final_answer", "kwargs": "It's sunny in Paris."}
    ```

    The **planner** owns the reasoning format (prompt + parsing). The **tools** own acting. The **agent** owns the loop.

    | Architecture | Idea |
    |---|---|
    | ReAct | interleave thought and action, one step at a time |
    | Plan-and-Solve / Planner-Executor | write a plan first, then execute and revise it |
    | Reflexion | periodically critique your own trajectory and correct course |
    | DAG agents | plan as a dependency graph, run independent steps in parallel |
    | Tree-of-Thought | branch several candidate thoughts, evaluate, expand the best (search) |
    """),
    code(TOOLBOX),
    code('''
    %%writefile tiny/planning.py
    import re

    from tiny.llm import Response


    class ReAct:
        def __init__(self, max_steps: int = 10):
            self.max_steps = max_steps

        @property
        def prompt(self) -> str:
            return (
                "\\n# ReAct (Reason and Act)\\n\\nYou perform exactly ONE step per turn, in this format:\\n\\n"
                "THOUGHT: <your reasoning about what to do next>\\n"
                'ACTION: {"tool": "<tool name>", "kwargs": {"param": "value"}}\\n\\n'
                "An OBSERVATION will be provided after each action. Never write the observation yourself.\\n"
                'When you are completely done, use: ACTION: {"tool": "final_answer", "kwargs": "<your final answer>"}\\n'
            )

        def parse(self, response: Response) -> Response:
            """Extract THOUGHT and ACTION sections (regex, DOTALL; a section ends at the next THOUGHT:/ACTION:/OBSERVATION:).
            reasoning = THOUGHT text; content = ACTION text (both .strip()-ped).
            If there is NO ACTION section, leave content unchanged (the model answered directly)."""
            # TODO
            raise NotImplementedError


    class NativeReAct(ReAct):
        """Native reasoning + native tool calls: nothing to prompt, nothing to parse."""

        @property
        def prompt(self) -> str:
            return ""

        def parse(self, response: Response) -> Response:
            return response


    class PlanAndSolve(ReAct):
        """Gives the agent tools to write and tick off its own plan."""

        def __init__(self, tools, max_steps: int = 15):
            super().__init__(max_steps)
            self.plan: list[dict] = []
            tools.add_tool("update_plan", self.update_plan, "Create or overwrite the plan: update_plan(items: list[str])")
            tools.add_tool("mark_done", self.mark_done, "Mark a sub-task complete by 1-based index: mark_done(index: int)")

        @property
        def prompt(self) -> str:
            return super().prompt + "\\n## Planning\\nFor non-trivial tasks call `update_plan` first, then `mark_done` as you go.\\n"

        def update_plan(self, items: list[str]) -> str:
            # TODO: store [{"task": ..., "done": False}], return "Plan updated:\\n" + self.render()
            raise NotImplementedError

        def mark_done(self, index: int) -> str:
            # TODO: return "Plan:\\n" + self.render()
            raise NotImplementedError

        def render(self) -> str:
            """Lines like: "[x] 1. search" / "[ ] 2. summarize" """
            # TODO
            raise NotImplementedError


    class Reflexion:
        """Every `interval` steps, ask the LLM to critique the recent messages and inject the critique."""

        def __init__(self, llm, interval: int = 3):
            self.llm, self.interval = llm, interval

        def reflect(self, memory, step: int) -> None:
            """If step > 0 and step % interval == 0: generate a critique from a system instruction + the last 6
            messages, then memory.add("user", "[Reflection] <critique>")."""
            # TODO
            raise NotImplementedError
    '''),
    code('''
    from tiny.llm import Response
    from tiny.planning import ReAct, PlanAndSolve, Reflexion
    from tiny.memory import Memory
    from tiny.tools import Tools

    TXT = 'THOUGHT: I need the weather.\\nACTION:\\n{"tool": "get_weather", "kwargs": {"location": "Paris"}}'
    check("ReAct parses THOUGHT and ACTION", lambda: (
        (r := ReAct().parse(Response(content=TXT))).reasoning == "I need the weather." and r.content.startswith('{"tool"')))
    check("ReAct keeps direct answers", lambda: ReAct().parse(Response(content="Hello!")).content == "Hello!")

    def _plan():
        p = PlanAndSolve(Tools()); p.update_plan(["search", "summarize"]); out = p.mark_done(1)
        return out == "Plan:\\n[x] 1. search\\n[ ] 2. summarize"
    check("PlanAndSolve renders the plan", _plan)

    def _reflect():
        m = Memory(); m.add("user", "task"); r = Reflexion(ScriptedLLM(["You keep repeating yourself."]), interval=2)
        r.reflect(m, 1); r.reflect(m, 2)
        return m.get_messages()[-1] == {"role": "user", "content": "[Reflection] You keep repeating yourself."} and len(m.get_messages()) == 2
    check("Reflexion injects a critique every N steps", _reflect)
    '''),
    md("## 🛠️ Exercise 9.2: the autonomous `TinyAgent` (the full architecture from the book)"),
    code('''
    %%writefile tiny/agent.py
    from typing import Callable

    from tiny.llm import LLM, Response
    from tiny.memory import Memory
    from tiny.planning import ReAct
    from tiny.tools import Tools
    from tiny.trajectory import Trajectory


    class TinyAgent:
        def __init__(self, llm: LLM, tools: Tools, planner: ReAct | None = None, memory: Memory | None = None,
                     system_prompt: str = "You are a helpful assistant.", reflector=None,
                     on_event: Callable[[str, object], None] | None = None):
            self.llm, self.tools = llm, tools
            self.planner = planner or ReAct()
            self.memory = memory if memory is not None else Memory()
            self.reflector, self.on_event = reflector, on_event
            self.trajectory = Trajectory()
            self.memory.add("system", system_prompt + "\\n" + self.planner.prompt + self.tools.prompt)

        def _emit(self, kind: str, payload) -> None:
            if self.on_event:
                self.on_event(kind, payload)

        def run(self, task: str, **kwargs) -> str:
            """Add the user msg (pass **kwargs to memory.add, used for images in M13), start a trajectory run, then
            loop up to planner.max_steps: result = self._step(); return it if not None;
            after each step call reflector.reflect(memory, step_number) if there is a reflector.
            Fall through → "Max steps reached without completion." """
            # TODO
            raise NotImplementedError

        def _step(self) -> str | None:
            """THOUGHT: generate (tools=self.tools.schemas), store assistant msg, emit("response", response).
            PARSE: planner.parse then tools.parse.
            ANSWER: if tools.is_done → record in trajectory, emit("answer", content), return content.
            Otherwise return self._execute_action(response)."""
            # TODO
            raise NotImplementedError

        def _execute_action(self, response: Response) -> None:
            """ACTION: emit("tool_call", tool_call); execute.  OBSERVATION: observation → memory (with tool_call_id),
            record in trajectory, emit("observation", obs). Return None (keep looping)."""
            # TODO
            raise NotImplementedError
    '''),
    code('''
    from tiny.agent import TinyAgent

    STEPS = [
        'THOUGHT: Need weather.\\nACTION: {"tool": "get_weather", "kwargs": {"location": "Paris"}}',
        'THOUGHT: Need math.\\nACTION: {"tool": "multiply", "kwargs": {"a": 2, "b": 3}}',
        'THOUGHT: Done.\\nACTION: {"tool": "final_answer", "kwargs": "Sunny, and 2×3=6"}',
    ]

    def make_tools():
        t = Tools(); t.add_tool("get_weather", get_weather); t.add_tool("multiply", multiply); return t

    def _loop():
        events = []
        a = TinyAgent(ScriptedLLM(list(STEPS)), make_tools(), ReAct(max_steps=5), on_event=lambda k, p: events.append(k))
        out = a.run("Weather in Paris, and 2*3?")
        s = a.trajectory.steps
        return (out == "Sunny, and 2×3=6" and len(s) == 3 and s[0].thought == "Need weather."
                and "Sunny" in s[0].observation and events.count("tool_call") == 2 and events[-1] == "answer")
    check("autonomous ReAct loop reaches final_answer", _loop)
    check("max_steps stops runaway agents", lambda: TinyAgent(ScriptedLLM(list(STEPS)), make_tools(), ReAct(max_steps=2))
          .run("x") == "Max steps reached without completion.")
    '''),
    code('''
    def _live():
        from tiny.llm import LLM
        from tiny.native_tools import NativeTools
        from tiny.planning import NativeReAct

        print("=== text ReAct (text-only model) ===")
        a = TinyAgent(LLM(**llm_config(text_only=True)), make_tools(), ReAct(max_steps=6),
                      on_event=lambda k, p: print(f"[{k}]", str(p)[:160]))
        print(a.run("What's the weather in Tokyo and Lima? Then multiply the two temperatures."))

        print("\\n=== NativeReAct (native reasoning + tools) ===")
        nt = NativeTools(); nt.add_tool("get_weather", get_weather); nt.add_tool("multiply", multiply)
        b = TinyAgent(LLM(**llm_config(), think=True), nt, NativeReAct(max_steps=6),
                      on_event=lambda k, p: print(f"[{k}]", str(p)[:160]))
        print(b.run("What's the weather in Tokyo and Lima? Then multiply the two temperatures."))
    live(_live)
    '''),
    md("""
    ## 🚀 Stretch (optional, no checks)

    1. **Planner-Executor:** one LLM call produces a numbered plan, then a ReAct agent executes each step with the plan in its prompt.
    2. **DAG agent:** ask for the plan as JSON `{"steps": [{"id", "task", "depends_on": []}]}`, run steps in topological order
       (and in parallel with `concurrent.futures` when independent).
    3. **Tree-of-Thought:** at each step sample 3 candidate THOUGHTs, score them with a judge prompt, expand only the best.
    """),
] + footer(
    "M09",
    [
        "Draw the full loop of your `TinyAgent` with where memory, planner, tools and trajectory are touched.",
        "Compare text ReAct and NativeReAct runs: which was more reliable? Which was easier to debug?",
        "How else could an agent decide it's 'done'? List failure modes of a `final_answer`-only stopping rule.",
        "When is explicit planning (`PlanAndSolve`) worth the extra steps?",
    ],
    "`agentkit.Agent` keeps this loop but turns `on_event` into a typed event stream (used by tracing, UIs and eval), and planners become strategies behind a `Planner` protocol (S2-M4/M5).",
)

# =============================================================================== M10
MODULES["10_skills"] = header(
    "M10", "Skills (SKILL.md)", "Ch5/Ch6 · Skills", 45,
    [
        "Explain skills as **recipes** loaded on demand (progressive disclosure)",
        "Write a `SKILL.md` with frontmatter + instructions",
        "Build a `Skills` registry where activating a skill is just a tool call that returns instructions",
    ],
    [
        f"Book · reference: [{REF}/chapter05/chapter05_skills.ipynb]({REF}/chapter05/chapter05_skills.ipynb) and `src/illustrated_agents/skills/file_analyzer/SKILL.md`",
    ],
    "Prompt engineering (specific, contextual, examples, format) · Context management",
) + [
    md("""
    ## 🧠 Concepts

    A tool *does* something; a **skill** *teaches* the agent how to do something (steps, format, examples).

    Putting every recipe into the system prompt wastes context. **Progressive disclosure** means:
    only each skill's **name + description** is always visible; the **full instructions** are loaded
    when the agent decides to activate the skill. Since "deciding to activate" is exactly what tool calling does,
    a skill can simply be a tool that returns its instructions.

    ```markdown
    ---
    name: meeting_notes
    description: Turn a raw meeting transcript into structured notes with decisions and action items.
    ---
    ## Steps
    1. ...
    ```
    Writing the instructions is **prompt engineering**: be specific, give context, show an example, fix the output format.
    """),
    code('''
    from pathlib import Path
    Path("skills/meeting_notes").mkdir(parents=True, exist_ok=True)
    Path("workspace").mkdir(exist_ok=True)
    Path("workspace/standup.txt").write_text(
        "Priya: API is done, starting the dashboard. Ken: blocked on DB credentials, need them from ops by Friday. "
        "Priya: let's ship v1.2 on Monday. Ken: agreed. Priya will write the release notes.", encoding="utf-8")
    '''),
    code('''
    %%writefile skills/meeting_notes/SKILL.md
    ---
    name: meeting_notes
    description: Turn a raw meeting transcript into structured notes with decisions and action items.
    ---
    ## Steps
    1. Read the transcript with the `read_file` tool.
    2. TODO: write the rest of the recipe yourself: what sections, what format, how to name owners and dates?
    '''),
    code('''
    %%writefile tiny/skills.py
    import inspect
    from pathlib import Path

    from tiny.native_tools import NativeTools


    def parse_frontmatter(text: str) -> dict:
        """'key: value' lines → dict (strip whitespace; ignore lines without ':')."""
        # TODO
        raise NotImplementedError


    class Skills(NativeTools):
        def add_skill(self, path: str) -> None:
            """Read SKILL.md, split on '---' (maxsplit=2) into frontmatter / instructions.
            Register a no-argument tool named frontmatter["name"] that RETURNS the instructions.
            Its description is: "Activate to get instructions for: <description>" (pass it to add_tool, and
            also set skill.__doc__ to it).
            Hint: define it as `def skill(**kwargs)` (models sometimes pass junk args) and set
            skill.__signature__ = inspect.Signature() so the schema shows no parameters."""
            # TODO
            raise NotImplementedError

        @property
        def prompt(self) -> str:
            return ("\\nYou have specialised skills available. To use one, call it like a tool by its name; "
                    "it returns detailed instructions to follow.\\n")
    '''),
    code('''
    from tiny.llm import Response
    from tiny.skills import parse_frontmatter, Skills

    check("frontmatter parsing", lambda: parse_frontmatter("name: x\\ndescription: does: things\\n") == {"name": "x", "description": "does: things"})
    sk = Skills(); sk.add_skill("skills/meeting_notes/SKILL.md")
    check("skill registered as a tool", lambda: "meeting_notes" in sk.registry)
    check("activating returns the instructions", lambda: "## Steps" in sk.execute(Response(tool_call={"tool": "meeting_notes", "kwargs": {}})))
    check("progressive disclosure: instructions NOT in schemas", lambda: "## Steps" not in str(sk.schemas) and "meeting transcript" in str(sk.schemas))
    check("skill schema takes no parameters", lambda: sk.schemas[0]["function"]["parameters"]["properties"] == {})
    check("you wrote the rest of the recipe", lambda: "TODO" not in Path("skills/meeting_notes/SKILL.md").read_text())
    '''),
    code('''
    def read_file(path: str) -> str:
        """Read a text file from the workspace folder."""
        return (Path("workspace") / path).read_text(encoding="utf-8")

    def _live():
        from tiny.agent import TinyAgent
        from tiny.llm import LLM
        from tiny.planning import NativeReAct
        tools = Skills(); tools.add_skill("skills/meeting_notes/SKILL.md"); tools.add_tool("read_file", read_file)
        agent = TinyAgent(LLM(**llm_config(), think=True), tools, NativeReAct(max_steps=6),
                          on_event=lambda k, p: print(f"[{k}]", str(p)[:120]))
        print(agent.run("Make meeting notes from standup.txt"))
    live(_live)
    '''),
] + footer(
    "M10",
    [
        "Skill vs tool vs system prompt: when would you use each for a new capability?",
        "How many skills could you register before even the name+description list becomes a context problem? What then?",
        "Did the agent follow your recipe? What did you change in SKILL.md to make it follow better?",
    ],
    "`agentkit.skills` loads a whole skills directory, supports bundled resources (scripts, templates) next to `SKILL.md`, and works with any `ToolRegistry`.",
)


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if not a.startswith("--")] or list(MODULES)
    for name in names:
        write_notebook(name, MODULES[name])
