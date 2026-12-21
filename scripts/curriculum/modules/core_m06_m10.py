"""Original Stage 1 modules (generated 2026-12-17; richer teaching format 2026-12-21). Edit here, then regenerate one notebook:

    uv run python scripts/curriculum/modules/core_m06_m10.py 06_tools [--force]

`--force` overwrites the notebook: only do that if the learner hasn't started it (it holds their solutions).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nbtools import REF, code, footer, header, hints, md, takeaways, task_card, write_notebook  # noqa: E402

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
    ## 🧠 Concept: how an LLM "uses" a tool

    ### Why this matters
    On its own, an LLM can only produce text. It can't check today's weather, read your files or do exact arithmetic it hasn't
    memorised. **Tools** are how an agent acts on the world and fetches facts it doesn't have. Every agent framework you'll meet
    (and `agentkit` in Stage 2) is built on the cycle you build here. Once you've seen it at the raw-text level, every later
    abstraction is easy to debug.

    ### Analogy: the manager who can only write notes
    Picture a manager locked in an office with a mail slot. They can't leave, but they can slide out a note: *"Please multiply 6 by 7."*
    An assistant outside reads the note, does the work and slides back *"Result: 42."* The manager (the **model**) never touches the
    calculator; the assistant (**your code**) does. If the note is illegible, a good assistant doesn't quit. They slide back
    *"I couldn't read that, please rewrite it like this…"*. That's the **error-as-observation** idea.

    ### The tool-use cycle
    ```
     YOUR CODE  1. DEFINE    the system prompt lists the tools and the JSON call format
                     │
                     ▼
     MODEL      2. CALL      writes text containing  {"tool": "multiply", "kwargs": {"a": 6, "b": 7}}
                     │
                     ▼
     YOUR CODE  3. PARSE     find the JSON inside the free text        → a tool_call dict
                4. EXECUTE   run multiply(a=6, b=7)                     → 42.0
                5. OBSERVE   add the result to memory                   → "OBSERVATION: 42.0"
                     │
                     ▼
     MODEL      6. ANSWER    reads the observation and replies          → "6 × 7 = 42."
    ```

    ### Worked example: one round trip, message by message
    ```
    system    : You are a helpful assistant.
                # Tools
                If needed, you can use ONLY these tools:
                `multiply`: Multiply two numbers.
                To use a tool, respond with JSON only: {"tool": "name", "kwargs": {"param": "value"}}
    user      : What is 6 times 7?
    assistant : Sure! {"tool": "multiply", "kwargs": {"a": 6, "b": 7}}     ← parse() cuts out the JSON
    user      : OBSERVATION: 42.0                                          ← written by YOUR code
    assistant : 6 × 7 = 42.
    ```
    And when the model makes a mistake, the error message lets it fix itself:
    ```
    assistant : {"tool": "multiplication", "kwargs": {"a": 6, "b": 7}}
    user      : OBSERVATION: Tool 'multiplication' not found. Available: multiply, get_weather
    assistant : {"tool": "multiply", "kwargs": {"a": 6, "b": 7}}           ← corrected
    ```

    ### What makes a good tool definition
    - **Name:** a clear verb-noun (`get_weather`, not `weather` or `tool1`).
    - **Description:** what it does, **when** to use it, and what it returns.
    - **Parameters:** typed, with unambiguous names (`city`, not `x`).
    - **Output:** predictable, short and high-signal.
    - **Errors:** written for the model. Say what went wrong and how to fix it.

    ### Common misconceptions
    - **"The model runs the tool."** No. It only writes text asking for a call. Your code decides whether and how to run it, and that's also where safety lives (approval, sandboxing).
    - **"You need a special model for tools."** No. Prompt-based tools work with any instruction-following model. Native tool calling (M07) is a fine-tuned shortcut for the same cycle.
    - **"Errors should raise."** Inside the agent loop, most errors are *information for the model*. Crash only for bugs in your own code, or when continuing would be unsafe.
    - **"The description is documentation for humans."** It's a **prompt**: the model picks tools based on it.

    ### Sources
    - Book Ch5 §2 *Adding Tools* to §6 *Tool Output Processing* (chapter05.ipynb, linked above).
    - Anthropic Engineering, *Writing effective tools for agents* (11 Sep 2025): https://www.anthropic.com/engineering/writing-tools-for-agents (checked 2026-12-21). Its advice: clear names, high-signal results, token-efficient outputs and actionable error messages.
    """),
    code(TOOLBOX),
    md("""
    ### 🧪 Try it first: the Python pieces you'll need
    Run this. It shows the building blocks for exercise 6.1 on *different* data: reading a docstring, slicing between two characters,
    turning bad JSON into a message, naming an exception, and unpacking a dict into keyword arguments.
    """),
    code('''
    import json

    def greet(name: str) -> str:
        """Say hello to someone."""
        return f"Hello, {name}!"

    print(repr(greet.__doc__))                       # a function's docstring (None if it has none, e.g. a lambda)

    text = "my list is [1, 2, 3] ok?"
    start, end = text.find("["), text.rfind("]")     # first '[' and last ']' (-1 when missing)
    print(start, end, text[start:end + 1])           # +1 so the slice INCLUDES the closing bracket

    try:
        json.loads("{'single': 'quotes'}")           # not valid JSON: JSON needs double quotes
    except json.JSONDecodeError as exc:
        print("caught:", exc)

    try:
        int("abc")
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}")        # the exception's class name, then its message

    kwargs = {"name": "Ada"}
    print(greet(**kwargs))                           # ** unpacks a dict into keyword arguments
    '''),
    task_card(
        "6.1a", "register and describe tools: `add_tool` and `descriptions`",
        "Store each tool's function and description, and render the one-line-per-tool list that goes into the system prompt.",
        [('t.add_tool("multiply", multiply)', "registry entry with the function and 'Multiply two numbers.'"),
         ('t.add_tool("get_weather", get_weather, "Weather lookup")', "registry entry with 'Weather lookup'"),
         ("t.descriptions", "one line per tool: the name in backticks, a colon, the description")],
        [
            "In `add_tool`, store an entry in `self.registry` under the tool's name, holding the function **and** its description.",
            "If `description` is empty, fall back to the function's docstring (and cope with functions that have none).",
            "In `descriptions`, build one line per registered tool and join the lines with newlines.",
        ],
        ["`multiply` is registered without a description, so its docstring must be used"],
        ["descriptions use docstring fallback"],
        concepts="dicts, `func.__doc__`, `str.join`, `@property`",
    ),
    task_card(
        "6.1b", "find the tool call in free text: `parse`",
        "Cut the JSON tool call out of the model's chatty reply and store it as a dict on `response.tool_call`, without ever crashing.",
        [('Sure! {"tool": "multiply", "kwargs": {"a": 6, "b": 7}} :)', 'tool_call = {"tool": "multiply", "kwargs": {"a": 6, "b": 7}}'),
         ("Hello there", "tool_call stays None"),
         ('{"tool": "multiply", kwargs}', 'tool_call = {"error": "<why it failed>"}')],
        [
            "Read the text from `response.content` (treat `None` as an empty string).",
            'Only look for a call if the text contains `"tool"` (with the double quotes).',
            "Find the first `{` and the last `}` and slice out everything between them, both braces included.",
            "Try to `json.loads` that slice into `response.tool_call`.",
            'If anything goes wrong (no braces, invalid JSON), store `{"error": <the reason as text>}` instead.',
            "Return the response.",
        ],
        ["chatter before and after the JSON", "plain text leaves `tool_call` as `None`", "broken JSON gives an `error` entry, not an exception"],
        ["parse finds JSON inside chatter", "parse leaves plain text alone", "bad JSON becomes an error, not a crash"],
        concepts="`str.find` / `str.rfind`, slicing, `json.loads`, `try` / `except`",
    ),
    task_card(
        "6.1c", "run tools safely: `execute`",
        "Run the requested tool and return its result. For anything that goes wrong, return a helpful sentence the model can react to. `execute` never raises.",
        [('{"tool": "multiply", "kwargs": {"a": 6, "b": 7}}', "42.0"),
         ('{"tool": "nope"}', "Tool 'nope' not found. Available: multiply, get_weather, boom"),
         ('{"tool": "boom", "kwargs": {}}', "Error running boom: ZeroDivisionError: division by zero"),
         ("get_weather, while approve() says no", "Tool 'get_weather' was denied by the user.")],
        [
            'If the tool call has an `"error"` key (from `parse`), return the "Invalid tool call" message from the docstring.',
            'Look up the tool name. If it is not registered, return the "not found" message listing the available names.',
            "Get the kwargs (missing means an empty dict).",
            'If the tool is in `self.requires_approval`, ask `self.approve(name, kwargs)`. If it says no, return the "denied" message.',
            'Call the function with the kwargs unpacked, inside `try`. On any exception return the "Error running" message.',
        ],
        ["a tool name that isn't registered", "a tool that raises (`boom` divides by zero)", "an approval function that says no"],
        ["execute runs the tool", "unknown tool → helpful message", "exceptions → observation", "approval can deny"],
        concepts="dict `.get`, `**kwargs` unpacking, `try` / `except Exception`, `type(exc).__name__`",
    ),
    task_card(
        "6.1d", "know when to stop: `is_done`",
        "Decide whether the model's reply ends the turn: it either called no tool, or called the special `final_answer` tool.",
        [("tool_call = None", "True (a plain answer)"),
         ('{"tool": "multiply", ...}', "False (keep going)"),
         ('{"tool": "final_answer", "kwargs": "42"}', "True, and response.content becomes '42'"),
         ('{"tool": "final_answer", "kwargs": {"answer": "42"}}', "True, and response.content becomes '42'")],
        [
            "No tool call (`None` or empty) means done.",
            'A `final_answer` call means done too, but first copy its answer into `response.content`. The kwargs are either a plain string or a dict with the text under `"answer"`.',
            "Any other tool means not done.",
        ],
        ["`final_answer` with a plain string as kwargs"],
        ["final_answer ends the loop"],
        concepts="`isinstance`, changing a field on the response object",
    ),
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
    md("### Hints for 6.1a: `add_tool` and `descriptions`"),
    hints(
        """
        The registry is the single source of truth about which tools exist. The system prompt, `execute` and (in M07) the JSON
        schemas are all generated from it, so store everything you'll need later: the function to call and the text that describes it.
        """,
        """
        - Store a small dict per tool, e.g. with the keys `"func"` and `"description"`. M07 and M08 read the same entries, so keep them simple.
        - `description or fallback` picks the fallback when `description` is an empty string.
        - `func.__doc__` can be `None` (lambdas have no docstring). Guard with `(func.__doc__ or "")` and `.strip()` it.
        - `str.join` glues a list of lines together with a newline separator.
        """,
        """
        ```
        add_tool(name, func, description):
            text ← description, or func's docstring (stripped, "" if none) when description is empty
            registry[name] ← {func: func, description: text}

        descriptions:
            lines ← for each (name, entry) in registry:  "`" + name + "`: " + entry.description
            return lines joined by newline
        ```
        """,
    ),
    md("### Hints for 6.1b: `parse`"),
    hints(
        """
        Models are chatty: even when told to reply with JSON only, they often add *Sure!* before it or a smiley after it.
        "First `{` to last `}`" is a cheap, forgiving way to cut the JSON out. It isn't perfect (see Reflect question 4), which is one
        reason native tool calling exists (M07). Whatever happens, `parse` must not raise: a crash here would end the whole agent run.
        """,
        """
        - `text.find("{")` and `text.rfind("}")` return -1 when the character is missing. Check that both exist and are in order before slicing.
        - The slice must *include* the closing brace (see the 🧪 cell).
        - Put the slicing and `json.loads` in one `try`, and catch `Exception`, so every failure becomes an error dict.
        - Leave `tool_call` untouched when the text doesn't mention `"tool"` at all.
        """,
        """
        ```
        parse(response):
            text ← response.content or ""
            if '"tool"' appears in text:
                start ← index of first "{" ;  end ← index of last "}"
                try:
                    if a brace is missing or end < start: fail with "no JSON object found"
                    response.tool_call ← JSON-decode text[start .. end, inclusive]
                on any error e:
                    response.tool_call ← {error: text of e}
            return response
        ```
        """,
    ),
    md("### Hints for 6.1c: `execute`"),
    hints(
        """
        This is the *error as observation* idea from the concept section. Every early `return` gives the model a sentence it can act on:
        a typo in a tool name gets the list of real names, and a crash gets the exception type. The approval step is your
        **human in the loop**. `approve` is injected so the checks (and later a UI) can answer instead of `input()`.
        """,
        """
        - Work top to bottom and `return` as soon as you know the answer (guard clauses keep this readable).
        - Iterating a dict yields its keys, so `", ".join(self.registry)` lists the registered names.
        - `call.get("kwargs") or {}` copes with a missing `kwargs`.
        - Keep the actual function call inside `try` / `except Exception as exc`, and build the message from `type(exc).__name__` and `exc`.
        """,
        """
        ```
        execute(response):
            call ← response.tool_call or {}
            if call has "error":         return "Invalid tool call: <error>. Reply with valid JSON."
            name ← call's "tool"
            if name not in registry:     return "Tool '<name>' not found. Available: <names, comma-separated>"
            kwargs ← call's "kwargs" or {}
            if name needs approval and approve(name, kwargs) is false:
                                         return "Tool '<name>' was denied by the user."
            try:        return registry[name].func(**kwargs)
            on error e: return "Error running <name>: <class name of e>: <e>"
        ```
        """,
    ),
    md("### Hints for 6.1d: `is_done`"),
    hints(
        """
        `final_answer` is a pretend tool: no function sits behind it. It gives the model one consistent way to say *I'm finished*,
        which matters in M09 when the loop runs many steps. Copying the answer into `response.content` means callers always read the
        final text from the same place.
        """,
        """
        - `not call` is True for both `None` and `{}`.
        - `isinstance(kwargs, dict)` tells the two answer shapes apart.
        - You may change `response.content` directly; the agent reads it after `is_done` returns.
        """,
        """
        ```
        is_done(response):
            call ← response.tool_call
            if there is no call:              return True
            if call's tool is "final_answer":
                k ← call's kwargs
                response.content ← k["answer"] if k is a dict, otherwise k
                return True
            return False
        ```
        """,
    ),
    code('''
    from tiny.llm import Response
    from tiny.tools import Tools

    t = Tools(requires_approval=["get_weather"], approve=lambda n, k: False)
    try:
        t.add_tool("multiply", multiply)
        t.add_tool("get_weather", get_weather, "Weather lookup")
        t.add_tool("boom", lambda: 1 / 0, "explodes")
    except NotImplementedError:
        print("⏳ add_tool isn't implemented yet, so the checks below fail for now. That's expected.\\n")

    check("descriptions use docstring fallback", lambda: "`multiply`: Multiply two numbers." in t.descriptions,
          hint="multiply was registered without a description, so use its docstring. Print t.descriptions to compare.")
    check("parse finds JSON inside chatter", lambda: expect(
              t.parse(Response(content='Sure! {"tool": "multiply", "kwargs": {"a": 6, "b": 7}} :)')).tool_call,
              {"tool": "multiply", "kwargs": {"a": 6, "b": 7}}, "tool_call parsed from chatty text"),
          hint="Slice from the first '{' to the last '}' INCLUDING the closing brace.")
    check("parse leaves plain text alone", lambda: expect(t.parse(Response(content="Hello there")).tool_call, None, "tool_call for plain text"))
    check("bad JSON becomes an error, not a crash", lambda: "error" in t.parse(Response(content='{"tool": "multiply", kwargs}')).tool_call,
          hint="Wrap json.loads in try/except and store a dict with an 'error' key in tool_call.")
    check("execute runs the tool", lambda: expect(t.execute(Response(tool_call={"tool": "multiply", "kwargs": {"a": 6, "b": 7}})), 42,
                                                  "execute(multiply, a=6, b=7)"))
    check("unknown tool → helpful message", lambda: "not found" in t.execute(Response(tool_call={"tool": "nope"})),
          hint="Check the name against self.registry BEFORE reading kwargs: this call has no 'kwargs' key at all.")
    check("exceptions → observation", lambda: "ZeroDivisionError" in t.execute(Response(tool_call={"tool": "boom", "kwargs": {}})),
          hint="Call the function inside try/except Exception and put type(exc).__name__ in the message.")
    check("approval can deny", lambda: "denied" in t.execute(Response(tool_call={"tool": "get_weather", "kwargs": {"location": "x"}})),
          hint="For tools in self.requires_approval, ask self.approve(name, kwargs) before running them.")
    check("final_answer ends the loop", lambda: (
        t.is_done(r := Response(tool_call={"tool": "final_answer", "kwargs": "42"}))
        and expect(r.content, "42", "response.content after final_answer")),
          hint="Here kwargs is a plain string, not a dict: put it into response.content as it is.")
    '''),
    md("""
    ### 🧪 Try it first: the fake LLM and memory shapes
    The next exercise uses `ScriptedLLM` (from `_support.py`) to test your agent offline. Run this to see that it replays replies in order
    and records every request, and to see how your M04 `Memory` stores tool calls.
    """),
    code('''
    from tiny.memory import Memory

    fake = ScriptedLLM(["first reply", "second reply"])
    print(fake.generate([{"role": "user", "content": "hi"}]).content)    # replies come back in order...
    print(fake.calls[0])                                                 # ...and every request is recorded

    m = Memory()
    m.add("assistant", "calling a tool", tool_call={"tool": "demo"})     # stored under "tool_calls": [...]
    m.add("user", "OBSERVATION: ok", tool_call_id=None)                  # None → no tool_call_id key at all
    print(m.get_messages())
    '''),
    task_card(
        "6.2", "`TinyAgent` with one tool round-trip",
        "Wire the registry into the agent: send the task, run at most one tool the model asks for, feed the result back, and return the model's final reply.",
        [("ScriptedLLM replies: a multiply call, then '6 × 7 = 42.'", "run('What is 6 times 7?') returns '6 × 7 = 42.'"),
         ("last message of the 2nd LLM call", '{"role": "user", "content": "OBSERVATION: 42.0"}'),
         ("agent.trajectory.steps", "2 steps: an action step, then an answer step")],
        [
            "`_generate`: call `self.llm.generate` with all messages from memory and `tools=self.tools.schemas` (that's `None` for prompt-based tools).",
            "Still in `_generate`: store the assistant reply in memory with its content **and** its raw tool call, then return the parsed response.",
            "`run`: start a new trajectory run, add the task to memory as a user message, then generate.",
            "If the reply is already done, record it in the trajectory and return its content.",
            "Otherwise: execute the tool, turn the result into an observation (a role and a text), add it to memory with `tool_call_id`, and record the action step with that observation.",
            "Generate once more, call `is_done` (it fills `content` for `final_answer`), record the answer step and return the content.",
        ],
        ["the observation is the **last** message on the second LLM call", "the system prompt (first message) lists the tools",
         "exactly two trajectory steps"],
        ["agent: call → observe → answer"],
        concepts="`Memory.add(role, content, tool_call=..., tool_call_id=...)` (M04), `Trajectory.new_run` / `add` (M02), your `Tools` from 6.1",
    ),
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
    hints(
        """
        The agent is the conductor: memory holds the conversation, the LLM decides, the tools act, and the trajectory records what
        happened (for debugging now, for evaluation in M11). Storing the **raw** tool call in memory matters later: in M07 the API rejects
        a `role: "tool"` message unless the assistant message before it carries the matching `tool_calls`.
        """,
        """
        - `self.tools.observation(result)` returns a `(role, text)` pair: unpack it into two variables.
        - `response.tool_call.get("id")` is `None` for prompt-based calls, and your Memory leaves the key out then.
        - `self.trajectory.add(response, observation=obs)` records an action step; `add(response)` without an observation records an answer step.
        - Call `is_done` on the second reply even though you return either way: it's what turns a `final_answer` call into `content`.
        """,
        """
        ```
        _generate():
            response ← llm.generate(memory's messages, tools = tools.schemas)
            memory.add("assistant", response.content, tool_call = response.tool_call)
            return tools.parse(response)

        run(task):
            trajectory.new_run(task);  memory.add("user", task)
            response ← _generate()
            if tools.is_done(response):  record answer step;  return response.content
            result ← tools.execute(response)
            role, obs ← tools.observation(result)
            memory.add(role, obs, tool_call_id = the tool call's "id")
            record action step with obs
            response ← _generate();  tools.is_done(response);  record answer step
            return response.content
        ```
        """,
    ),
    code('''
    from tiny.agent import TinyAgent

    def _agent():
        fake = ScriptedLLM(['{"tool": "multiply", "kwargs": {"a": 6, "b": 7}}', "6 × 7 = 42."])
        tools = Tools(); tools.add_tool("multiply", multiply)
        agent = TinyAgent(fake, tools)
        out = agent.run("What is 6 times 7?")
        second = fake.calls[1]["messages"]
        return (expect(out, "6 × 7 = 42.", "agent.run(...)")
                and expect(second[-1], {"role": "user", "content": "OBSERVATION: 42.0"}, "last message of the 2nd LLM call")
                and expect("`multiply`" in second[0]["content"], True, "tool list in the system prompt")
                and expect(len(agent.trajectory.steps), 2, "number of trajectory steps"))
    check("agent: call → observe → answer", _agent,
          hint="'ran out of replies' means you called the LLM more than twice; an IndexError on fake.calls[1] means you never generated a second time.")
    '''),
    md("""
    ### 🔬 Explore with a real model (optional; skipped when no LLM is running)
    **What to look for:** does the text-only model reply with *only* JSON, or does it chat around it (your `parse` handles both)?
    Does its final answer use the observation? Then try a question that needs no tool, and one that needs `get_weather`.
    """),
    code('''
    def _live():
        from tiny.llm import LLM
        tools = Tools(); tools.add_tool("multiply", multiply); tools.add_tool("get_weather", get_weather)
        agent = TinyAgent(LLM(**llm_config(text_only=True)), tools)
        print(agent.run("What's 12.5 times 8?"))
        for m in agent.memory.get_messages(): print(m["role"].upper(), "→", str(m["content"])[:200])
    live(_live)
    '''),
    takeaways(
        [
            "The model never runs anything: it writes text asking for a call, and **your code** parses, executes and reports back.",
            "The cycle is define → call → parse → execute → observe → answer.",
            "Errors are observations: return a sentence the model can act on instead of crashing the loop.",
            "Tool names, descriptions and error messages are prompts. Write them for the model.",
            "Dangerous tools need an approval step that your code enforces, not the model.",
        ],
        {
            "Tool registry": "the dict of available tools (function + description) that prompts and execution are generated from",
            "Tool call": 'a structured request from the model to run a tool, here a `{"tool": ..., "kwargs": {...}}` dict parsed from text',
            "Observation": "the tool's result (or error message) fed back into memory for the model to read",
            "Human in the loop": "a person (or policy) approves risky actions before they run",
            "`final_answer`": "a pretend tool the model calls to say it's finished",
        },
        [
            "Explain why 'tool use' is really text generation plus your own code",
            "Parse a tool call out of free text without crashing on bad input",
            "Turn failures into observations a model can recover from",
            "Gate a dangerous tool behind an approval function",
        ],
    ),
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
    ## 🧠 Concept: what the "magic" really is

    ### Why this matters
    In M06 your code *hoped* the model would write tidy JSON. **Native function calling** (also called tool calling) moves that job into
    the model and the server. Models are **fine-tuned** to emit tool calls in a reserved format, and the API hands them back as
    structured data. Almost every production agent works this way, and its message shapes (`tools`, `tool_calls`, `role: "tool"`,
    `tool_call_id`) appear in every SDK you'll use.

    ### Analogy: a handwritten note vs a printed form
    M06 was like reading a handwritten note and guessing where the request is. Native tool calling hands the model a **printed form**
    (the JSON Schema) with labelled boxes. The model fills in the boxes and the server hands you the completed form. You still have to
    *do* what the form asks.

    ### What happens on the wire
    ```
    YOUR CODE                            SERVER (Ollama, vLLM, OpenAI, …)              MODEL
    POST messages + tools=[schemas] ──►  chat template renders the schemas
                                         into the prompt (special tokens)  ──────────► sees the tool definitions
                                         parses the tool-call tokens       ◄────────── emits a call
    ◄── message.tool_calls = [{id, function: {name, arguments}}]
    run the function yourself (your M06 execute)
    POST … + {"role": "tool", "tool_call_id": id, "content": "42"}  ──►  …  ──────────► reads the result, answers
    ```
    The assistant message you get back looks like this:
    ```json
    {"role": "assistant", "content": null,
     "tool_calls": [{"id": "call_1", "type": "function",
                     "function": {"name": "multiply", "arguments": "<JSON text, e.g. {'a': 6, 'b': 7} in double quotes>"}}]}
    ```
    In the OpenAI Chat Completions format, `arguments` is a JSON **string** you must decode. Ollama's native API sends an already-decoded
    object instead. Your `parse` will accept both. You answer with `{"role": "tool", "tool_call_id": "call_1", "content": "42"}`.

    ### Worked example 1: from a Python signature to a schema
    ```python
    def get_forecast(location: str, days: int = 3, unit: Literal["celsius", "fahrenheit"] = "celsius") -> str:
        "Get a multi-day weather forecast."
    ```
    | Python | JSON Schema |
    |---|---|
    | `location: str`, no default | `"location": {"type": "string"}`, and listed in `"required"` |
    | `days: int = 3` | `"days": {"type": "integer"}` (has a default, so optional) |
    | `unit: Literal["celsius", "fahrenheit"]` | `"unit": {"type": "string", "enum": ["celsius", "fahrenheit"]}` |
    | the docstring | `"description"` |
    | the return type | not part of the schema |

    ### Worked example 2: why `tool_call_id` exists (parallel calls)
    ```
    assistant  tool_calls: [{id: "call_a", get_weather(Paris)}, {id: "call_b", get_weather(Lima)}]
    tool       tool_call_id = "call_b"  →  "Weather in Lima: Sunny, 24°C"     ← results can arrive in any order
    tool       tool_call_id = "call_a"  →  "Weather in Paris: Sunny, 24°C"
    ```
    The ids tell the model which result belongs to which call. Our `TinyAgent` handles only the first call (Reflect question 3).

    Same cycle as M06, but the model and server do the parsing instead of your string slicing.

    ### Common misconceptions
    - **"With native tools, the API runs my function."** No. It only returns the call. Execution, approval and error handling are still yours, and your M06 `execute` is reused unchanged.
    - **"`arguments` is always a dict."** In the Chat Completions format it's a JSON string; Ollama's native API returns an object. Handle both.
    - **"The schema guarantees valid arguments."** Only with strict / constrained decoding (e.g. OpenAI's `strict: true`). Otherwise the model can still send a wrong type or miss a field, so validate (`agentkit` does).
    - **"Any model can do native tool calling."** Only models trained for it, served with a chat template that supports tools. That's why M06 used a text-only model.

    ### Sources
    - Book Ch5 native tool calling notebook, §3 *Uncovering the "Magic"* to §5 *Creating NativeTools*.
    - OpenAI, *Function calling* guide: https://developers.openai.com/api/docs/guides/function-calling (checked 2026-12-21). OpenAI now recommends its Responses API, where a call arrives as a `function_call` item with a `call_id` and you answer with a `function_call_output` item. It's the same idea as `tool_calls` / `tool_call_id` in the Chat Completions format we use. Strict mode makes calls follow the schema.
    - Ollama, *Tool calling*: https://docs.ollama.com/capabilities/tool-calling (checked 2026-12-21). The native API returns `arguments` as an object, and parallel calls are supported.
    - JSON Schema 2020-12: https://json-schema.org/draft/2020-12 (MCP tool schemas use it too, see M08).
    """),
    code(TOOLBOX),
    md("""
    ### 🧪 Try it first: inspecting a function, and copying a dataclass
    Run this. It reads a *different* function's parameters (names, annotations, defaults, `Literal` values) and shows how
    `dataclasses.replace` makes a changed copy instead of editing the original.
    """),
    code('''
    import dataclasses
    import inspect
    import typing
    from typing import Literal

    def book_table(guests: int, time: str, area: Literal["indoor", "outdoor"] = "indoor", vip: bool = False):
        """Reserve a restaurant table."""

    for pname, param in inspect.signature(book_table).parameters.items():
        ann = param.annotation
        print(f"{pname:7} annotation={ann!s:40} has_default={param.default is not inspect.Parameter.empty!s:5} "
              f"origin={typing.get_origin(ann)} args={typing.get_args(ann)}")
    print("docstring:", inspect.getdoc(book_table))

    @dataclasses.dataclass
    class Point:
        x: int
        y: int

    p = Point(1, 2)
    q = dataclasses.replace(p, y=99)       # a NEW object with one field changed
    print(p, q, p is q)
    '''),
    task_card(
        "7.1", "schemas from type hints: `tool_to_schema`",
        "Generate an OpenAI-style tool schema from a function's signature and docstring, so you never hand-write JSON Schema.",
        [("tool_to_schema(multiply)['function']['name']", "'multiply'"),
         ("location: str (no default)", "{'type': 'string'}, listed in required"),
         ("days: int = 3", "{'type': 'integer'}, not required"),
         ('unit: Literal["celsius", "fahrenheit"]', "{'type': 'string', 'enum': ['celsius', 'fahrenheit']}")],
        [
            "Walk the function's parameters with `inspect.signature`.",
            'For each one, look at its annotation: a `Literal[...]` becomes a string with an `enum` of its values; anything else goes through `TYPE_MAP`, and unknown types become `"string"`.',
            "A parameter without a default goes into the `required` list.",
            "Use `name` if it was given, otherwise the function's own name. The description is the docstring.",
            'Wrap everything in the nested `{"type": "function", "function": {...}}` shape from the docstring.',
        ],
        ["a `Literal` annotation becomes an `enum`", "parameters with defaults are optional",
         "the dict must match **exactly**: key names, nesting and the order of `required`"],
        ["schema from signature + docstring"],
        concepts="`inspect.signature`, `inspect.Parameter.empty`, `typing.get_origin` / `get_args`, `inspect.getdoc`",
    ),
    task_card(
        "7.2", "one schema per registered tool: `NativeTools.schemas`",
        "Produce a schema for every tool in the registry, using the name and description it was **registered** with (they may differ from the Python function's).",
        [('nt.add_tool("times", multiply); nt.schemas[0]["function"]["name"]', "'times', not 'multiply'"),
         ("a tool registered with description 'Weather lookup'", "'Weather lookup' as the schema's description")],
        [
            "Loop over the registry.",
            "Build each schema with your `tool_to_schema`, passing the registered name.",
            "Replace its description with the registered one (keep the docstring if the registered one is empty).",
            "Return the list.",
        ],
        ["the registered name wins over the function's name"],
        ["schemas use the registered name", "native round-trip with tool_call_id"],
        concepts="your `tool_to_schema`, the registry entries from M06",
    ),
    task_card(
        "7.3", "translate the server's tool call: `NativeTools.parse`",
        'Convert the raw tool call from the server into the `{"tool", "kwargs", "id"}` shape that your M06 `execute` already understands.',
        [("raw call c1: name 'times', arguments as JSON text", '{"tool": "times", "kwargs": {"a": 6, "b": 7}, "id": "c1"}'),
         ("raw call c2: arguments already a dict", 'kwargs == {"a": 1, "b": 2}'),
         ("a Response without tool_call", "the same response, unchanged")],
        [
            "No tool call: return the response as it is.",
            "Read the name and the arguments from the call's `function` part.",
            "If the arguments are a string, `json.loads` them; if they're already a dict, use them as they are.",
            "Return a **new** `Response` whose `tool_call` is the converted dict (the other fields copied).",
        ],
        ["arguments as a JSON string", "arguments as a dict",
         "the raw dict must stay unchanged, because memory already holds it (the round-trip check compares it)"],
        ["parse a native tool call (string args)", "parse a native tool call (dict args)", "native round-trip with tool_call_id"],
        concepts="`json.loads`, `isinstance`, `dataclasses.replace` (or build a `Response(...)` yourself)",
    ),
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
    md("### Hints for 7.1: `tool_to_schema`"),
    hints(
        """
        A schema is the **printed form** from the analogy: the model fills in exactly these boxes. Generating it from type hints keeps the
        code and the schema from drifting apart. Pydantic and the MCP SDK's `@mcp.tool()` (M08) do the same thing.
        """,
        """
        - `inspect.signature(func).parameters` maps each name to a `Parameter`; use its `.annotation` and `.default`.
        - "No default" means `param.default is inspect.Parameter.empty`.
        - `typing.get_origin(ann) is typing.Literal` detects a Literal, and `typing.get_args(ann)` gives its values as a tuple (convert to a list).
        - `TYPE_MAP.get(ann, "string")` handles unknown annotations, including a missing one.
        - `inspect.getdoc(func)` returns the cleaned-up docstring.
        """,
        """
        ```
        tool_to_schema(func, name):
            properties ← {};  required ← []
            for each parameter p of func:
                if p's annotation is a Literal:  properties[p] ← {type: "string", enum: list of its values}
                else:                            properties[p] ← {type: TYPE_MAP[annotation], or "string" if unknown}
                if p has no default:             append p to required
            return {type: "function",
                    function: {name: name or func's name, description: func's docstring,
                               parameters: {type: "object", properties: properties, required: required}}}
        ```
        """,
    ),
    md("### Hints for 7.2: `schemas`"),
    hints(
        """
        Names matter: the model calls a tool by the name in its schema, and `execute` looks tools up by the **registered** name.
        If the two differed, every call would come back "not found".
        """,
        """
        - Pass the registered name as `tool_to_schema`'s second argument.
        - The result is a plain dict, so you can overwrite its `["function"]["description"]` afterwards.
        """,
        """
        ```
        schemas:
            result ← []
            for each (name, entry) in registry:
                s ← tool_to_schema(entry.func, name)
                if entry.description is not empty:  s.function.description ← entry.description
                append s to result
            return result
        ```
        """,
    ),
    md("### Hints for 7.3: `parse`"),
    hints(
        """
        This is the **adapter** pattern: translate the provider's format into the shape the rest of your code already speaks, so
        `execute`, `TinyAgent` and the trajectory need no changes. Don't edit the raw dict in place: `TinyAgent` stored that same object
        in memory, and the API needs it intact on the next request.
        """,
        """
        - `call.get("function", {})`, then `.get("name")` and `.get("arguments")`.
        - `isinstance(args, str)` tells you whether to `json.loads`.
        - `dataclasses.replace(response, tool_call=new_dict)` makes a copy with one field changed (see the 🧪 cell); `Response` is a dataclass from M02.
        - Keep the call's `id`: `TinyAgent` passes it on as `tool_call_id`.
        - Optional robustness: if `json.loads` fails, return a tool call with an `"error"` key, and your M06 `execute` will report it to the model.
        """,
        """
        ```
        parse(response):
            call ← response.tool_call
            if there is no call: return response
            fn ← call's "function"
            args ← fn's "arguments" (or {} if missing)
            if args is a string: args ← JSON-decode args
            return a copy of response with tool_call = {tool: fn's name, kwargs: args, id: call's id}
        ```
        """,
    ),
    code('''
    from typing import Literal
    from tiny.llm import Response
    from tiny.native_tools import tool_to_schema, NativeTools

    def get_forecast(location: str, days: int = 3, unit: Literal["celsius", "fahrenheit"] = "celsius") -> str:
        """Get a multi-day weather forecast."""

    check("schema from signature + docstring", lambda: expect(tool_to_schema(get_forecast), {
        "type": "function", "function": {"name": "get_forecast", "description": "Get a multi-day weather forecast.",
        "parameters": {"type": "object", "properties": {"location": {"type": "string"}, "days": {"type": "integer"},
                       "unit": {"type": "string", "enum": ["celsius", "fahrenheit"]}}, "required": ["location"]}}},
        "tool_to_schema(get_forecast)"),
          hint="Compare key by key: 'days' and 'unit' have defaults, so only 'location' is required; 'unit' needs an 'enum' list.")

    nt = NativeTools()
    try:
        nt.add_tool("times", multiply)
    except NotImplementedError:
        print("⏳ add_tool (M06) isn't implemented yet, so the checks below fail for now.\\n")
    check("schemas use the registered name", lambda: expect(nt.schemas[0]["function"]["name"], "times", "nt.schemas[0] name"),
          hint="Pass the registry key (the registered name) to tool_to_schema, not func.__name__.")
    RAW_CALL = {"id": "c1", "type": "function", "function": {"name": "times", "arguments": '{"a": 6, "b": 7}'}}
    check("parse a native tool call (string args)", lambda: expect(nt.parse(Response(tool_call=RAW_CALL)).tool_call,
                                                                   {"tool": "times", "kwargs": {"a": 6, "b": 7}, "id": "c1"}, "parsed tool_call"),
          hint="Here 'arguments' is a JSON string: json.loads it, and keep the call's id.")
    check("parse a native tool call (dict args)", lambda: expect(
              nt.parse(Response(tool_call={"id": "c2", "function": {"name": "times", "arguments": {"a": 1, "b": 2}}})).tool_call["kwargs"],
              {"a": 1, "b": 2}, "parsed kwargs"),
          hint="Here 'arguments' is already a dict: use it directly instead of json.loads.")
    '''),
    md("## ✅ Your M06 `TinyAgent` works unchanged with `NativeTools`. Check it:"),
    code('''
    from tiny.agent import TinyAgent

    def _agent():
        fake = ScriptedLLM([{"content": "", "tool_call": RAW_CALL}, "It's 42."])
        agent = TinyAgent(fake, nt)
        out = agent.run("6 times 7?")
        msgs = fake.calls[1]["messages"]
        return (expect(out, "It's 42.", "agent.run(...)")
                and expect(fake.calls[0]["tools"], nt.schemas, "tools sent with the 1st LLM call")
                and expect(msgs[-2]["tool_calls"], [RAW_CALL], "the assistant message's tool_calls (the raw call)")
                and expect(msgs[-1], {"role": "tool", "content": "42.0", "tool_call_id": "c1"}, "the tool result message"))
    check("native round-trip with tool_call_id", _agent,
          hint="If tool_calls differs from the raw call, your parse changed the raw dict instead of returning a new Response.")
    '''),
    md("""
    ### 🔬 Explore with a real model (optional; skipped when no LLM is running)
    **What to look for:** print `agent.memory.get_messages()` after the run. Find the assistant message with `tool_calls`, and the
    `role: "tool"` message whose `tool_call_id` matches it. Is `arguments` a string or a dict with your server?
    """),
    code('''
    def _live():
        from tiny.llm import LLM
        tools = NativeTools(); tools.add_tool("multiply", multiply); tools.add_tool("get_weather", get_weather)
        agent = TinyAgent(LLM(**llm_config()), tools)
        print(agent.run("What's the weather in Chennai?"))
        print(agent.trajectory.steps)
    live(_live)
    '''),
    takeaways(
        [
            "Native tool calling is the M06 cycle with parsing moved into a fine-tuned model and the server.",
            "Tool definitions are JSON Schemas; generate them from type hints and docstrings instead of writing them by hand.",
            'Replies carry `tool_calls`; you answer with `role: "tool"` messages linked by `tool_call_id`.',
            "`arguments` may be a JSON string or a dict. An adapter (`parse`) hides the difference from the rest of your code.",
            "The API never runs your function: execution, approval and validation stay in your code.",
        ],
        {
            "JSON Schema": "a standard JSON format for describing the shape of data (types, required fields, enums)",
            "`tools`": "the request field carrying the tool schemas",
            "`tool_calls`": "the reply field listing the calls the model wants, each with an id, a name and arguments",
            "`tool_call_id`": 'links a `role: "tool"` result to the call it answers',
            "Chat template": "the server-side recipe that turns messages and tool schemas into the model's actual prompt tokens",
            "Strict mode": "constrained decoding that forces the arguments to match the schema",
        },
        [
            "Generate a tool schema from a Python function",
            "Read and write the native tool-calling message shapes",
            "Explain why `tool_call_id` matters for parallel calls",
            "Swap prompt-based tools for native ones without touching the agent",
        ],
    ),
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
        "Spec: https://modelcontextprotocol.io (current revision **2026-07-28**, checked 2026-12-21)",
    ],
    "MCP hosts · MCP client · MCP servers · Creating MCP servers · Deployment modes (local / remote)",
) + [
    md("""
    ## 🧠 Concept: one protocol for every tool server

    ### Why this matters
    Every agent app wants the same connections: files, GitHub, databases, chat tools… Without a standard, each of N agent apps writes
    its own adapter for each of M services: **N×M** integrations. The **Model Context Protocol** (MCP, introduced by Anthropic in
    November 2024) defines one protocol instead. Write a server once and every MCP-speaking host (desktop assistants, IDEs, coding
    agents, your `TinyAgent`) can use it: **N+M**.

    ### Analogy: a universal port
    Think of MCP as a USB-C port for agents: one plug shape, many devices. Your agent doesn't need to know how a database or a ticket
    system works, only how to speak MCP. The server author handles the rest.

    ### Roles and primitives
    ```
     ┌──────────────── HOST: your app (TinyAgent) ─────────────────┐
     │   LLM ◄──► agent loop ◄──► MCP CLIENT (MCPTools)             │   one client per server
     └──────────────────────────────┬──────────────────────────────┘
                                    │  JSON-RPC 2.0 messages over a transport:
                                    │  stdio (local subprocess) or Streamable HTTP (remote)
                                    ▼
                ┌──────────── MCP SERVER ────────────┐
                │  tools      the model calls them    │ ──► files, DBs, APIs…
                │  resources  context data to read    │
                │  prompts    reusable templates      │
                └─────────────────────────────────────┘
    ```
    | Primitive | What it is | Example |
    |---|---|---|
    | **Tools** | functions the AI application invokes (usually because the model asked) | `multiply`, `create_issue` |
    | **Resources** | data that gives context | a file's contents, a database schema |
    | **Prompts** | reusable interaction templates | a "summarise this PR" template |

    - **stdio transport:** the server is a local subprocess; messages travel over stdin/stdout (so a stdio server must never `print()` to stdout; log to stderr).
    - **Streamable HTTP transport:** the server is a web service; the client sends HTTP POSTs, and responses may stream.
    - Servers describe their tools **with JSON Schemas** (`inputSchema`), so the client gets native tool definitions (M07) for free.

    ### 🆕 What changed in the current spec (revision 2026-07-28)
    MCP became a **stateless** protocol. Older tutorials (and the book) describe the previous, session-based flow.
    - **No handshake.** The old `initialize` / `notifications/initialized` exchange is gone. Every request carries its protocol version
      and the client's capabilities in its `_meta` field, so a server can handle each request on its own.
    - **`server/discover`.** Servers MUST implement it to advertise their supported versions, capabilities and identity. Clients may
      call it first, or just send requests and handle an `UnsupportedProtocolVersionError`.
    - **No sessions on HTTP.** The `Mcp-Session-Id` header is gone. Each request is its own POST, with headers such as
      `MCP-Protocol-Version`, `Mcp-Method` and `Mcp-Name`. A server that needs state across calls hands out an explicit handle that the
      client passes back as an ordinary tool argument.
    - **Tasks became an extension.** Long-running tasks moved out of the core into the official `io.modelcontextprotocol/tasks` extension.
    - **Multi round-trip requests.** Instead of the server sending its own requests (sampling, elicitation, roots), it returns a
      result with `resultType: "input_required"` and the client retries with the answers. Every result now carries a `resultType`.
    - **Deprecated:** Roots, Sampling and Logging.

    **What this means for our code.** The provided `_session_call` below still calls `session.initialize()`, the legacy handshake.
    The installed Python SDK (mcp 2.x) keeps it for servers on revision 2025-11-25 or earlier, and also offers `session.discover()`,
    which speaks 2026-07-28. The 🧪 cell before exercise 8.2 shows both. The adapter also opens a fresh connection for every call:
    wasteful for stdio (a new subprocess each time), but close in spirit to the stateless design.

    ### Worked example: one tool call on the wire (2026-07-28, simplified)
    ```text
    → {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
       "params": {"name": "multiply", "arguments": {"a": 6, "b": 7},
                  "_meta": {"io.modelcontextprotocol/protocolVersion": "2026-07-28",
                            "io.modelcontextprotocol/clientCapabilities": {}}}}
    ← {"jsonrpc": "2.0", "id": 2,
       "result": {"resultType": "complete", "content": [{"type": "text", "text": "42.0"}]}}
    ```
    And one entry of a `tools/list` result: its `inputSchema` slots straight into M07's `parameters`:
    ```json
    {"name": "multiply", "description": "Multiply two numbers.",
     "inputSchema": {"type": "object", "properties": {"a": {"type": "number"}, "b": {"type": "number"}}, "required": ["a", "b"]}}
    ```
    The Python SDK 2.x exposes it as `tool.input_schema` (snake_case); 1.x used `tool.inputSchema`. Note the result is **text** (`"42.0"`).

    ### Common misconceptions
    - **"MCP replaces tool calling."** No. MCP is how tools are *discovered and invoked across a process boundary*. The model still uses native tool calling (M07); MCP supplies the schemas and runs the calls.
    - **"MCP servers are safe because they follow a standard."** A server is third-party code, and its tool descriptions go straight into your prompt ("tool poisoning"). Approval, sandboxing and pinning stay the host's job.
    - **"MCP keeps a session per client."** Not since 2026-07-28. Servers and SDK code using `initialize` are still common, so clients often support both.
    - **"stdio is only for toys."** It's the standard way to run local servers (desktop apps, IDEs). HTTP is for shared or remote servers.

    ### Sources
    - Book Ch5 MCP notebook, §2 *Adding Tools with MCP* (it uses the earlier, session-based revision).
    - MCP specification 2026-07-28, *Key Changes*: https://modelcontextprotocol.io/specification/2026-07-28/changelog and *Versioning*: https://modelcontextprotocol.io/specification/versioning (checked 2026-12-21: 2026-07-28 is the current revision).
    - MCP *Architecture overview*: https://modelcontextprotocol.io/docs/learn/architecture (checked 2026-12-21: hosts, clients, servers, primitives, statelessness and discovery).
    - MCP Python SDK v2 migration guide: https://py.sdk.modelcontextprotocol.io/v2/migration/ (checked 2026-12-21: `FastMCP` → `MCPServer`, camelCase fields → snake_case, the `initialize` handshake can't negotiate 2026-07-28).
    - Invariant Labs, *Tool Poisoning Attacks* (1 Apr 2025): https://invariantlabs.ai/blog/mcp-security-notification-tool-poisoning-attacks

    Requires the `mcp` package (installed with the `notebooks` dependency group).
    """),
    md("""
    ### 🧪 Try it first: what the server SDK builds from a decorated function
    Run these two cells. The first saves a tiny demo server (one `shout` tool) to `mcp_servers/demo_server.py`. The second loads it
    **in-process** (no subprocess, no protocol) and asks it for its tool list.
    **What to look for:** the SDK turned the type hints into a JSON Schema, just like your `tool_to_schema`, and `times` isn't
    `required` because it has a default.
    """),
    code('''
    %%writefile mcp_servers/demo_server.py
    try:                                   # mcp 2.x
        from mcp.server.mcpserver import MCPServer as Server
    except ImportError:                    # mcp 1.x
        from mcp.server.fastmcp import FastMCP as Server

    mcp = Server("demo")


    @mcp.tool()
    def shout(text: str, times: int = 1) -> str:
        """Repeat a text in capital letters."""
        return " ".join([text.upper()] * int(times))


    if __name__ == "__main__":
        mcp.run()
    '''),
    code('''
    import asyncio
    import runpy
    from concurrent.futures import ThreadPoolExecutor

    def run_async(coro):                   # Jupyter already runs an event loop, so run ours in a worker thread
        with ThreadPoolExecutor(1) as pool:
            return pool.submit(asyncio.run, coro).result()

    demo = runpy.run_path("mcp_servers/demo_server.py")["mcp"]     # import the file without running its __main__ block
    for tool in run_async(demo.list_tools()):
        print(tool.name, "→", tool.description)
        print("   schema:", getattr(tool, "input_schema", None) or tool.inputSchema)
    '''),
    task_card(
        "8.1", "add tools to your MCP server",
        "Add two tools to the toolbox server, so any MCP client (yours, or an app such as a desktop assistant or an IDE) can discover and call them.",
        [("multiply(a=6, b=7)", "42.0"), ('word_count(text="the quick brown fox")', "4")],
        [
            "Copy the pattern of `add`: the `@mcp.tool()` decorator, type hints and a one-line docstring.",
            "`multiply` takes two floats and returns their product.",
            "`word_count` takes a text and returns how many whitespace-separated words it has.",
            "Run the cell, then the pre-flight cell after it, which shows any error the MCP client would otherwise hide.",
        ],
        ["type hints are required: the SDK builds the input schema from them (a check reads `text`'s type)",
         "docstrings become the tool descriptions the model sees"],
        ["server exposes add, multiply, word_count", "MCP tool call works", "schemas come from the server"],
        concepts="decorators, type hints, `str.split`",
    ),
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
    hints(
        """
        An MCP server is just a program that answers `tools/list` and `tools/call` (plus discovery). The SDK's decorator does the
        protocol work, reading your function's name, docstring and type hints to build the tool definition, exactly like your
        `tool_to_schema` from M07 (you saw it in the 🧪 cell).
        """,
        """
        - Copy `add`, rename it and change the body.
        - `len(text.split())` counts words separated by any whitespace.
        - Don't `print()` inside a stdio server: stdout carries the protocol messages. Use stderr if you must log.
        """,
        """
        ```
        @tool  multiply(a: float, b: float) -> float     "Multiply two numbers."       return a × b
        @tool  word_count(text: str) -> int              "Count the words in a text."  return the number of words in text
        ```
        """,
    ),
    md("Pre-flight: if your server file has an error, the MCP client only says *connection closed*. This shows the real error."),
    code('''
    import subprocess, sys
    r = subprocess.run([sys.executable, "-c", "import runpy; runpy.run_path('mcp_servers/toolbox_server.py', run_name='check')"],
                       capture_output=True, text=True)
    print(r.stderr or "✅ server file imports OK")
    '''),
    md("""
    ### 🧪 Try it first: talking to a server over stdio, old and new handshake
    This starts the demo server as a subprocess (like `MCPTools` will) and lists its tools twice: once after the legacy `initialize()`
    handshake, once after the 2026-07-28 `discover()` probe (mcp 2.x only).
    **What to look for:** the negotiated protocol version differs, but the tools are the same.
    """),
    code('''
    import sys
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    demo_params = StdioServerParameters(command=sys.executable, args=["mcp_servers/demo_server.py"])

    async def peek(handshake: str):
        async with stdio_client(demo_params, errlog=None) as (read, write):
            async with ClientSession(read, write) as session:
                if handshake == "discover" and hasattr(session, "discover"):
                    await session.discover()          # 2026-07-28: stateless, server/discover
                else:
                    await session.initialize()        # legacy handshake (2025-11-25 and earlier)
                listed = await session.list_tools()
                print(f"{handshake:>10}: protocol {getattr(session, 'protocol_version', '?')}, tools {[t.name for t in listed.tools]}")

    run_async(peek("initialize"))
    run_async(peek("discover"))
    '''),
    md("""
    ### 🧪 Try it first: closures, and the loop pitfall
    `MCPTools` creates one caller function per server tool, and each must remember **its own** tool name. Run this to see how a
    function can remember a value (a *closure*), and the classic trap with lambdas created in a loop.
    """),
    code('''
    def make_greeter(greeting):
        def greet(name):
            return f"{greeting}, {name}!"     # greet remembers `greeting`: a closure
        return greet                          # return the function itself, don't call it

    hello, hi = make_greeter("Hello"), make_greeter("Hi")
    print(hello("Ada"), "|", hi("Bob"))

    broken = [lambda: word for word in ["a", "b", "c"]]
    print([f() for f in broken])              # ['c', 'c', 'c']: every lambda sees the LAST value of `word`
    fixed = [make_greeter(word) for word in ["a", "b", "c"]]
    print([f("x") for f in fixed])            # a factory function gives each one its own value
    '''),
    task_card(
        "8.2", "plug a server into your registry: `_load` and `_make_caller`",
        "Turn every tool a server offers into a normal registry entry whose function forwards the call over MCP. Then `TinyAgent` can use a server it has never seen.",
        [('MCPTools("mcp_servers/toolbox_server.py").registry', "keys add, multiply, word_count"),
         ("mt.execute(a multiply call with a=6, b=7)", "'42.0' (MCP returns text)"),
         ('mt.mcp_schemas["word_count"]', "the server's JSON Schema for word_count")],
        [
            "`_load`: list the server's tools once, with `run_sync` and `_session_call`.",
            "For each tool, save its input schema in `self.mcp_schemas` under the tool's name (the attribute name differs between SDK versions; see the docstring).",
            "Register each tool with `add_tool`, passing a caller from `_make_caller(tool.name)` and the server's description.",
            "`_make_caller(name)`: return a new function taking `**kwargs` that opens a session, calls the tool `name` with those kwargs, and returns the text of the first content item.",
        ],
        ["the result comes back as text (`'42.0'`, not `42.0`); the check converts it with `float`",
         "each caller must remember its *own* tool name (see the closure 🧪 cell)"],
        ["server exposes add, multiply, word_count", "MCP tool call works"],
        concepts="the given `run_sync` / `_session_call`, closures, your M06 `add_tool`",
    ),
    task_card(
        "8.3", "schemas from the server: `MCPTools.schemas`",
        "Build the native tool schemas from the **server's** JSON Schemas. Your callers only take `**kwargs`, so `tool_to_schema` would see no parameters at all.",
        [("the word_count schema's ['function']['parameters']['properties']['text']['type']", "'string'")],
        [
            'For each registered tool, build the M07 shape: `{"type": "function", "function": {name, description, parameters}}`.',
            "Use the stored server schema as `parameters`.",
        ],
        ["the parameters come from `self.mcp_schemas`, not from the caller's signature"],
        ["schemas come from the server"],
        concepts="the M07 schema shape, dicts",
    ),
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
    md("### Hints for 8.2: `_load` and `_make_caller`"),
    hints(
        """
        `MCPTools` is another **adapter** (like `NativeTools.parse`): the server's tools become ordinary registry entries, so `execute`,
        approval and `TinyAgent` work unchanged. The async SDK hides behind `run_sync`, so the rest of `tiny` stays synchronous.
        """,
        """
        - `run_sync(self._session_call(lambda s: s.list_tools()))` returns a result whose `.tools` is a list; each tool has `.name`, `.description` and its schema.
        - Inside `_make_caller`, define a nested `def caller(**kwargs):` and return `caller` itself (don't call it).
        - In the caller, `s.call_tool(name, kwargs)` is the coroutine to run; the result's `.content[0].text` is the text.
        - `tool.description` can be `None`: pass an empty string instead.
        """,
        """
        ```
        _load():
            tools ← run_sync(session_call(list the tools)).tools
            for each tool:
                mcp_schemas[tool.name] ← tool's schema (input_schema, else inputSchema)
                add_tool(tool.name, _make_caller(tool.name), tool.description or "")

        _make_caller(name):
            define caller(**kwargs):
                result ← run_sync(session_call(call the tool `name` with kwargs))
                return the text of result.content[0]
            return caller              # the function itself, not caller()
        ```
        """,
    ),
    md("### Hints for 8.3: `schemas`"),
    hints(
        """
        The server is the source of truth for its tools' parameters. Your caller is a generic `**kwargs` forwarder, so its signature
        says nothing. MCP's `inputSchema` is already JSON Schema, which is exactly what native tool calling wants.
        """,
        """
        - Loop over `self.registry.items()` to get each name and its registered description.
        - `self.mcp_schemas[name]` slots straight into `parameters`.
        """,
        """
        ```
        schemas:
            return a list with, for each (name, entry) in registry:
                {type: "function",
                 function: {name: name, description: entry.description, parameters: mcp_schemas[name]}}
        ```
        """,
    ),
    code('''
    from tiny.llm import Response
    from tiny.mcp_tools import MCPTools

    try:
        mt = MCPTools("mcp_servers/toolbox_server.py")
        print(mt.descriptions)
    except Exception as exc:
        mt = None
        print(f"⏳ MCPTools(...) failed with {exc!r}. The checks below fail until it works.\\n")
    check("server exposes add, multiply, word_count", lambda: expect(sorted({"add", "multiply", "word_count"} - set(mt.registry)), [],
                                                                     "tools missing from the registry"),
          hint="A NoneType error means MCPTools(...) failed above. Missing tools? Re-run the server's %%writefile cell.")
    check("MCP tool call works", lambda: expect(float(mt.execute(Response(tool_call={"tool": "multiply", "kwargs": {"a": 6, "b": 7}}))), 42.0,
                                                "float(result of multiply 6, 7)"),
          hint="The caller should return result.content[0].text. If execute returns 'Error running ...', print it to see the MCP error.")
    check("schemas come from the server", lambda: expect(
              next(s for s in mt.schemas if s["function"]["name"] == "word_count")["function"]["parameters"]["properties"]["text"]["type"],
              "string", "the type of word_count's 'text' parameter"),
          hint="Use the stored server schema (self.mcp_schemas[name]) as 'parameters'; the caller's own signature is just **kwargs.")
    '''),
    md("""
    ### 🔬 Explore with a real model (optional; skipped when no LLM is running)
    **What to look for:** the agent has never seen `word_count`'s Python code, only the schema the server sent. Does the model pick the
    right tool from the description alone? Try renaming the tool or blanking its docstring in the server, and watch what changes.
    """),
    code('''
    def _live():
        from tiny.agent import TinyAgent
        from tiny.llm import LLM
        agent = TinyAgent(LLM(**llm_config()), mt)
        print(agent.run("How many words are in: 'the quick brown fox jumps over the lazy dog'?"))
    live(_live)
    '''),
    takeaways(
        [
            "MCP turns N×M custom integrations into N+M: any host can use any server through one protocol.",
            "Hosts run one client per server; servers expose tools, resources and prompts over stdio or Streamable HTTP.",
            "Servers send JSON Schemas for their tools, which plug straight into native tool calling.",
            "Since revision 2026-07-28 MCP is stateless: no `initialize` handshake, no `Mcp-Session-Id`, and `server/discover` for discovery.",
            "An MCP server is third-party code: approval and trust decisions stay with the host.",
        ],
        {
            "Host": "the AI application (here `TinyAgent`) that manages MCP clients",
            "Client": "the component that keeps a connection to one server (here `MCPTools`)",
            "Server": "a program exposing tools, resources and prompts over MCP",
            "Transport": "how messages travel: stdio for local subprocesses, Streamable HTTP for remote servers",
            "`server/discover`": "the 2026-07-28 request that returns a server's versions, capabilities and identity",
            "`inputSchema`": "the JSON Schema of a tool's arguments, as sent by the server",
        },
        [
            "Explain host, client, server and the three server primitives",
            "Write an MCP server with the Python SDK",
            "Adapt any stdio MCP server's tools into your own registry",
            "Say what changed in the stateless 2026-07-28 revision",
        ],
    ),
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
    ## 🧠 Concept: from one tool call to an autonomous loop

    ### Why this matters
    M06 to M08 gave the agent hands, but it still made one tool call and stopped. Real tasks need several steps whose order isn't
    known in advance: look something up, *then* decide what to do with the result. This module turns `TinyAgent` into an
    **autonomous loop**: the model keeps choosing actions until it decides it's done, while your code enforces a hard limit.
    It's the architecture of the book's final `TinyAgent`, and the shape of `agentkit.Agent`.

    ### Analogy: a detective's notebook
    A detective writes a thought (*"the butler had a key"*), takes one action (checks the lock), notes what she found, and repeats.
    **ReAct** is that notebook. **Plan-and-Solve** is writing a to-do list on page one and ticking items off. **Reflexion** is
    stepping back every few pages, rereading the notes and asking *"am I going in circles?"*

    ### ReAct: one step per turn
    ```
    THOUGHT: I need the weather first.
    ACTION: {"tool": "get_weather", "kwargs": {"location": "Paris"}}
    OBSERVATION: Sunny, 24°C            ← added by OUR code, never by the model
    THOUGHT: Now I can answer.
    ACTION: {"tool": "final_answer", "kwargs": "It's sunny in Paris."}
    ```

    ### Who owns what
    ```
              ┌───────────────────── TinyAgent.run: the LOOP ─────────────────────┐
     task ──► │  for step = 1 … max_steps:                                         │
              │     _step():  llm.generate ─► planner.parse ─► tools.parse         │
              │                  │ done? (no call, or final_answer) ──────────────┼──► answer
              │                  ▼                                                 │
              │     _execute_action():  tools.execute ─► observation ─► memory     │
              │     reflector.reflect(memory, step)      (optional, every N steps) │
              └────────────── out of steps ─► "Max steps reached without completion."
    ```
    The **planner** owns the reasoning format (prompt + parsing). The **tools** own acting. The **agent** owns the loop.
    **Memory** is what the model sees; the **trajectory** is what happened, for you.

    ### Worked example: the trace the checks use
    | Step | The model writes | After `planner.parse` and `tools.parse` | Your code |
    |---|---|---|---|
    | 1 | `THOUGHT: Need weather.` / `ACTION: get_weather(Paris)` as JSON | reasoning "Need weather.", a tool call | execute → `OBSERVATION: Weather in Paris: Sunny, 24°C` |
    | 2 | `THOUGHT: Need math.` / `ACTION: multiply(2, 3)` as JSON | reasoning "Need math.", a tool call | execute → `OBSERVATION: 6.0` |
    | 3 | `THOUGHT: Done.` / `ACTION: final_answer` with "Sunny, and 2×3=6" | `is_done` is True, content set | return "Sunny, and 2×3=6" |

    Events emitted: `response, tool_call, observation, response, tool_call, observation, response, answer`. The trajectory holds
    3 steps. With `max_steps=2`, the same script never reaches step 3, so `run` returns `"Max steps reached without completion."`

    ### The architecture zoo
    | Architecture | Idea | Origin |
    |---|---|---|
    | ReAct | interleave thought and action, one step at a time | Yao et al. 2023 |
    | Plan-and-Solve / Planner-Executor | write a plan first, then execute and revise it | Wang et al. 2023 |
    | Reflexion | critique your own trajectory and correct course | Shinn et al. 2023 |
    | DAG agents | plan as a dependency graph, run independent steps in parallel | e.g. LLMCompiler, Kim et al. 2024 |
    | Tree-of-Thought | branch several candidate thoughts, evaluate, expand the best (search) | Yao et al. 2023 |

    ### Common misconceptions
    - **"ReAct needs a special model."** It's a prompt format plus a parser; any instruction-following model can try it. `NativeReAct` uses models trained to reason and call tools natively, so there's nothing to parse.
    - **"The model writes the OBSERVATION."** It never should. Your code appends it after running the tool. A model that writes its own observations is inventing results.
    - **"More planning is always better."** A plan costs extra LLM calls and can go stale. For short tasks ReAct alone is cheaper; plans pay off on long, multi-part tasks.
    - **"`max_steps` is error handling."** It's a safety net. If you hit it often, fix the prompt, the tools or the stopping rule.
    - **"Self-reflection always helps."** Without an external signal (test results, errors, a judge), self-critique can also talk a model out of a correct answer (Huang et al. 2024).

    ### Sources
    - Book Ch6 §2 *Adding Autonomy* to §4 *Updating agent.py*, and the native ReAct notebook §3–§4.
    - Yao et al., *ReAct: Synergizing Reasoning and Acting in Language Models* (ICLR 2023): https://arxiv.org/abs/2210.03629
    - Wang et al., *Plan-and-Solve Prompting* (ACL 2023): https://arxiv.org/abs/2305.04091
    - Shinn et al., *Reflexion: Language Agents with Verbal Reinforcement Learning* (2023): https://arxiv.org/abs/2303.11366 (M16 builds its cross-trial version)
    - Yao et al., *Tree of Thoughts* (NeurIPS 2023): https://arxiv.org/abs/2305.10601
    - Kim et al., *An LLM Compiler for Parallel Function Calling* (ICML 2024): https://arxiv.org/abs/2312.04511
    - Huang et al., *Large Language Models Cannot Self-Correct Reasoning Yet* (ICLR 2024): https://arxiv.org/abs/2310.01798
    - arXiv entries checked 2026-12-21.
    """),
    code(TOOLBOX),
    md("""
    ### 🧪 Try it first: the regular-expression tools for `ReAct.parse`
    Run this. It uses a *different* labelled text to show what `re.DOTALL`, a non-greedy `.*?`, a lookahead `(?=...)` and `$` do.
    """),
    code('''
    import re

    text = "NAME: Ada\\nROLE: engineer,\\nloves maths\\nCITY: London"
    print(repr(re.search(r"ROLE:(.*)", text).group(1)))                # '.' stops at a newline
    print(repr(re.search(r"ROLE:(.*)", text, re.DOTALL).group(1)))     # DOTALL: '.' matches newlines too, so it runs to the end
    print(repr(re.search(r"ROLE:(.*?)CITY:", text, re.DOTALL).group(1)))  # non-greedy '*?' stops at the FIRST 'CITY:'
    print(re.findall(r"[0-9]+(?=px)", "10px 20em 30px"))               # lookahead: must be followed by 'px', which isn't captured
    print(repr(re.search(r"CITY:(.*?)$", text, re.DOTALL).group(1)))  # '$' = end of the text (without re.MULTILINE)
    print(re.search(r"AGE:(.*)", text))                                # no match → None: check before calling .group()
    '''),
    task_card(
        "9.1a", "split a ReAct reply: `ReAct.parse`",
        "Split a ReAct reply into its THOUGHT (into `response.reasoning`) and its ACTION (into `response.content`, ready for `tools.parse`).",
        [("THOUGHT: I need the weather. / ACTION: (newline) the get_weather JSON", "reasoning 'I need the weather.', content starts with the JSON"),
         ("Hello!", "content stays 'Hello!'")],
        [
            "Read the text (treat `None` as empty).",
            "Search for what follows `THOUGHT:`, up to the next section label or the end of the text. Do the same for `ACTION:`.",
            "If a THOUGHT was found, store it, stripped, in `response.reasoning`.",
            "If an ACTION was found, store it, stripped, in `response.content`. If not, leave the content alone (the model answered directly).",
            "Return the response.",
        ],
        ["the ACTION JSON starts on the line after `ACTION:` (you need DOTALL and `.strip()`)", "a reply with no sections is kept as it is"],
        ["ReAct parses THOUGHT and ACTION", "ReAct keeps direct answers"],
        concepts="`re.search`, `re.DOTALL`, non-greedy `.*?`, lookahead `(?=...)`",
    ),
    task_card(
        "9.1b", "a plan the agent manages itself: `PlanAndSolve`",
        "Give the agent a to-do list it manages through two tools: `update_plan` writes it, `mark_done` ticks items off, and both return the rendered plan as their observation.",
        [('update_plan(["search", "summarize"])', "'Plan updated:', then the lines '[ ] 1. search' and '[ ] 2. summarize'"),
         ("then mark_done(1)", "'Plan:', then the lines '[x] 1. search' and '[ ] 2. summarize'")],
        [
            '`update_plan`: replace `self.plan` with one `{"task": ..., "done": False}` dict per item, then return the header line `Plan updated:`, a newline and the rendered plan.',
            "`mark_done`: the index is **1-based** (people and models count from 1), so item 1 is `self.plan[0]`. Mark it done and return `Plan:`, a newline and the rendered plan.",
            "`render`: one line per item: `[x]` or `[ ]`, a space, the 1-based number, a dot, a space and the task. Join the lines with newlines (no trailing newline).",
        ],
        ["1-based indexing in `mark_done`", "the exact text format, with no trailing newline"],
        ["PlanAndSolve renders the plan"],
        concepts="list comprehensions, `enumerate(..., start=1)`, conditional expressions",
    ),
    task_card(
        "9.1c", "periodic self-critique: `Reflexion.reflect`",
        "Every `interval` steps, ask the LLM to critique the recent conversation and add the critique to memory, so the agent can correct course.",
        [("interval=2, reflect(m, 1)", "nothing happens"),
         ("interval=2, reflect(m, 2)", "memory gains a user message '[Reflection] <critique>'"),
         ("reflect(m, 0)", "nothing (step 0 never reflects)")],
        [
            "Act only when `step > 0` and `step` is a multiple of `self.interval`.",
            "Build the critique request: one system message asking for a critique, followed by the last 6 messages in memory.",
            "Call `self.llm.generate(...)` and take the reply's content.",
            "Add it to memory as a user message starting with `[Reflection] `.",
        ],
        ["no LLM call on other steps (the fake LLM has only one reply)", "exactly one message is added"],
        ["Reflexion injects a critique every N steps"],
        concepts="`%` (modulo), slicing `[-6:]`, `Memory.add`",
    ),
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
    md("### Hints for 9.1a: `ReAct.parse`"),
    hints(
        """
        The planner owns the *format* of the model's thinking; the tools still own the *action*. `parse` only reshapes the reply:
        the thought goes where the trajectory looks for reasoning (`response.reasoning`, recorded as `Step.thought`), and the action
        JSON goes into `content`, where your M06 `tools.parse` already knows how to find a tool call.
        """,
        """
        - Use `re.DOTALL` so `.` matches newlines: the ACTION JSON often starts on the next line.
        - A non-greedy `(.*?)` followed by a lookahead for the next label (`THOUGHT:`, `ACTION:` or `OBSERVATION:`) **or** the end of the text (`$`) captures exactly one section.
        - `re.search` returns `None` when nothing matches: check before calling `.group(1)`.
        - Don't forget `.strip()`.
        """,
        """
        ```
        parse(response):
            text ← response.content or ""
            section_end ← lookahead for "THOUGHT:" or "ACTION:" or "OBSERVATION:" or the end of the text
            thought ← search  "THOUGHT:" (lazy anything) section_end   in text, with DOTALL
            action  ← search  "ACTION:"  (lazy anything) section_end   in text, with DOTALL
            if thought matched:  response.reasoning ← group 1, stripped
            if action matched:   response.content   ← group 1, stripped
            return response
        ```
        """,
    ),
    md("### Hints for 9.1b: `PlanAndSolve`"),
    hints(
        """
        Planning as tools is a neat trick: the model needs no special planning API. It calls `update_plan` and `mark_done` like any other
        tool, and each call's return value (the rendered plan) lands back in its context as an observation, so the plan stays in view
        without extra machinery.
        """,
        """
        - A list comprehension builds one dict per item.
        - `enumerate(self.plan, start=1)` gives 1-based numbers.
        - A conditional expression picks the box: `"x"` if the item is done, otherwise a space.
        - Optional but kind to models: convert the index with `int(...)` (models sometimes send `"1"`), and return a helpful message for an out-of-range index instead of crashing.
        """,
        """
        ```
        update_plan(items):
            plan ← one {task: item, done: False} per item
            return "Plan updated:" + newline + render()

        mark_done(index):
            plan[index − 1].done ← True
            return "Plan:" + newline + render()

        render():
            for each item, numbered i from 1:
                line ← ("[x]" if item.done else "[ ]") + " " + i + ". " + item.task
            return the lines joined by newline
        ```
        """,
    ),
    md("### Hints for 9.1c: `Reflexion.reflect`"),
    hints(
        """
        Reflexion adds a *meta* step: instead of only acting, the agent periodically looks at its own recent trajectory and writes itself
        feedback. The critique enters memory as an ordinary message, so the next `_step` sees it. (M16 covers the original paper's
        cross-trial version.)
        """,
        """
        - `step % self.interval == 0` is True on multiples of the interval.
        - `memory.get_messages()[-6:]` takes the last six messages (fewer if there aren't six).
        - Put your instruction first, as a `{"role": "system", "content": ...}` message, then the recent messages.
        - Use an f-string for the `[Reflection] ` prefix.
        """,
        """
        ```
        reflect(memory, step):
            if step > 0 and step is a multiple of interval:
                msgs ← [system: "Critique the agent's recent progress …"] + the last 6 memory messages
                critique ← llm.generate(msgs).content
                memory.add("user", "[Reflection] " + critique)
        ```
        """,
    ),
    code('''
    from tiny.llm import Response
    from tiny.planning import ReAct, PlanAndSolve, Reflexion
    from tiny.memory import Memory
    from tiny.tools import Tools

    TXT = 'THOUGHT: I need the weather.\\nACTION:\\n{"tool": "get_weather", "kwargs": {"location": "Paris"}}'
    check("ReAct parses THOUGHT and ACTION", lambda: (
        expect((r := ReAct().parse(Response(content=TXT))).reasoning, "I need the weather.", "reasoning (the THOUGHT text)")
        and expect(r.content[:7], '{"tool"', "the first 7 characters of content (the ACTION JSON)")),
          hint="The JSON starts on the line after 'ACTION:'. Use re.DOTALL and strip() the captured text.")
    check("ReAct keeps direct answers", lambda: expect(ReAct().parse(Response(content="Hello!")).content, "Hello!", "content of a direct answer"),
          hint="With no ACTION section, leave response.content as it was.")

    def _plan():
        p = PlanAndSolve(Tools()); p.update_plan(["search", "summarize"]); out = p.mark_done(1)
        return expect(out, "Plan:\\n[x] 1. search\\n[ ] 2. summarize", "mark_done(1) after update_plan([...])")
    check("PlanAndSolve renders the plan", _plan, hint="mark_done is 1-based: item 1 is self.plan[0]. No trailing newline after the last line.")

    def _reflect():
        m = Memory(); m.add("user", "task"); r = Reflexion(ScriptedLLM(["You keep repeating yourself."]), interval=2)
        r.reflect(m, 1); r.reflect(m, 2)
        return (expect(m.get_messages()[-1], {"role": "user", "content": "[Reflection] You keep repeating yourself."}, "last memory message")
                and expect(len(m.get_messages()), 2, "number of memory messages"))
    check("Reflexion injects a critique every N steps", _reflect,
          hint="Reflect only when step > 0 and step % interval == 0; 'ran out of replies' means you called the LLM on step 1 too.")
    '''),
    md("""
    ### 🧪 Try it first: a loop that returns early, and an event callback
    `run` loops with a limit and stops as soon as a step produces an answer; `on_event` lets outside code watch what happens.
    Here are both patterns on a toy problem.
    """),
    code('''
    def first_even(numbers, max_tries, on_event=None):
        for attempt in range(1, max_tries + 1):          # 1-based attempt numbers
            n = numbers[attempt - 1]
            if on_event:
                on_event("looked", n)                    # tell any watcher what happened
            if n % 2 == 0:
                return f"found {n} on attempt {attempt}" # early exit: the answer
        return "gave up"                                 # only reached when the loop runs out

    seen = []
    print(first_even([3, 5, 8, 9], 4, on_event=lambda kind, payload: seen.append((kind, payload))), seen)
    print(first_even([3, 5, 8, 9], 2))
    '''),
    task_card(
        "9.2", "the autonomous `TinyAgent` (the full architecture from the book)",
        "Replace the one-shot `run` from M06 with the full loop: think → parse → answer or act → observe, repeated until done or out of steps, emitting events along the way.",
        [("the 3-step STEPS script with ReAct(max_steps=5)", "'Sunny, and 2×3=6', with 3 trajectory steps"),
         ("events emitted during that run", "tool_call twice; the last event is answer"),
         ("the same script with ReAct(max_steps=2)", "'Max steps reached without completion.'")],
        [
            "`run`: add the user message (pass `**kwargs` through), start a trajectory run, then loop `step` from 1 to `planner.max_steps`.",
            "In each iteration call `_step()`. If it returns something other than `None`, that's the final answer: return it.",
            "After a step that didn't finish, let the reflector (if there is one) `reflect(memory, step)`.",
            "After the loop, return the max-steps message.",
            "`_step`: generate with the tool schemas, store the assistant message (content + raw tool call), emit `response`, then parse twice: planner first, tools second.",
            "If the tools say it's done: record an answer step, emit `answer`, return the content. Otherwise return `_execute_action(response)`.",
            "`_execute_action`: emit `tool_call`, execute, build the observation, add it to memory (with `tool_call_id`), record an action step, emit `observation`, return `None`.",
        ],
        ["the `final_answer` text is returned (`is_done` puts it into `content`)",
         "the loop stops after `max_steps` even if the model never finishes",
         "the first step's `thought` comes from the planner's parse, so parse before recording"],
        ["autonomous ReAct loop reaches final_answer", "max_steps stops runaway agents"],
        concepts="your M06 agent, `ReAct.parse` (9.1a), `Tools.parse` / `is_done` / `execute` / `observation` (M06), `self._emit`",
    ),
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
    hints(
        """
        This is the M01 loop diagram made real: `_step` is *reason* (and maybe *answer*), `_execute_action` is *act* and *observe*, and
        `run` is the loop with its stopping rules. `_step` returns `None` to mean *keep going* and a string to mean *here's the answer*,
        a small contract that keeps `run` tiny. Events (`on_event`) let UIs, logging and evaluation watch the loop without changing it.
        """,
        """
        - `for step in range(1, self.planner.max_steps + 1):` gives 1-based step numbers for the reflector.
        - Compare with `is not None`: an empty-string answer is still an answer.
        - Order matters in `_step`: the planner extracts the ACTION text first, then the tools turn it into a call.
        - Store the assistant message **before** parsing, so memory holds what the model actually said.
        - Most of `_execute_action` is the middle part of your M06 `run`.
        """,
        """
        ```
        run(task, **kwargs):
            memory.add("user", task, **kwargs);  trajectory.new_run(task)
            for step = 1 … planner.max_steps:
                result ← _step()
                if result is not None: return result
                if there is a reflector: reflector.reflect(memory, step)
            return "Max steps reached without completion."

        _step():
            response ← llm.generate(memory's messages, tools = tools.schemas)
            memory.add("assistant", response.content, tool_call = response.tool_call)
            emit("response", response)
            response ← tools.parse(planner.parse(response))
            if tools.is_done(response):
                record answer step;  emit("answer", response.content);  return response.content
            return _execute_action(response)

        _execute_action(response):
            emit("tool_call", response.tool_call)
            role, obs ← tools.observation(tools.execute(response))
            memory.add(role, obs, tool_call_id = the tool call's "id")
            record action step with obs;  emit("observation", obs)
            return None
        ```
        """,
    ),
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
        return (expect(out, "Sunny, and 2×3=6", "a.run(...)")
                and expect(len(s), 3, "number of trajectory steps")
                and expect(s[0].thought, "Need weather.", "the first step's thought")
                and expect("Sunny" in s[0].observation, True, "'Sunny' in the first step's observation")
                and expect(events.count("tool_call"), 2, "number of tool_call events")
                and expect(events[-1], "answer", "the last event"))
    check("autonomous ReAct loop reaches final_answer", _loop,
          hint="An empty thought means you recorded the step before planner.parse ran. Print `events` to see what your loop emitted.")
    check("max_steps stops runaway agents", lambda: expect(TinyAgent(ScriptedLLM(list(STEPS)), make_tools(), ReAct(max_steps=2))
          .run("x"), "Max steps reached without completion.", "run(...) with max_steps=2"),
          hint="Loop at most planner.max_steps times, then return the max-steps message.")
    '''),
    md("""
    ### 🔬 Explore with real models (optional; skipped when no LLM is running)
    **What to look for:** watch the `[response]`, `[tool_call]` and `[observation]` lines. Does the text model stick to one
    THOUGHT/ACTION per turn, or does it write fake observations? How many steps does each version need? Try adding
    `reflector=Reflexion(LLM(**llm_config()), interval=2)` and see whether the critique changes anything.
    """),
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
    takeaways(
        [
            "An autonomous agent is a loop: the model picks the next action until it decides it's done, and your code enforces `max_steps`.",
            "ReAct interleaves THOUGHT and ACTION, one step per turn; your code adds every OBSERVATION.",
            "The planner owns the reasoning format, the tools own acting, the agent owns the loop.",
            "Plans (Plan-and-Solve) and critiques (Reflexion) are just more messages and tools in the same loop.",
            "Events (`on_event`) make the loop observable without changing it.",
        ],
        {
            "ReAct": "Reason + Act: alternate a thought and one action per turn, reading an observation in between",
            "Planner": "the component that owns the reasoning format (prompt + parser)",
            "Stopping mechanism": "`final_answer` / no tool call, plus the hard `max_steps` limit",
            "Plan-and-Solve": "write a plan first, then execute it step by step",
            "Reflexion": "periodically critique your own recent trajectory and feed the critique back",
            "Trajectory": "the recorded steps (thought, action, observation, answer) of a run",
        },
        [
            "Build an agent loop with a hard stop",
            "Parse a ReAct reply with regular expressions",
            "Give an agent tools to manage its own plan",
            "Name the main planning architectures and when each one pays off",
        ],
    ),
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
        "Agent Skills specification: https://agentskills.io/specification (checked 2026-12-21)",
    ],
    "Prompt engineering (specific, contextual, examples, format) · Context management",
) + [
    md("""
    ## 🧠 Concept: skills are recipes loaded on demand

    ### Why this matters
    As an agent gains abilities, the instructions for *how* to do things pile up: write notes in our format, review a PR our way,
    process these PDFs. Stuffing them all into the system prompt wastes context on every call and distracts the model.
    **Skills** package that know-how as files that load only when needed. Anthropic introduced Agent Skills in October 2025 and
    published the format as an open standard (agentskills.io) in December 2025.

    A tool *does* something; a **skill** *teaches* the agent how to do something (steps, format, examples).

    ### Analogy: a recipe shelf
    A cook doesn't memorise every recipe. They glance at the **titles on the spines** (always visible, cheap), pull down **one book**
    when they need it, and only open its **appendix** for a special technique. Those are the three levels of progressive disclosure.

    ### Progressive disclosure
    ```
      level 1: always in context    level 2: on activation        level 3: only if needed
     ┌──────────────────────────┐   ┌─────────────────────────┐   ┌──────────────────────────┐
     │ name + description        │──►│ the SKILL.md body        │──►│ scripts/, references/,    │
     │ (about 100 tokens each)   │   │ (under 5k tokens advised)│   │ assets/ the body points to│
     └──────────────────────────┘   └─────────────────────────┘   └──────────────────────────┘
    ```
    In `tiny`, level 1 is the tool **schema** (name + description) and level 2 is the tool's **return value**. Since "deciding to
    activate" is exactly what tool calling does, activating a skill *is* a tool call.

    ### Tool vs skill vs system prompt
    | | Tool | Skill | System prompt |
    |---|---|---|---|
    | Gives the agent | an action or data | instructions: how to do X | always-on rules and persona |
    | In context | schema always; result after a call | description always; body after activation | always |
    | Example | `read_file` | the `meeting_notes` recipe | "You are a helpful assistant." |

    ### Worked example: what the model sees
    Before activation, only this schema is sent with each request:
    ```json
    {"type": "function", "function": {"name": "meeting_notes",
      "description": "Activate to get instructions for: Turn a raw meeting transcript into structured notes with decisions and action items.",
      "parameters": {"type": "object", "properties": {}, "required": []}}}
    ```
    Then a run looks like this:
    ```
    user      : Make meeting notes from standup.txt
    assistant : → meeting_notes()                        ← the model decides the skill applies
    tool      : ## Steps  1. Read the transcript …       ← level 2: your recipe enters the context
    assistant : → read_file(path="standup.txt")          ← it follows the recipe
    tool      : Priya: API is done, starting the dashboard. Ken: blocked on …
    assistant : ## Summary … ## Decisions … ## Action items …
    ```

    ### Writing a good SKILL.md is prompt engineering
    - **Description:** say what it does **and when to use it**, with the keywords a request would contain.
    - **Body:** numbered steps, the exact output format, a short example, and the edge cases ("no due date → write n/a", "don't invent facts").
    - Keep it short. Move long reference material into separate files (level 3).

    ### Common misconceptions
    - **"A skill is just a long system prompt."** The whole point is that the body is **not** in the prompt until it's needed. One check tests exactly that.
    - **"Skills replace tools."** Skills often *use* tools (our recipe calls `read_file`). A skill is know-how; a tool is a capability.
    - **"Frontmatter is free-form."** In the open standard, `name` and `description` are required. `name` allows only lowercase letters, digits and hyphens (max 64 characters, and it must match the folder name); `description` is at most 1024 characters. To keep the exercise small we use `meeting_notes` (with an underscore) and a hand-rolled `key: value` parser. A spec-compliant loader would use `meeting-notes` and a YAML parser.
    - **"Activation is magic."** In our design it's an ordinary tool call that returns text.

    ### Sources
    - Book Ch5 skills notebook, §2 *Adding Recipes with SKILL.md* and §3 *Running your TinyAgent*.
    - Agent Skills specification: https://agentskills.io/specification (checked 2026-12-21: frontmatter fields, directory layout, progressive-disclosure token guidance).
    - Anthropic Engineering, *Equipping agents for the real world with Agent Skills* (16 Oct 2025, open-standard update 18 Dec 2025): https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills (checked 2026-12-21).
    """),
    code('''
    from pathlib import Path
    Path("skills/meeting_notes").mkdir(parents=True, exist_ok=True)
    Path("workspace").mkdir(exist_ok=True)
    Path("workspace/standup.txt").write_text(
        "Priya: API is done, starting the dashboard. Ken: blocked on DB credentials, need them from ops by Friday. "
        "Priya: let's ship v1.2 on Monday. Ken: agreed. Priya will write the release notes.", encoding="utf-8")
    '''),
    task_card(
        "10.1", "write the recipe: `SKILL.md`",
        "Finish the `meeting_notes` recipe so that a model following it turns the standup transcript into consistent, useful notes.",
        [("workspace/standup.txt (Priya and Ken's standup)", "notes with a summary, the decision (ship v1.2 on Monday) and action items with owners and due dates")],
        [
            "Keep the frontmatter exactly as it is (the checks read `name` and `description`).",
            "Replace the TODO line with your own steps: which sections, in which order, in which format.",
            "Say how to name owners and dates, and what to write when something is missing.",
            "Add a rule against making things up, and optionally a tiny example of the output.",
        ],
        ["the word TODO must not appear anywhere in the file", "the body must still contain `## Steps` (the activation check looks for it)"],
        ["you wrote the rest of the recipe", "activating returns the instructions"],
        concepts="prompt engineering: be specific, give context, show an example, fix the output format",
    ),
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
    hints(
        """
        You're writing instructions for a capable colleague who has never seen your team's notes. Vague steps ("summarise it") give
        different output every run; specific steps with a fixed format give consistent notes you can compare and evaluate (M11).
        """,
        """
        - Decide the sections first (e.g. summary, decisions, action items) and the format of each (bullets? a table with owner, action and due date?).
        - Say where owners and dates come from (the transcript's own words) and what to write when one is missing.
        - One "don't invent facts" line prevents a lot of hallucinated deadlines.
        - Re-run the `%%writefile` cell after editing.
        """,
        """
        A skeleton to fill in (not a finished recipe):
        ```
        ## Steps
        1. Read the transcript with the `read_file` tool.
        2. <find who took part>
        3. <write these sections, in this order: …>      ← name each one and give its format
        4. <the rule for owners and due dates>
        5. <what to do when information is missing; never invent>
        ## Example
        <three or four lines showing the output format>
        ```
        """,
    ),
    md("""
    ### 🧪 Try it first: splitting a document, and faking a signature
    Run this. It splits a *different* document on `---` and shows how setting `__signature__` changes what `inspect` reports about a
    function that actually accepts anything.
    """),
    code('''
    import inspect

    doc = "---\\ntitle: Pancakes\\nserves: 4\\n---\\n## Method\\nMix, rest, fry."
    print(doc.split("---", 2))                       # at most 2 splits → 3 parts: '', the header lines, the body

    def flexible(**kwargs):                          # accepts any keyword arguments, or none
        return "ok"

    print(inspect.signature(flexible))               # (**kwargs)
    flexible.__signature__ = inspect.Signature()     # now it *looks* like it takes no parameters
    print(inspect.signature(flexible))               # ()
    print(flexible(junk=1))                          # ...but it still accepts junk when called
    '''),
    task_card(
        "10.2", "read the metadata: `parse_frontmatter`",
        "Turn the frontmatter's `key: value` lines into a dict.",
        [("'name: x' and 'description: does: things' on two lines", '{"name": "x", "description": "does: things"}'),
         ("a line without a colon", "ignored")],
        [
            "Go through the text line by line.",
            "Skip lines without a colon.",
            "Split each remaining line at the **first** colon only, so values may contain colons.",
            "Strip the whitespace from the key and the value, and store them.",
        ],
        ["a value containing a colon (`does: things`)", "a trailing empty line"],
        ["frontmatter parsing"],
        concepts="`str.splitlines`, `str.split(sep, maxsplit)`, `str.strip`",
    ),
    task_card(
        "10.3", "a skill is a tool: `Skills.add_skill`",
        "Register a skill as a no-argument tool: its description is always visible (in the schema), but its instructions only appear when the tool is called.",
        [('sk.add_skill("skills/meeting_notes/SKILL.md")', "'meeting_notes' in sk.registry"),
         ("calling the meeting_notes tool", "returns the body, which contains ## Steps"),
         ("sk.schemas[0]", "the description mentions the meeting transcript; properties is empty; no ## Steps")],
        [
            "Read the file and split it on `---` at most twice: an empty part (the file starts with `---`), the frontmatter, the instructions.",
            "Parse the frontmatter with your `parse_frontmatter`.",
            "Define a small function that ignores any arguments it gets and returns the instructions.",
            "Give it an empty signature (so your M07 `tool_to_schema` sees no parameters) and the description as its docstring.",
            "Register it with `add_tool` under the skill's name, with the description `Activate to get instructions for: <description>`.",
        ],
        ["the schema has no parameters", "the instructions are NOT in the schema, only in the tool's return value",
         "models sometimes pass junk arguments: the function must accept and ignore them"],
        ["skill registered as a tool", "activating returns the instructions", "progressive disclosure: instructions NOT in schemas",
         "skill schema takes no parameters"],
        concepts="`str.split('---', 2)`, closures (M08), `inspect.Signature()`, your M07 `NativeTools`",
    ),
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
    md("### Hints for 10.2: `parse_frontmatter`"),
    hints(
        """
        Frontmatter is metadata at the top of a file, between two `---` lines. The open standard uses YAML; a few `key: value` lines
        are enough for us. The trap is a value that contains a colon itself.
        """,
        """
        - `line.split(":", 1)` splits at the first colon only and always gives two parts when there is a colon.
        - `if ":" in line` skips the other lines.
        """,
        """
        ```
        parse_frontmatter(text):
            result ← {}
            for each line in text's lines:
                if the line contains ":":
                    key, value ← split the line at its FIRST ":"
                    result[key stripped] ← value stripped
            return result
        ```
        """,
    ),
    md("### Hints for 10.3: `add_skill`"),
    hints(
        """
        This is progressive disclosure in code: the description lives in the **schema** (sent with every request, cheap), and the
        instructions live in the tool's **return value** (sent only after the model activates the skill). The function is a closure over
        the instructions, the same trick as M08's callers.
        """,
        """
        - `text.split("---", 2)` returns three parts; unpack them into three names and ignore the first.
        - Inside `add_skill`, define a nested function with `**kwargs` that returns the instructions.
        - Setting its `__signature__` to `inspect.Signature()` makes `inspect.signature` report no parameters, so the generated schema has empty `properties` (see the 🧪 cell).
        - Your M07 `schemas` uses the **registered** description, so pass the description to `add_tool`.
        """,
        """
        ```
        add_skill(path):
            text ← read the file
            _, front, body ← split text on "---", at most 2 splits
            meta ← parse_frontmatter(front);  instructions ← body stripped
            define skill(**anything): return instructions
            skill's signature ← an empty signature
            description ← "Activate to get instructions for: " + meta's description
            skill's docstring ← description
            add_tool(meta's name, skill, description)
        ```
        """,
    ),
    code('''
    from tiny.llm import Response
    from tiny.skills import parse_frontmatter, Skills

    check("frontmatter parsing", lambda: expect(parse_frontmatter("name: x\\ndescription: does: things\\n"),
                                                {"name": "x", "description": "does: things"}, "parse_frontmatter(...)"),
          hint="Split each line at the FIRST colon only: 'does: things' contains a colon too.")
    sk = Skills()
    try:
        sk.add_skill("skills/meeting_notes/SKILL.md")
    except Exception as exc:
        print(f"⏳ add_skill failed with {exc!r}. The checks below fail until it works.\\n")
    check("skill registered as a tool", lambda: "meeting_notes" in sk.registry,
          hint="Register the skill with add_tool under its frontmatter name.")
    check("activating returns the instructions", lambda: "## Steps" in sk.execute(Response(tool_call={"tool": "meeting_notes", "kwargs": {}})),
          hint="The tool must RETURN the text after the second '---' (it contains ## Steps).")
    check("progressive disclosure: instructions NOT in schemas", lambda: "## Steps" not in str(sk.schemas) and "meeting transcript" in str(sk.schemas),
          hint="Pass the description to add_tool; the instructions belong only in the function's return value, never in its docstring.")
    check("skill schema takes no parameters", lambda: expect(sk.schemas[0]["function"]["parameters"]["properties"], {}, "the skill schema's properties"),
          hint="Set skill.__signature__ = inspect.Signature() so tool_to_schema sees no parameters.")
    check("you wrote the rest of the recipe", lambda: "TODO" not in Path("skills/meeting_notes/SKILL.md").read_text(),
          hint="Replace the TODO line in SKILL.md with your own steps, then re-run that %%writefile cell.")
    '''),
    md("""
    ### 🔬 Explore with a real model (optional; skipped when no LLM is running)
    **What to look for:** does the model call `meeting_notes` *before* `read_file`? Do its notes follow your sections and format?
    If not, sharpen the skill's description (when to use it) or its steps, re-run the `SKILL.md` cell and try again.
    """),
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
    takeaways(
        [
            "A tool *does* something; a skill *teaches* the agent how to do something.",
            "Progressive disclosure: only name + description are always in context; the body loads on activation; extra files only when needed.",
            "Activating a skill can simply be a tool call that returns the instructions.",
            "Writing `SKILL.md` is prompt engineering: specific steps, a fixed output format, an example, edge cases.",
            "The open Agent Skills standard (agentskills.io) fixes the required frontmatter fields and the folder layout.",
        ],
        {
            "Skill": "a folder with a `SKILL.md` (frontmatter + instructions) and optional resources, loaded on demand",
            "Frontmatter": "the metadata block between `---` lines at the top of `SKILL.md`",
            "Progressive disclosure": "loading information in stages so the context holds only what the task needs",
            "Activation": "the moment the agent decides a skill applies and loads its instructions",
            "Context window": "everything the model can see in one request; every always-on token costs on every call",
        },
        [
            "Write a `SKILL.md` that produces consistent output",
            "Explain the three levels of progressive disclosure",
            "Register a skill as a tool whose schema hides the instructions",
            "Choose between a tool, a skill and the system prompt for a new capability",
        ],
    ),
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
