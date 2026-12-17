"""Original Stage 1 modules (generated 2026-12-17). Edit here, then regenerate one notebook:

    uv run python scripts/curriculum/modules/core_m00_m05.py 03_reasoning [--force]

`--force` overwrites the notebook: only do that if the learner hasn't started it (it holds their solutions).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nbtools import REF, code, footer, header, md, write_notebook  # noqa: E402

MODULES = {}

# =============================================================================== M00
MODULES["00_setup_first_llm_call"] = header(
    "M00", "Setup & Your First Raw LLM Call", "Ch2 · Inference engines", 45,
    [
        "Run an LLM locally (Ollama / LM Studio / llama.cpp) or point to a cloud endpoint",
        "Call the OpenAI-compatible `/chat/completions` API with **nothing but the standard library**",
        "Read a raw response: `choices`, `message`, `finish_reason`, `usage`",
        "Get a feel for how `temperature` and `max_tokens` change the output",
    ],
    [
        "[docs/guides/llm-setup.md](../docs/guides/llm-setup.md): install a backend and pull a model",
        f"Book Ch2 §2 *Inference Engines* · reference: [{REF}/chapter02/chapter02.ipynb]({REF}/chapter02/chapter02.ipynb)",
    ],
    "Prerequisites · REST API knowledge · Open vs closed weight models",
) + [
    md("""
    ## 🧠 Concept: an LLM is just an HTTP endpoint

    Nearly every inference engine (Ollama, LM Studio, llama.cpp, vLLM, OpenRouter, Gemini, OpenAI…) exposes the
    same **OpenAI-compatible** API:

    ```
    POST {base_url}/chat/completions
    Authorization: Bearer <api_key>
    {"model": "...", "messages": [{"role": "user", "content": "Hi"}], "temperature": 0.7}
    ```

    The response is JSON: `choices[0].message.content` is the text, `finish_reason` says *why* it stopped
    (`stop`, `length`, `tool_calls`), and `usage` counts tokens (that's what you pay for with cloud models).

    **Agent frameworks hide this call, but every agent is built on it.** We will never hide it from ourselves.
    """),
    code("""
    cfg = llm_config()
    cfg  # edit the repo-root .env (copy from .env.example) if this isn't what you want
    """),
    md("## 🛠️ Exercise 0.1: build the request (pure function, no network)"),
    code('''
    import json
    import urllib.request


    def build_chat_request(cfg: dict, messages: list[dict], **params) -> urllib.request.Request:
        """Return a POST Request to {base_url}/chat/completions.

        Body: {"model": cfg["model"], "messages": messages, **params}
        Headers: Content-Type: application/json, Authorization: Bearer <api_key>
        """
        # TODO: json-encode the body to bytes and build a urllib.request.Request
        raise NotImplementedError
    '''),
    code('''
    def _req_ok():
        req = build_chat_request({"model": "m", "base_url": "http://x/v1", "api_key": "k"},
                                 [{"role": "user", "content": "hi"}], temperature=0)
        body = json.loads(req.data)
        return (req.full_url == "http://x/v1/chat/completions" and req.get_method() == "POST"
                and body == {"model": "m", "messages": [{"role": "user", "content": "hi"}], "temperature": 0}
                and req.get_header("Authorization") == "Bearer k")

    check("request is built correctly", _req_ok)
    '''),
    md("## 🛠️ Exercise 0.2: parse the response (pure function)"),
    code('''
    SAMPLE = {
        "model": "gemma4:e4b",
        "choices": [{"index": 0, "finish_reason": "stop",
                     "message": {"role": "assistant", "content": "Paris."}}],
        "usage": {"prompt_tokens": 12, "completion_tokens": 3, "total_tokens": 15},
    }


    def extract(data: dict) -> tuple[str, str, int]:
        """Return (content, finish_reason, total_tokens) from a chat completion."""
        # TODO
        raise NotImplementedError


    check("extract() reads content / finish_reason / tokens", lambda: extract(SAMPLE) == ("Paris.", "stop", 15))
    '''),
    md("## 🛠️ Exercise 0.3: put them together and call your model"),
    code('''
    def chat(cfg: dict, messages: list[dict], **params) -> dict:
        """Send the request and return the decoded JSON response."""
        # TODO: urllib.request.urlopen(build_chat_request(...)) then json.loads(...)
        raise NotImplementedError


    def _live():
        data = chat(cfg, [{"role": "user", "content": "In one sentence: what is an AI agent?"}])
        print(json.dumps(data, indent=2)[:1500])
        check("live chat call works", lambda: extract(data)[0])

    live(_live)
    '''),
    md("""
    ## 🔬 Explore: generation controls

    Run each experiment and **write down what you observe** in your journal.

    1. `temperature=0` three times, then `temperature=1.5` three times, with the same prompt. What changes?
    2. `max_tokens=5`: what is `finish_reason` now?
    3. Add `stop=["."]`: what happens?
    """),
    code('''
    def _explore():
        prompt = [{"role": "user", "content": "Invent a name for a coffee shop run by robots."}]
        for t in (0, 0, 0, 1.5, 1.5, 1.5):
            print(t, "→", extract(chat(cfg, prompt, temperature=t))[0])
        print(extract(chat(cfg, prompt, max_tokens=5)))

    live(_explore)
    '''),
] + footer(
    "M00",
    [
        "What exactly travels over the wire when you 'talk to an LLM'? Draw the request and response.",
        "Why does `finish_reason` matter for an agent that must detect a *complete* answer?",
        "Local vs cloud model: list two trade-offs for learning, and two for production.",
    ],
    "In `agentkit` this becomes `agentkit/llm.py`. We'll keep the 'pure build / pure parse / thin I/O' split you just used, because it makes the client testable without a network.",
)

# =============================================================================== M01
MODULES["01_agent_anatomy"] = header(
    "M01", "Anatomy of an Agent", "Ch1 · Introduction to AI Agents", 40,
    [
        "Explain the agent loop: **perceive → reason → act → observe**, repeated until done",
        "Tell the difference between an LLM, a workflow and an agent",
        "Create the `tiny/` prototype package and the first `TinyAgent` skeleton",
        "Build a toy agent *without any LLM* to feel the loop mechanics",
    ],
    [
        f"Book Ch1 · reference: [{REF}/chapter01/chapter01.ipynb]({REF}/chapter01/chapter01.ipynb)",
        "roadmap.sh PDF → *AI Agents 101* box",
    ],
    "What are AI agents? · What are tools? · Agent loop",
) + [
    md("""
    ## 🧠 Concept: what makes something an *agent*?

    | | Decides **what** to do | Decides **when it's done** | Acts on the world |
    |---|---|---|---|
    | Plain LLM call | ❌ (you ask, it answers) | ❌ | ❌ |
    | Workflow / chain | ❌ (the code fixes the steps) | ❌ | ✅ |
    | **Agent** | ✅ (the model picks the next action) | ✅ | ✅ (via tools) |

    An agent is an LLM in a **loop**, with **tools** to act, **memory** to remember, and a **planner**
    that structures its reasoning. The book adds each of those as a separate module to a `TinyAgent`:

    ```
    TinyAgent ──► llm      (M02)  the "brain"
              ├─► memory   (M04)  conversation + knowledge
              ├─► tools    (M06)  the "hands"
              └─► planner  (M09)  autonomy: THOUGHT → ACTION → OBSERVATION loop
    ```
    """),
    md("## 🛠️ Exercise 1.1: create the `tiny` package and the agent skeleton"),
    code('''
    %%writefile tiny/__init__.py
    """tiny: the scrappy prototype we grow through the Stage 1 notebooks."""
    '''),
    code('''
    %%writefile tiny/agent.py
    class TinyAgent:
        """A minimal, modular, educational agent. Each component is added in a later module."""

        def __init__(self):
            self.llm = None      # M02: the brain
            self.memory = None   # M04: memory
            self.tools = None    # M06: tools
            self.planner = None  # M09: planning / autonomy

        def run(self, task: str) -> str:
            """Entry point: perceive a task and return a final answer."""
            # TODO: delegate to self._step(task) and return its result
            raise NotImplementedError

        def _step(self, task: str) -> str:
            """One step of the loop. For now: return f"Received: {task}"."""
            # TODO
            raise NotImplementedError

        def _execute_action(self, action: str) -> str:
            """Act on the world. Placeholder until tools exist: return f"Executed action: {action}"."""
            # TODO
            raise NotImplementedError
    '''),
    code('''
    from tiny.agent import TinyAgent

    check("TinyAgent.run echoes the task", lambda: TinyAgent().run("What is 2 + 2?") == "Received: What is 2 + 2?")
    check("_execute_action placeholder", lambda: TinyAgent()._execute_action("x") == "Executed action: x")
    '''),
    md("""
    ## 🛠️ Exercise 1.2: an agent with no LLM (feel the loop)

    A thermostat "agent" must bring a room to a **target temperature**. Each loop iteration:

    1. **Perceive**: read the current temperature (the *observation*)
    2. **Reason**: decide an action: `"heat"` (+1°), `"cool"` (−1°) or `"done"`
    3. **Act**: call the tool, which changes the world
    4. **Observe**: the new temperature becomes the next perception

    Replace the `decide` rule with an LLM and you have a real agent. Everything else stays the same.
    """),
    code('''
    def heat(state): state["temp"] += 1; return state["temp"]
    def cool(state): state["temp"] -= 1; return state["temp"]
    TOOLS = {"heat": heat, "cool": cool}


    def decide(observation: int, target: int) -> str:
        """The 'brain': return "heat", "cool" or "done"."""
        # TODO
        raise NotImplementedError


    def thermostat_agent(start: int, target: int, max_steps: int = 50) -> list[str]:
        """Run the loop; return the list of actions taken (ending with "done").
        Stop after max_steps even if not done. That's your first *stopping mechanism*."""
        state, actions = {"temp": start}, []
        # TODO: loop: observation = state["temp"]; action = decide(...); record it;
        #       if done → return; else TOOLS[action](state)
        raise NotImplementedError
    '''),
    code('''
    check("thermostat heats up", lambda: thermostat_agent(18, 21) == ["heat", "heat", "heat", "done"])
    check("thermostat cools down", lambda: thermostat_agent(23, 21) == ["cool", "cool", "done"])
    check("thermostat respects max_steps", lambda: len(thermostat_agent(0, 1000, max_steps=5)) == 5)
    '''),
] + footer(
    "M01",
    [
        "In your own words: what is the minimum set of pieces something needs to count as an *agent*?",
        "Where in `thermostat_agent` are perception, reasoning, action and observation? What would the LLM replace?",
        "Why does every agent need a `max_steps`-style stopping mechanism? What could go wrong without it?",
        "Look at the roadmap's example use cases (personal assistant, code generation, data analysis…). Pick one and describe its tools and observations.",
    ],
    "`agentkit.Agent` will keep the same `run()` → `step()` → `execute_action()` shape, but as a well-defined loop with hooks and events.",
)

# =============================================================================== M02
MODULES["02_llm_brain"] = header(
    "M02", "The Brain: an LLM Wrapper", "Ch2 · Large Language Models", 75,
    [
        "Wrap the raw API in an `LLM` class returning a structured `Response`",
        "Separate **pure** logic (`_build_body`, `_parse`) from I/O so it's testable offline",
        "Expose generation controls (temperature, top_p, max_tokens, stop, penalties)",
        "Record what happened in a `Trajectory` of `Step`s",
        "**Beyond the book:** stream tokens with Server-Sent Events",
        "Give `TinyAgent` a brain",
    ],
    [
        f"Book Ch2 §4–6 · reference: [{REF}/chapter02/chapter02.ipynb]({REF}/chapter02/chapter02.ipynb) and `src/illustrated_agents/llm.py`",
        "roadmap.sh → *LLM Fundamentals* (tokenization, context windows, token pricing, generation controls, streamed vs unstreamed)",
    ],
    "Model mechanics · Generation controls · Streaming · Reasoning vs standard models",
) + [
    md("""
    ## 🧠 Concepts

    **Tokens & context windows.** Models read and write *tokens* (~¾ of an English word). The context window
    (e.g. 128k tokens) caps prompt + output. Cloud pricing is per token, and input and output are priced differently.
    An agent re-sends its whole history every step, so **agent cost grows roughly quadratically with steps**.

    **Generation controls** (all optional body fields):

    | Param | Effect |
    |---|---|
    | `temperature` | randomness. 0 ≈ deterministic, >1 creative/chaotic |
    | `top_p` | sample only from the smallest token set whose probability adds up to `p` |
    | `max_tokens` | hard cap on output length (`finish_reason="length"` if hit) |
    | `stop` | strings that end generation early |
    | `frequency_penalty` / `presence_penalty` | discourage repetition / encourage new topics |

    **Reasoning models** produce hidden "thinking" before answering. OpenAI-compatible servers return it as
    `message.reasoning` or `message.reasoning_content`, and many accept `reasoning_effort`.

    **Design rule we follow everywhere:** one `Response` type that the rest of the agent understands,
    whatever the provider. The provider differences stay *inside* `LLM`.
    """),
    md("## 🛠️ Exercise 2.1: `Response`, `LLM` (with streaming), written to `tiny/llm.py`"),
    code('''
    %%writefile tiny/llm.py
    import json
    import urllib.request
    from dataclasses import dataclass, field
    from typing import Iterator


    @dataclass
    class Response:
        """Provider-neutral result of one LLM call."""
        content: str | None = ""
        reasoning: str | None = None
        tool_call: dict | None = None
        metadata: dict = field(default_factory=dict)


    class LLM:
        def __init__(self, model: str, base_url: str = "http://localhost:11434/v1",
                     api_key: str = "no_key", think: bool | None = None, **params):
            """params = default generation controls, e.g. temperature=0.2, max_tokens=512."""
            self.model, self.base_url, self.api_key = model, base_url.rstrip("/"), api_key
            self.think, self.params = think, params

        # ---- pure: no network -------------------------------------------------
        def _build_body(self, messages: list[dict], tools: list | None = None, **params) -> dict:
            """Merge defaults + per-call params. Add "tools" only if given.
            think=True → reasoning_effort="medium"; think=False → "none"; None → omit the key."""
            # TODO
            raise NotImplementedError

        def _parse(self, data: dict) -> Response:
            """Turn the JSON into a Response:
            content, reasoning (message.reasoning or message.reasoning_content),
            tool_call (first of message.tool_calls, or None),
            metadata = {"model", "prompt_tokens", "completion_tokens", "finish_reason"}"""
            # TODO
            raise NotImplementedError

        # ---- I/O --------------------------------------------------------------
        def _post(self, body: dict):
            request = urllib.request.Request(
                f"{self.base_url}/chat/completions", data=json.dumps(body).encode(),
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"},
            )
            return urllib.request.urlopen(request)

        def generate(self, messages: list[dict], tools: list | None = None, **params) -> Response:
            with self._post(self._build_body(messages, tools, **params)) as resp:
                return self._parse(json.loads(resp.read()))

        # ---- beyond the book: streaming ----------------------------------------
        @staticmethod
        def _parse_sse_line(line: str) -> str | None:
            """One Server-Sent-Events line → the text delta, or None.
            Lines look like:  data: {"choices":[{"delta":{"content":"Hel"}}]}
            The stream ends with:  data: [DONE]   (return None). Ignore blank / non-data lines."""
            # TODO
            raise NotImplementedError

        def stream(self, messages: list[dict], **params) -> Iterator[str]:
            """Yield text chunks as they arrive (body gets "stream": True)."""
            with self._post(self._build_body(messages, stream=True, **params)) as resp:
                for raw in resp:
                    delta = self._parse_sse_line(raw.decode("utf-8").strip())
                    if delta:
                        yield delta
    '''),
    code('''
    from tiny.llm import LLM, Response

    llm_t = LLM("m", temperature=0.1)
    check("body has model+messages+defaults", lambda: llm_t._build_body([{"role": "user", "content": "x"}]) ==
          {"model": "m", "messages": [{"role": "user", "content": "x"}], "temperature": 0.1})
    check("per-call params override defaults", lambda: llm_t._build_body([], temperature=0.9)["temperature"] == 0.9)
    check("tools only when given", lambda: "tools" in llm_t._build_body([], tools=[{"x": 1}]) and "tools" not in llm_t._build_body([]))
    check("think flag → reasoning_effort", lambda: LLM("m", think=True)._build_body([])["reasoning_effort"] == "medium"
          and LLM("m", think=False)._build_body([])["reasoning_effort"] == "none"
          and "reasoning_effort" not in LLM("m")._build_body([]))

    RAW = {"model": "gemma", "choices": [{"finish_reason": "tool_calls", "message": {
        "content": "", "reasoning_content": "I should look up the weather",
        "tool_calls": [{"id": "c1", "type": "function", "function": {"name": "get_weather", "arguments": "{}"}}]}}],
        "usage": {"prompt_tokens": 20, "completion_tokens": 7}}
    check("_parse extracts reasoning + tool_call + metadata", lambda: (
        (r := llm_t._parse(RAW)).reasoning.startswith("I should") and r.tool_call["id"] == "c1"
        and r.metadata == {"model": "gemma", "prompt_tokens": 20, "completion_tokens": 7, "finish_reason": "tool_calls"}))
    check("SSE parsing", lambda: LLM._parse_sse_line('data: {"choices":[{"delta":{"content":"Hel"}}]}') == "Hel"
          and LLM._parse_sse_line("data: [DONE]") is None and LLM._parse_sse_line("") is None)
    '''),
    code('''
    def _live():
        llm = LLM(**llm_config())
        r = llm.generate([{"role": "user", "content": "Name three primary colors."}], temperature=0)
        print(r)
        print("streaming: ", end="")
        for chunk in llm.stream([{"role": "user", "content": "Count from 1 to 10."}]):
            print(chunk, end="", flush=True)

    live(_live)
    '''),
    md("""
    ## 🛠️ Exercise 2.2: the `Trajectory`

    Agents are hard to debug. A **trajectory** records each step: thought, action, observation, or a final answer.
    We'll use it for debugging (M09), evaluation (M11) and tracing (M15).
    """),
    code('''
    %%writefile tiny/trajectory.py
    from dataclasses import dataclass, field


    @dataclass
    class Step:
        thought: str = ""
        action: dict | None = None
        observation: str | None = None
        answer: str | None = None
        metadata: dict = field(default_factory=dict)


    class Trajectory:
        """runs = [{"query": str, "steps": [Step, ...]}, ...]"""

        def __init__(self):
            self.runs: list[dict] = []

        def new_run(self, query: str) -> None:
            # TODO
            raise NotImplementedError

        def add(self, response, observation: str | None = None) -> None:
            """Append a Step to the latest run. thought = response.reasoning or "".
            With an observation → it's an action step (action=response.tool_call).
            Without → it's an answer step (answer=response.content). Copy response.metadata."""
            # TODO
            raise NotImplementedError

        @property
        def steps(self) -> list[Step]:
            """All steps of all runs, flattened."""
            # TODO
            raise NotImplementedError

        def total_tokens(self) -> int:
            """Sum of prompt_tokens + completion_tokens over all steps (missing → 0)."""
            # TODO
            raise NotImplementedError
    '''),
    code('''
    from tiny.trajectory import Trajectory

    def _traj():
        t = Trajectory(); t.new_run("q")
        t.add(Response(content="", reasoning="think", tool_call={"tool": "x"}, metadata={"prompt_tokens": 5, "completion_tokens": 2}), observation="obs")
        t.add(Response(content="final", metadata={"prompt_tokens": 9, "completion_tokens": 1}))
        s = t.steps
        return (len(s) == 2 and s[0].action == {"tool": "x"} and s[0].observation == "obs"
                and s[1].answer == "final" and t.total_tokens() == 17)

    check("trajectory records action + answer steps", _traj)
    '''),
    md("## 🛠️ Exercise 2.3: give `TinyAgent` a brain"),
    code('''
    %%writefile tiny/agent.py
    from tiny.llm import LLM
    from tiny.trajectory import Trajectory


    class TinyAgent:
        def __init__(self, llm: LLM):
            self.llm = llm
            self.trajectory = Trajectory()

        def run(self, task: str) -> str:
            """Start a new trajectory run, send the task as a single user message,
            record the response in the trajectory, return response.content."""
            # TODO
            raise NotImplementedError
    '''),
    code('''
    from tiny.agent import TinyAgent

    def _agent():
        fake = ScriptedLLM(["4"])
        agent = TinyAgent(fake)
        out = agent.run("What is 2+2?")
        return out == "4" and fake.calls[0]["messages"] == [{"role": "user", "content": "What is 2+2?"}] \\
            and agent.trajectory.steps[0].answer == "4"

    check("TinyAgent calls the LLM and records the answer", _agent)
    live(lambda: print(TinyAgent(LLM(**llm_config())).run("Who wrote 'Frankenstein'? One line.")))
    '''),
] + footer(
    "M02",
    [
        "Why is it valuable that `_build_body` and `_parse` don't touch the network?",
        "An agent runs 10 steps and each step re-sends the full history. Estimate the token cost compared with a single call.",
        "When would you stream in an agent, and when is it pointless? (Hint: who reads the intermediate tokens?)",
        "What should the agent do when `finish_reason == 'length'`?",
    ],
    "`agentkit/llm.py` adds timeouts, retries with backoff (M15), a `BaseLLM` protocol so providers are swappable, and typed `Message` / `ToolCall` / `Usage` dataclasses instead of raw dicts.",
)

# =============================================================================== M03
MODULES["03_reasoning"] = header(
    "M03", "Reasoning Strategies", "Ch3 · Reasoning LLMs", 50,
    [
        "Use chain-of-thought (few-shot and zero-shot) prompting",
        "Implement **self-consistency** (sample N, majority vote)",
        "Implement **best-of-N** with a verifier",
        "Compare with **native reasoning** models (`think=True`)",
    ],
    [f"Book Ch3 · reference: [{REF}/chapter03/chapter03.ipynb]({REF}/chapter03/chapter03.ipynb)"],
    "Chain of Thought (CoT) · Reasoning vs standard models · Tree-of-Thought (intro)",
) + [
    md("""
    ## 🧠 Concepts: spending more compute at *inference time*

    - **Chain-of-Thought (CoT):** show worked examples that reason step by step. The model copies the pattern.
    - **Zero-shot CoT:** just append *"Let's think step by step."*
    - **Self-consistency:** sample N reasoning paths at temperature > 0, extract each final answer, take a **majority vote**.
    - **Best-of-N:** sample N answers and let a **verifier** (code, a rule, or another LLM) pick the best one.
    - **Native reasoning:** models trained (e.g. with RL) to think before answering. The thinking is returned separately.

    All of these trade **tokens for accuracy**. An agent's planner (M09) is the same idea applied to *actions*.
    """),
    code('''
    %%writefile tiny/reasoning.py
    import re
    from collections import Counter
    from typing import Callable

    COT_SUFFIX = "\\n\\nLet's think step by step, then give the final answer on the last line as 'ANSWER: <answer>'."


    def extract_answer(text: str) -> str | None:
        """Return what follows the LAST 'ANSWER:' (stripped), or None."""
        # TODO (hint: re.findall)
        raise NotImplementedError


    def zero_shot_cot(llm, question: str, **params) -> str | None:
        """Ask with COT_SUFFIX appended and return the extracted answer."""
        # TODO
        raise NotImplementedError


    def self_consistency(llm, question: str, n: int = 5, temperature: float = 0.8) -> str | None:
        """Sample n zero-shot-CoT answers (pass temperature) and return the most common one (ignore None)."""
        # TODO (hint: Counter.most_common)
        raise NotImplementedError


    def best_of_n(llm, question: str, verifier: Callable[[str], float], n: int = 4, temperature: float = 0.8) -> str:
        """Sample n raw answers (response.content), return the one with the highest verifier score."""
        # TODO
        raise NotImplementedError


    # ---------------------------------------------------------------- 🆕 more techniques (see the sections below)
    COD_SUFFIX = ("\\n\\nThink step by step, but keep only a minimum draft for each step, 5 words at most. "
                  "Give the final answer on the last line as 'ANSWER: <answer>'.")


    def chain_of_draft(llm, question: str, **params) -> str | None:
        """Like zero_shot_cot but with COD_SUFFIX (Chain of Draft, Xu et al. 2025)."""
        # TODO
        raise NotImplementedError


    DECOMPOSE = "Break this problem into simpler subquestions, solved in order. One per line, numbered '1. ...'. Do not answer them.\\n\\n{question}"


    def least_to_most(llm, question: str) -> str | None:
        """Least-to-most prompting (Zhou et al. 2022), all as ONE growing conversation of user/assistant messages:
        1) ask DECOMPOSE (format it with question=question); parse lines like '1. ...' into subquestions, with the '1. ' prefix removed;
        2) for each subquestion: append it as a user message, get the reply, append it as an assistant message;
        3) finally append the original question + COT_SUFFIX and return extract_answer(reply).
        LLM calls = 1 + len(subquestions) + 1."""
        # TODO
        raise NotImplementedError


    def tir_solve(llm, question: str, run_code: Callable[[str], str], max_rounds: int = 4) -> str | None:
        """Tool-integrated reasoning (ToRA, Gou et al. 2024). messages = [user: question + TIR_SUFFIX].
        Each round: reply = llm.generate(messages); append it as assistant. If it contains 'ANSWER:' → return extract_answer.
        Else if it contains a ```python block → append user message "```output\\n<run_code(code)>\\n```" and continue.
        Otherwise (or after max_rounds) return extract_answer(reply)."""
        # TODO (hint: re.search(r"```python\\s*\\n(.*?)```", text, re.DOTALL))
        raise NotImplementedError


    TIR_SUFFIX = ("\\n\\nReason step by step. When a calculation helps, write a ```python block that prints the result and stop; "
                  "you will get its output. Give the final answer on the last line as 'ANSWER: <answer>'.")


    def prm_best_of_n(llm, question: str, step_scorer: Callable[[str, list[str], str], float], n: int = 4,
                      temperature: float = 0.8) -> tuple[str, float]:
        """Best-of-N with a PROCESS reward model (Lightman et al. 2023).
        Sample n zero-shot-CoT solutions (full text). Steps = non-empty stripped lines.
        Score each step with step_scorer(question, previous_steps, step); a solution's score = MIN of its step scores
        (a chain is only as good as its weakest step; 0.0 if no steps). Return (best_solution_text, its score); ties → first."""
        # TODO
        raise NotImplementedError


    def llm_step_scorer(judge_llm) -> Callable[[str, list[str], str], float]:
        """Return a step_scorer that asks judge_llm (temperature=0): the question, the previous steps, the new step, and
        "Is the new step correct? Reply with only a probability between 0 and 1." Parse the first number in the reply,
        clamp to [0, 1]; unparseable → 0.0."""
        # TODO
        raise NotImplementedError
    '''),
    code('''
    from tiny.reasoning import extract_answer, zero_shot_cot, self_consistency, best_of_n

    check("extract_answer takes the last ANSWER", lambda: extract_answer("ANSWER: 3\\nhmm\\nANSWER:  42 ") == "42" and extract_answer("nope") is None)
    check("zero_shot_cot appends the suffix", lambda: (
        (f := ScriptedLLM(["...\\nANSWER: 7"])) and zero_shot_cot(f, "Q?") == "7"
        and f.calls[0]["messages"][0]["content"].endswith("'ANSWER: <answer>'.")))
    check("self_consistency majority vote", lambda: self_consistency(
        ScriptedLLM(["ANSWER: 5", "ANSWER: 6", "ANSWER: 5", "garbage", "ANSWER: 5"]), "Q", n=5) == "5")
    check("best_of_n uses the verifier", lambda: best_of_n(
        ScriptedLLM(["short", "a much longer answer", "mid one"]), "Q", verifier=len, n=3) == "a much longer answer")
    '''),
    md("""
    ## 🆕 More reasoning techniques

    Source: [docs/research/reasoning-techniques.md](../docs/research/reasoning-techniques.md). Implement the new functions in the `tiny/reasoning.py` cell above.

    | Technique | Idea | When |
    |---|---|---|
    | **Chain of Draft** | CoT, but each step is a ≤5-word draft. The paper reports similar accuracy with as little as 7.6% of the tokens | cost- and latency-sensitive agents |
    | **Least-to-most** | first *decompose* into easier subquestions, then solve them in order, feeding earlier answers forward | problems harder than the examples you have |
    | **Tool-integrated reasoning (TIR)** | the model interleaves reasoning with code it runs (ToRA) | maths, data: anything where LLM arithmetic is unreliable |
    | **Process reward model (PRM)** | score **every step**, not just the answer, and rank N solutions by their weakest step | best-of-N where wrong reasoning can still land on the right answer |
    | **Multimodal CoT** *(concept)* | generate a rationale from text + image first, then the answer | vision tasks (M13) |
    """),
    code('''
    from tiny.reasoning import chain_of_draft, least_to_most, tir_solve, prm_best_of_n, llm_step_scorer, COD_SUFFIX

    check("chain_of_draft uses the draft suffix", lambda: (
        (f := ScriptedLLM(["20-12=8; 8/2=4\\nANSWER: 4"])) and chain_of_draft(f, "Q?") == "4"
        and f.calls[0]["messages"][0]["content"] == "Q?" + COD_SUFFIX))

    def _l2m():
        llm = ScriptedLLM(["1. How long is one trip?\\n2. How many trips fit in 15 minutes?", "5 minutes", "3 trips", "...\\nANSWER: 3"])
        out = least_to_most(llm, "Amy climbs and slides in 5 min. How many times in 15 min?")
        msgs = llm.calls[-1]["messages"]
        return (out == "3" and len(llm.calls) == 4 and msgs[1]["content"] == "1. How long is one trip?\\n2. How many trips fit in 15 minutes?"
                and msgs[2] == {"role": "user", "content": "How long is one trip?"} and msgs[5]["content"] == "3 trips")
    check("least_to_most decomposes then solves in order", _l2m)

    def _tir():
        llm = ScriptedLLM(["Let me compute.\\n```python\\nprint(17**3)\\n```", "So the result is 4913.\\nANSWER: 4913"])
        out = tir_solve(llm, "What is 17 cubed?", run_code=lambda c: "4913" if "17**3" in c else "?")
        return out == "4913" and llm.calls[1]["messages"][-1]["content"] == "```output\\n4913\\n```"
    check("tir_solve runs code and feeds back the output", _tir)

    def _prm():
        sols = ["2+2=5\\n5-1=4\\nANSWER: 4", "2+2=4\\n4-0=4\\nANSWER: 4", "2+2=4\\nANSWER: 3"]
        bad = {"2+2=5": 0.05, "ANSWER: 3": 0.2}
        best, score = prm_best_of_n(ScriptedLLM(sols), "Q", step_scorer=lambda q, prev, step: bad.get(step, 0.9), n=3)
        return best == sols[1] and abs(score - 0.9) < 1e-9
    check("prm_best_of_n ranks by the weakest step", _prm)

    def _judge():
        j = ScriptedLLM(["0.85", "probably 1.7", "no idea"])
        sc = llm_step_scorer(j)
        vals = [sc("Q", ["a"], "b") for _ in range(3)]
        return vals == [0.85, 1.0, 0.0] and "b" in str(j.calls[0]["messages"])
    check("llm_step_scorer parses and clamps", _judge)
    '''),
    md("## 🔬 Explore: compare strategies on a tricky question (live)"),
    code('''
    from tiny.llm import LLM

    Q = "A bat and a ball cost $1.10 in total. The bat costs $1.00 more than the ball. How much does the ball cost in dollars?"

    def _explore():
        llm = LLM(**llm_config(), think=False)
        print("direct     :", llm.generate([{"role": "user", "content": Q + " Answer with just the number."}], temperature=0).content)
        print("zero-shot  :", zero_shot_cot(llm, Q, temperature=0))
        print("self-cons. :", self_consistency(llm, Q, n=5))
        r = LLM(**llm_config(), think=True).generate([{"role": "user", "content": Q}])
        print("native     :", r.content, "\\n--- thinking ---\\n", (r.reasoning or "")[:800])

    live(_explore)
    '''),
] + footer(
    "M03",
    [
        "Self-consistency vs best-of-N: when does each work better? What does each need that the other doesn't?",
        "What does native reasoning cost you (latency, tokens) and when is it worth it in an agent loop?",
        "Tree-of-Thought explores branches of reasoning. How would you build it from `best_of_n` + a loop?",
        "A PRM and an outcome verifier disagree: the answer is right but step 2 is wrong. Which should an agent trust, and why?",
        "Chain of Draft saves tokens. What do you lose for debugging and for reading the agent's reasoning trace?",
    ],
    "In `agentkit`, reasoning strategies become composable *planners* / *reasoners* (S2-M5). The `think` flag stays a first-class LLM option.",
)

# =============================================================================== M04
MODULES["04_short_term_memory"] = header(
    "M04", "Short-Term Memory", "Ch4 · Memory", 60,
    [
        "Understand why LLMs are stateless and memory is *your* job",
        "Build `Memory` (full history), `TrimmingMemory` (sliding window), `SummarizationMemory` (compression)",
        "Make `TinyAgent` conversational with a system prompt",
        "**Beyond the book:** a token-budget memory",
    ],
    [
        f"Book Ch4 · reference: [{REF}/chapter04/chapter04.ipynb]({REF}/chapter04/chapter04.ipynb), [{REF}/chapter04/chapter04_short_term_memory.ipynb]({REF}/chapter04/chapter04_short_term_memory.ipynb)",
    ],
    "Short-term memory · Within prompt · Summarization/compression · Forgetting/aging strategies",
) + [
    md("""
    ## 🧠 Concepts

    The model remembers **nothing** between calls. "Memory" means *what we choose to put into the next prompt*.

    | Strategy | Keeps | Pros | Cons |
    |---|---|---|---|
    | Full history | everything | perfect recall | cost and context grow without limit |
    | Trimming (window) | system + last N messages | cheap, predictable | forgets old facts suddenly |
    | Summarization | system + running summary | long horizons | lossy, costs an extra LLM call |
    | Token budget | as many recent messages as fit | uses the context well | needs a token estimate |

    ⚠️ When trimming in a tool-using agent, never separate an assistant `tool_calls` message from its `tool` result.
    Many APIs reject that. (You'll handle this properly in Stage 2.)
    """),
    code('''
    %%writefile tiny/memory.py
    class Memory:
        """Full conversation history in OpenAI message format."""

        def __init__(self):
            self.messages: list[dict] = []

        def add(self, role: str, content, tool_call: dict | None = None, tool_call_id: str | None = None, **kwargs) -> None:
            """Append {"role", "content"}; add "tool_calls": [tool_call] if given and
            "tool_call_id" if given (native tool results need it, see M07)."""
            # TODO
            raise NotImplementedError

        def get_messages(self) -> list[dict]:
            return self.messages


    class TrimmingMemory(Memory):
        """Keeps all system messages + the last `max_messages` non-system messages."""

        def __init__(self, max_messages: int = 4):
            super().__init__()
            self.max_messages = max_messages

        def add(self, role, content, **kwargs) -> None:
            # TODO: super().add(...), then trim
            raise NotImplementedError


    class SummarizationMemory(Memory):
        """After each assistant message, compress everything into ONE system message holding a summary."""

        PROMPT = "Update the summary with the new conversation.\\n\\nSummary: {summary}\\n\\nConversation:\\n{conversation}\\nOutput the updated summary only."

        def __init__(self, llm):
            super().__init__()
            self.llm = llm

        def add(self, role, content, **kwargs) -> None:
            # TODO: super().add; if role == "assistant": build summary (from system msg) + conversation
            #       ("role: content" lines), call self.llm.generate with PROMPT, replace messages
            #       with [{"role": "system", "content": <new summary>}]
            raise NotImplementedError


    class TokenBudgetMemory(Memory):
        """Beyond the book: keep system messages + as many of the most recent messages as fit in `max_tokens`.
        Estimate tokens as len(content) // 4 + 1 per message."""

        def __init__(self, max_tokens: int = 2000):
            super().__init__()
            self.max_tokens = max_tokens

        @staticmethod
        def estimate(message: dict) -> int:
            return len(str(message.get("content") or "")) // 4 + 1

        def get_messages(self) -> list[dict]:
            # TODO: walk the non-system messages from newest to oldest, summing estimates
            #       (start the budget with the system messages' cost)
            raise NotImplementedError
    '''),
    code('''
    from tiny.memory import Memory, TrimmingMemory, SummarizationMemory, TokenBudgetMemory

    def _mem():
        m = Memory(); m.add("user", "hi"); m.add("assistant", "", tool_call={"id": "1"}); m.add("tool", "ok", tool_call_id="1")
        return m.get_messages() == [{"role": "user", "content": "hi"},
                                    {"role": "assistant", "content": "", "tool_calls": [{"id": "1"}]},
                                    {"role": "tool", "content": "ok", "tool_call_id": "1"}]
    check("Memory stores messages, tool_calls, tool_call_id", _mem)

    def _trim():
        m = TrimmingMemory(max_messages=2); m.add("system", "S")
        for i in range(5): m.add("user", f"u{i}")
        return [x["content"] for x in m.get_messages()] == ["S", "u3", "u4"]
    check("TrimmingMemory keeps system + last N", _trim)

    def _summ():
        fake = ScriptedLLM(["User is Alex, likes tea."])
        m = SummarizationMemory(fake); m.add("user", "I'm Alex and I like tea"); m.add("assistant", "Nice to meet you!")
        return m.get_messages() == [{"role": "system", "content": "User is Alex, likes tea."}] and "Alex" in fake.calls[0]["messages"][0]["content"]
    check("SummarizationMemory compresses into a system summary", _summ)

    def _budget():
        m = TokenBudgetMemory(max_tokens=12); m.add("system", "S")       # cost 1
        for i in range(5): m.add("user", "x" * 16)                       # cost 5 each
        return [x["role"] for x in m.get_messages()] == ["system", "user", "user"]
    check("TokenBudgetMemory fits the budget", _budget)
    '''),
    md("## 🛠️ Exercise 4.2: a conversational `TinyAgent`"),
    code('''
    %%writefile tiny/agent.py
    from tiny.llm import LLM
    from tiny.memory import Memory
    from tiny.trajectory import Trajectory


    class TinyAgent:
        def __init__(self, llm: LLM, memory: Memory | None = None, system_prompt: str = "You are a helpful assistant."):
            self.llm = llm
            self.memory = memory if memory is not None else Memory()
            self.trajectory = Trajectory()
            # TODO: add the system prompt to memory

        def run(self, task: str) -> str:
            """Add the user message, generate from the FULL memory, store the assistant reply, record, return."""
            # TODO
            raise NotImplementedError
    '''),
    code('''
    from tiny.agent import TinyAgent

    def _conv():
        fake = ScriptedLLM(["Hi Sam!", "Your name is Sam."])
        a = TinyAgent(fake); a.run("My name is Sam"); a.run("What's my name?")
        sent = fake.calls[1]["messages"]
        return [m["role"] for m in sent] == ["system", "user", "assistant", "user"] and sent[1]["content"] == "My name is Sam"
    check("TinyAgent remembers previous turns", _conv)

    def _live():
        from tiny.llm import LLM
        a = TinyAgent(LLM(**llm_config()), memory=TrimmingMemory(max_messages=2))
        for q in ["My favourite number is 7.", "I live in Chennai.", "What's my favourite number?"]:
            print("👤", q, "\\n🤖", a.run(q))
    live(_live)  # with max_messages=2 the agent should FORGET the number. Try Memory() too.
    '''),
] + footer(
    "M04",
    [
        "In the live run, why did the trimming agent forget? Which strategy would you pick for a 2-hour support chat?",
        "What gets lost when summarizing? How could you protect important facts (names, IDs) from being summarized away?",
        "Why must an assistant `tool_calls` message and its `tool` reply be trimmed together?",
    ],
    "`agentkit` defines a `Memory` protocol (`add`, `messages`, `clear`) with strategies plugged in, and trimming that understands tool-call pairs.",
)

# =============================================================================== M05
MODULES["05_long_term_memory_rag"] = header(
    "M05", "Long-Term Memory & RAG", "Ch4 · Memory (long-term)", 70,
    [
        "Turn text into vectors with an embedding model",
        "Implement cosine similarity and a tiny in-memory `VectorStore`",
        "Chunk documents with overlap",
        "Build `RAGMemory`: retrieve relevant chunks and put them into the prompt",
    ],
    [f"Book Ch4 · reference: [{REF}/chapter04/chapter04_long_term_memory.ipynb]({REF}/chapter04/chapter04_long_term_memory.ipynb)"],
    "Long-term memory · Embeddings & vector search · RAG · Episodic vs semantic memory · User profile storage",
) + [
    md("""
    ## 🧠 Concepts

    - **Embedding:** a vector that captures meaning. Similar texts get nearby vectors.
    - **Cosine similarity:** `a·b / (|a||b|)`, from -1 to 1, the standard measure of "how close in meaning".
    - **Chunking:** documents are split into overlapping pieces so each embedding is focused and fits the model.
    - **RAG (Retrieval-Augmented Generation):** *retrieve* the top-k chunks for the query and *augment* the prompt with them.
    - **Semantic memory** = facts and knowledge (RAG over documents). **Episodic memory** = past experiences
      (e.g. embed past conversations or trajectories and recall similar ones).

    Production systems use a vector DB (FAISS, Chroma, pgvector…), but underneath it's this same math.
    """),
    code('''
    %%writefile tiny/rag.py
    import json
    import urllib.request

    from tiny.memory import Memory


    class EmbeddingModel:
        def __init__(self, model: str, base_url: str = "http://localhost:11434/v1"):
            self.model, self.base_url = model, base_url.rstrip("/")

        def embed(self, text: str) -> list[float]:
            """POST {base_url}/embeddings with {"model", "input"} → data[0].embedding"""
            # TODO
            raise NotImplementedError


    def cosine(a: list[float], b: list[float]) -> float:
        # TODO (pure Python, no numpy)
        raise NotImplementedError


    def chunk_text(text: str, size: int = 200, overlap: int = 50) -> list[str]:
        """Split into chunks of `size` characters where consecutive chunks share `overlap` chars
        (step = size - overlap). Stop after the first chunk that reaches the end of the text, so the last
        chunk may be shorter. Raise ValueError if overlap >= size."""
        # TODO
        raise NotImplementedError


    class VectorStore:
        def __init__(self, embedder):
            self.embedder = embedder
            self.texts: list[str] = []
            self.vectors: list[list[float]] = []

        def add(self, texts: list[str]) -> None:
            # TODO
            raise NotImplementedError

        def search(self, query: str, k: int = 3) -> list[tuple[str, float]]:
            """Top-k (text, score) pairs sorted by cosine similarity, best first."""
            # TODO
            raise NotImplementedError

        def search_mmr(self, query: str, k: int = 3, fetch_k: int = 10, lambda_: float = 0.5) -> list[str]:
            """Diverse results: take the fetch_k most similar texts, then re-rank them with mmr(). (🆕 MMR section)"""
            # TODO
            raise NotImplementedError


    def mmr(query_vec: list[float], doc_vecs: list[list[float]], k: int = 3, lambda_: float = 0.5) -> list[int]:
        """Maximal Marginal Relevance (Carbonell & Goldstein 1998). Greedily pick k indices; each step choose the doc maximising
        lambda_ * cosine(query, doc) - (1 - lambda_) * max(cosine(doc, s) for s already selected)   (that max is 0 when nothing is selected).
        Ties → lowest index. Return indices in the order picked."""
        # TODO
        raise NotImplementedError


    class RAGMemory(Memory):
        """Memory that augments every *user* message with retrieved context."""

        TEMPLATE = "Use the context to answer.\\n\\nContext:\\n{context}\\n\\nQuestion: {question}"

        def __init__(self, store: VectorStore, k: int = 3):
            super().__init__()
            self.store, self.k = store, k

        def add(self, role, content, **kwargs) -> None:
            # TODO: if role == "user": context = "\\n".join(f"- {text}" for text, _ in search(...))
            raise NotImplementedError
    '''),
    code('''
    from _support import FakeEmbedder
    from tiny.rag import cosine, chunk_text, VectorStore, RAGMemory

    check("cosine identical = 1", lambda: abs(cosine([1, 2, 3], [1, 2, 3]) - 1) < 1e-9)
    check("cosine orthogonal = 0", lambda: abs(cosine([1, 0], [0, 1])) < 1e-9)
    check("chunk_text overlaps", lambda: chunk_text("abcdefghij", size=4, overlap=2) == ["abcd", "cdef", "efgh", "ghij"])

    def _bad_overlap():
        try: chunk_text("abc", size=2, overlap=2)
        except ValueError: return True
    check("chunk_text rejects overlap >= size", _bad_overlap)

    def _store():
        s = VectorStore(FakeEmbedder()); s.add(["zzzz zzz", "apple banana", "aaa bbb"])
        res = s.search("banana apple", k=2)
        return res[0][0] == "apple banana" and len(res) == 2 and res[0][1] >= res[1][1]
    check("VectorStore ranks by similarity", _store)

    def _rag():
        s = VectorStore(FakeEmbedder()); s.add(["The office wifi password is in the red binder."])
        m = RAGMemory(s, k=1); m.add("user", "where is the wifi password?"); m.add("assistant", "x")
        return "red binder" in m.get_messages()[0]["content"] and m.get_messages()[1]["content"] == "x"
    check("RAGMemory augments only user messages", _rag)
    '''),
    md("""
    ### 🆕 Diverse retrieval: Maximal Marginal Relevance (MMR)

    Top-k by similarity often returns **near-duplicates** (the same paragraph from three versions of a doc), which wastes the context window.
    **MMR** picks each next result by trading *relevance to the query* against *similarity to what's already picked*:

    `score(d) = λ · sim(q, d) − (1 − λ) · max_{s ∈ selected} sim(d, s)`

    λ = 1 is plain top-k; a lower λ gives more diversity. Most vector stores offer it as a search option. Source: [docs/research/retrieval-mmr.md](../docs/research/retrieval-mmr.md).
    Implement `mmr()` and `VectorStore.search_mmr()` in the `tiny/rag.py` cell above, re-run it, then run these checks.
    """),
    code('''
    from tiny.rag import mmr

    Q = [1.0, 0.0]
    DOCS_V = [[1.0, 0.0], [0.99, 0.14], [0.7, 0.7]]     # doc 1 is a near-duplicate of doc 0
    check("mmr with lambda=1 is plain top-k", lambda: mmr(Q, DOCS_V, k=2, lambda_=1.0) == [0, 1])
    check("mmr prefers diversity at low lambda", lambda: mmr(Q, DOCS_V, k=2, lambda_=0.3) == [0, 2])
    check("mmr never repeats and stops at len(docs)", lambda: sorted(mmr(Q, DOCS_V, k=10)) == [0, 1, 2])

    def _search_mmr():
        s = VectorStore(FakeEmbedder()); s.add(["apple banana", "apple banana!", "cherry apple", "zzzz"])
        top, div = [t for t, _ in s.search("apple banana", k=2)], s.search_mmr("apple banana", k=2, fetch_k=3, lambda_=0.3)
        return top == ["apple banana", "apple banana!"] and div == ["apple banana", "cherry apple"]
    check("search_mmr skips the near-duplicate", _search_mmr)
    '''),
    code('''
    from _support import embed_config
    from tiny.rag import EmbeddingModel
    from tiny.agent import TinyAgent
    from tiny.llm import LLM

    DOCS = [
        "Our team stand-up is at 9:30 every weekday in room Orion.",
        "Expense reports must be filed within 30 days using the FinTrack portal.",
        "The on-call rotation changes every Monday at 10:00.",
        "Production deploys are frozen from Dec 20 to Jan 3.",
    ]

    def _live():
        store = VectorStore(EmbeddingModel(**embed_config())); store.add(DOCS)
        print(store.search("when can I deploy?", k=2))
        agent = TinyAgent(LLM(**llm_config()), memory=RAGMemory(store, k=2))
        print(agent.run("Can I ship to production on December 24th?"))

    live(_live)
    '''),
] + footer(
    "M05",
    [
        "Why does chunk size matter? What breaks with chunks that are too small, and too large?",
        "`RAGMemory` stores the *augmented* user message in history. What's the downside over many turns? How would you fix it?",
        "Design an *episodic* memory for an agent: what would you store, when would you retrieve it?",
        "When would MMR *hurt* answer quality? How would you choose λ for a docs Q&A agent?",
    ],
    "`agentkit` separates `Embedder`, `VectorStore` (protocol, swappable backends) and `Retriever`. RAG becomes either a memory strategy **or** a `search_docs` tool the agent decides to call. You'll compare both in S3-01.",
)


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if not a.startswith("--")] or list(MODULES)
    for name in names:
        write_notebook(name, MODULES[name])
