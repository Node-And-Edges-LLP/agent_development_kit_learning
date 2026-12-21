"""Original Stage 1 modules (generated 2026-12-17). Edit here, then regenerate one notebook:

    uv run python scripts/curriculum/modules/core_m00_m05.py 03_reasoning [--force]

`--force` overwrites the notebook: only do that if the learner hasn't started it (it holds their solutions).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nbtools import REF, code, footer, header, hints, md, takeaways, task_card, write_notebook  # noqa: E402

MODULES = {}

# =============================================================================== M00
MODULES["00_setup_first_llm_call"] = header(
    "M00", "Setup & Your First Raw LLM Call", "Ch2 · Inference engines", 60,
    [
        "Run an LLM locally (Ollama / LM Studio / llama.cpp) or point to a cloud endpoint",
        "Call the OpenAI-compatible `/chat/completions` API with **nothing but the standard library**",
        "Read a raw response: `choices`, `message`, `finish_reason`, `usage`",
        "Get a feel for how `temperature` and `max_tokens` change the output",
    ],
    [
        "[docs/guides/llm-setup.md](../docs/guides/llm-setup.md): install a backend and pull a model",
        f"Book Ch2 §2 *Inference Engines* (Ollama, LM Studio, llama.cpp, cloud) · reference: [{REF}/chapter02/chapter02.ipynb]({REF}/chapter02/chapter02.ipynb)",
        "Ollama's [OpenAI compatibility](https://docs.ollama.com/api/openai-compatibility) page: which request fields it supports (checked 2026-12-21)",
    ],
    "Prerequisites · REST API knowledge · Open vs closed weight models",
) + [
    md("""
    ## 🧠 Concept: an LLM is just an HTTP endpoint

    ### Why this matters
    Every agent you'll build in this course, and every framework you'll meet (LangChain, Pydantic AI, the OpenAI Agents SDK…),
    comes down to **one HTTP call made over and over**. Frameworks hide that call. We start by making it by hand,
    so later nothing feels like magic, and you can debug any agent by looking at what actually went over the wire.

    ### An analogy
    Think of ordering at a counter with a paper form. You fill in **which dish** (`model`) and **what you want to say** (`messages`),
    and maybe some preferences (`temperature`, `max_tokens`). The kitchen sends back a **tray** (`choices`) with your food (`message.content`),
    a note saying **why it stopped** (`finish_reason`: "finished" or "ran out of space"), and a **receipt** (`usage`: how many tokens you used).

    ### What happens when you "talk to a model"
    ```
     your Python code                    inference server (Ollama / LM Studio / cloud)
    ┌────────────────┐   HTTP POST       ┌──────────────────────────────────────────┐
    │ build request  │ ───────────────►  │ /v1/chat/completions                     │
    │ (JSON body)    │                   │   → turns messages into tokens           │
    │                │   JSON response   │   → runs the model, token by token       │
    │ parse response │ ◄───────────────  │   → returns text + finish_reason + usage │
    └────────────────┘                   └──────────────────────────────────────────┘
    ```
    Nearly every engine (Ollama, LM Studio, llama.cpp, vLLM, OpenRouter, OpenAI, Gemini's compatibility endpoint…) speaks this
    same **OpenAI-compatible** format, so code written against it works with all of them. Only `base_url`, `model` and `api_key` change.

    ### Worked example: one real round trip
    **Request** (what you send):
    ```
    POST http://localhost:11434/v1/chat/completions
    Content-Type: application/json
    Authorization: Bearer no_key

    {
      "model": "gemma4:e4b",
      "messages": [
        {"role": "system", "content": "You are concise."},
        {"role": "user",   "content": "What is the capital of France?"}
      ],
      "temperature": 0
    }
    ```
    **Response** (what comes back, trimmed):
    ```
    {
      "model": "gemma4:e4b",
      "choices": [
        {"index": 0,
         "message": {"role": "assistant", "content": "Paris."},
         "finish_reason": "stop"}
      ],
      "usage": {"prompt_tokens": 24, "completion_tokens": 3, "total_tokens": 27}
    }
    ```
    Reading it field by field:

    | Field | Meaning |
    |---|---|
    | `messages` | the whole conversation so far. **Roles:** `system` sets behaviour, `user` is the human, `assistant` is the model's earlier replies |
    | `choices[0].message.content` | the generated text. There's usually exactly one choice |
    | `finish_reason` | **why** generation stopped (table below) |
    | `usage` | token counts. Cloud providers bill per token, and input and output usually cost different amounts |

    | `finish_reason` | Means | What an agent should do |
    |---|---|---|
    | `stop` | the model finished naturally (or hit a `stop` string) | use the answer |
    | `length` | it hit `max_tokens` **mid-answer** | the answer is cut off: raise the limit or ask it to continue |
    | `tool_calls` | it wants to call a tool instead of answering (M07) | run the tool and send back the result |
    | `content_filter` | the provider blocked the output | handle it as an error |

    ### Common misconceptions
    - **"The model remembers my last call."** No. Each call is independent (*stateless*). To have a conversation, you resend the whole history every time. That's why memory (M04) is *your* job.
    - **"`max_tokens` limits my prompt."** No. It limits only the **output**. OpenAI now prefers the name `max_completion_tokens`; Ollama accepts both.
    - **"`temperature=0` always gives identical answers."** It is *greedy*, so it's mostly repeatable, but not guaranteed across servers, hardware or batching.
    - **"I need an API key for a local model."** Ollama ignores it, but OpenAI-style clients expect the header, so we send a placeholder.

    > 📚 Sources: OpenAI-compatible request fields from [Ollama's docs](https://docs.ollama.com/api/openai-compatibility) and the
    > [OpenAI Chat Completions reference](https://developers.openai.com/api/reference/python/resources/chat/subresources/completions/methods/create), checked 2026-12-21.
    """),
    md("### ⚙️ Your configuration\nThis reads the repo-root `.env` file (copy it from `.env.example`). It shows which server and model the live cells will use."),
    code("""
    cfg = llm_config()
    cfg  # edit the repo-root .env if this isn't what you want
    """),
    md("""
    ### 🧪 Try it first: the two stdlib tools you'll use
    Run this cell and read the output. It builds a request **without sending it**, so no server is needed.
    Notice two things: the body must be **bytes**, and `urllib` stores header names with only the first letter capitalised.
    """),
    code('''
    import json
    import urllib.request

    body = json.dumps({"hello": "world", "n": 1})           # dict → JSON text (str)
    print(type(body), body)
    data = body.encode("utf-8")                              # str → bytes (what goes over the wire)
    print(type(data), data)

    demo = urllib.request.Request("http://example.test/api", data=data,
                                  headers={"Content-Type": "application/json", "X-Demo": "yes"}, method="POST")
    print(demo.full_url, demo.get_method())
    print(demo.header_items())                               # note: 'Content-type', 'X-demo'
    print(demo.get_header("Content-type"), "|", demo.get_header("Content-Type"))   # second one is None!
    print(json.loads(demo.data))                             # bytes → dict again
    '''),
    task_card(
        "0.1", "build the request (pure function, no network)",
        "Turn a config dict plus a list of messages into a ready-to-send `urllib.request.Request`.",
        [("cfg={'model':'m','base_url':'http://x/v1','api_key':'k'}, messages=[user 'hi'], temperature=0",
          "POST to http://x/v1/chat/completions, body {'model':'m','messages':[...],'temperature':0}, header Authorization: Bearer k")],
        [
            "Build the body dict: the model name, the messages, then any extra keyword arguments (`**params`) such as `temperature`.",
            "Convert the dict to JSON text, then to bytes.",
            "Build the URL by adding `/chat/completions` to `base_url`.",
            "Create the Request with the bytes as `data`, the two headers, and the method POST.",
            "Return it. Don't send anything: sending happens in exercise 0.3.",
        ],
        [
            "extra parameters (`temperature=0`) must end up **inside the body**, at the top level",
            "the URL must not get a double slash (`base_url` has no trailing `/` here)",
            "the `Authorization` header value is exactly `Bearer <api_key>`",
        ],
        ["request is built correctly"],
        concepts="`json.dumps`, `str.encode`, `urllib.request.Request(url, data=..., headers=..., method=...)`, dict unpacking `{**a, **b}`",
    ),
    code('''
    def build_chat_request(cfg: dict, messages: list[dict], **params) -> urllib.request.Request:
        """Return a POST Request to {base_url}/chat/completions.

        Body: {"model": cfg["model"], "messages": messages, **params}
        Headers: Content-Type: application/json, Authorization: Bearer <api_key>
        """
        # TODO: json-encode the body to bytes and build a urllib.request.Request
        raise NotImplementedError
    '''),
    hints(
        """
        A request has four parts: **where** (the URL), **how** (the method, POST), **metadata** (the headers) and **payload** (the body).
        This function only *assembles* those four parts; it never talks to the network. `**params` collects any extra keyword arguments
        (like `temperature=0`) into a dict, and they belong in the body next to `model` and `messages`.
        """,
        """
        - Merge dicts with `{"model": ..., "messages": ..., **params}`.
        - `json.dumps(body).encode("utf-8")` gives you bytes.
        - `urllib.request.Request(url, data=..., headers={...}, method="POST")` builds the request.
        - The URL is an f-string: `f"{cfg['base_url']}/chat/completions"`.
        """,
        """
        ```
        function build_chat_request(cfg, messages, params):
            body    ← dict with model = cfg.model, messages = messages, plus every key in params
            payload ← body converted to JSON, then to UTF-8 bytes
            url     ← cfg.base_url + "/chat/completions"
            headers ← { Content-Type: application/json,  Authorization: "Bearer " + cfg.api_key }
            return a POST request to url, carrying payload and headers
        ```
        """,
    ),
    code('''
    def _req_ok():
        req = build_chat_request({"model": "m", "base_url": "http://x/v1", "api_key": "k"},
                                 [{"role": "user", "content": "hi"}], temperature=0)
        return (expect(req.full_url, "http://x/v1/chat/completions", "URL")
                and expect(req.get_method(), "POST", "HTTP method")
                and expect(json.loads(req.data), {"model": "m", "messages": [{"role": "user", "content": "hi"}], "temperature": 0}, "JSON body")
                and expect(req.get_header("Authorization"), "Bearer k", "Authorization header"))

    check("request is built correctly", _req_ok,
          hint="Look at which part the message names (URL / method / body / header) and compare it with the task card.")
    '''),
    md("""
    ### 🧪 Try it first: walking a nested response
    A chat completion is a dict that holds a list that holds a dict. Run this and see how each `[...]` goes one level deeper.
    """),
    code('''
    SAMPLE = {
        "model": "gemma4:e4b",
        "choices": [{"index": 0, "finish_reason": "stop",
                     "message": {"role": "assistant", "content": "Paris."}}],
        "usage": {"prompt_tokens": 12, "completion_tokens": 3, "total_tokens": 15},
    }
    print(SAMPLE["choices"])          # a list with one item
    print(SAMPLE["choices"][0])       # that item: a dict
    print(SAMPLE["usage"]["prompt_tokens"])
    '''),
    task_card(
        "0.2", "parse the response (pure function)",
        "Pull the three things an agent cares about out of a chat-completion dict.",
        [("SAMPLE (above)", "('Paris.', 'stop', 15)")],
        [
            "Take the first choice.",
            "From it, read the message's content and the finish reason.",
            "From the top-level `usage`, read the total token count.",
            "Return the three values as a tuple, in that order.",
        ],
        ["the order of the tuple matters: `(content, finish_reason, total_tokens)`"],
        ["extract() reads content / finish_reason / tokens"],
        concepts="dict/list indexing, tuples",
    ),
    code('''
    def extract(data: dict) -> tuple[str, str, int]:
        """Return (content, finish_reason, total_tokens) from a chat completion."""
        # TODO
        raise NotImplementedError
    '''),
    hints(
        """
        Look at where each value lives. `content` and `finish_reason` are inside `choices[0]`, but `usage` is at the **top level**,
        not inside the choice. Many first attempts look for `usage` in the wrong place.
        """,
        """
        Use chained indexing, e.g. `data["choices"][0]["message"]["content"]`. Return a tuple with `return a, b, c`.
        """,
        """
        ```
        function extract(data):
            choice ← first element of data.choices
            return ( choice.message.content,  choice.finish_reason,  data.usage.total_tokens )
        ```
        """,
    ),
    code('''
    check("extract() reads content / finish_reason / tokens", lambda: expect(extract(SAMPLE), ("Paris.", "stop", 15), "extract(SAMPLE)"),
          hint="usage is at the top level of the response, not inside choices[0].")
    '''),
    task_card(
        "0.3", "put them together and call your model",
        "Send the request from 0.1 over the network and return the decoded JSON.",
        [("cfg, [user 'In one sentence: what is an AI agent?']", "a dict like SAMPLE, with your model's real answer")],
        [
            "Build the request with your `build_chat_request` (pass `**params` through).",
            "Open it with `urllib.request.urlopen`, adding a generous timeout (local models can be slow the first time while they load).",
            "Read the response body (bytes) and decode the JSON into a dict.",
            "Return the dict.",
        ],
        [
            "no offline check here: it's verified by the live call below (skipped automatically if no server is running)",
            "if the server is down you'll see `URLError`; if the model name is wrong, `HTTPError 404`",
        ],
        ["live chat call works"],
        concepts="`urllib.request.urlopen(req, timeout=...)`, `json.load` / `json.loads`, `with` blocks",
    ),
    code('''
    def chat(cfg: dict, messages: list[dict], **params) -> dict:
        """Send the request and return the decoded JSON response."""
        # TODO: urllib.request.urlopen(build_chat_request(...)) then json.loads(...)
        raise NotImplementedError
    '''),
    hints(
        """
        This is the only function in the module that does I/O. Keep it **thin**: all the logic already lives in the two pure functions.
        That split ("pure build, pure parse, thin I/O") is what lets you test without a network, and agentkit keeps it.
        """,
        """
        `with urllib.request.urlopen(req, timeout=120) as resp:` gives you a file-like response. `json.load(resp)` reads and decodes it in one go
        (or `json.loads(resp.read())`).
        """,
        """
        ```
        function chat(cfg, messages, params):
            request ← build_chat_request(cfg, messages, params)
            open request over the network (timeout ~120 s) as response
            return JSON decoded from response
        ```
        """,
    ),
    code('''
    def _live():
        data = chat(cfg, [{"role": "user", "content": "In one sentence: what is an AI agent?"}])
        print(json.dumps(data, indent=2)[:1500])
        check("live chat call works", lambda: extract(data)[0],
              hint="An empty content usually means the model returned only reasoning or a tool call. Print `data` and look.")

    live(_live)
    '''),
    md("""
    ## 🔬 Explore: generation controls

    Run each experiment and **write down what you observe** in your journal. What to look for:

    1. `temperature=0` three times, then `temperature=1.5` three times, with the same prompt.
       *Look for:* are the three `0` answers identical? How different are the `1.5` ones? Temperature scales how "adventurous" the
       choice of each next token is (M02b shows the maths).
    2. `max_tokens=5`. *Look for:* the `finish_reason`. It should be `length`. What would an agent do with a cut-off answer?
    3. Add `stop=["."]`. *Look for:* the answer ends **before** the first full stop, which is removed. Stop strings are a cheap way to end generation early.
    """),
    code('''
    def _explore():
        prompt = [{"role": "user", "content": "Invent a name for a coffee shop run by robots."}]
        for t in (0, 0, 0, 1.5, 1.5, 1.5):
            print(t, "→", extract(chat(cfg, prompt, temperature=t))[0])
        print("max_tokens=5:", extract(chat(cfg, prompt, max_tokens=5)))
        print("stop=['.']  :", extract(chat(cfg, prompt, stop=["."])))

    live(_explore)
    '''),
    takeaways(
        [
            "An LLM call is a plain HTTP POST: JSON in, JSON out. Frameworks only wrap it.",
            "The **OpenAI-compatible** format lets the same code talk to Ollama, LM Studio, vLLM or cloud providers. Only `base_url`, `model` and `api_key` change.",
            "Models are **stateless**: the full conversation travels in `messages` on every call.",
            "`finish_reason` tells you whether you have a complete answer (`stop`), a cut-off one (`length`) or a tool request (`tool_calls`).",
            "Keep the logic in **pure functions** (build, parse) and the I/O thin, so you can test without a network.",
        ],
        {
            "Inference engine / server": "the program that loads model weights and serves the HTTP API (Ollama, LM Studio, llama.cpp, vLLM)",
            "OpenAI-compatible API": "the de facto standard request and response format for `/chat/completions`",
            "Token": "the unit of text a model reads and writes (roughly ¾ of an English word); you're billed per token",
            "Role": "`system` (instructions), `user` (human), `assistant` (model), and later `tool` (tool results)",
            "finish_reason": "why generation stopped: `stop`, `length`, `tool_calls`, `content_filter`",
            "Stateless": "the server keeps no memory between calls",
        },
        [
            "Explain what travels over the wire when you call an LLM",
            "Build and parse a chat-completion request with only the standard library",
            "Tell a complete answer from a truncated one",
            "Point the same code at a different provider by changing the config",
        ],
    ),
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
    "M01", "Anatomy of an Agent", "Ch1 · Introduction to AI Agents", 50,
    [
        "Explain the agent loop: **perceive → reason → act → observe**, repeated until done",
        "Tell the difference between an LLM, a workflow and an agent",
        "Create the `tiny/` prototype package and the first `TinyAgent` skeleton",
        "Build a toy agent *without any LLM* to feel the loop mechanics",
    ],
    [
        f"Book Ch1 §1 *Building an Agent from Scratch* and §2 *The TinyAgent* · reference: [{REF}/chapter01/chapter01.ipynb]({REF}/chapter01/chapter01.ipynb)",
        "roadmap.sh PDF → *AI Agents 101* box (what agents and tools are, the agent loop)",
    ],
    "What are AI agents? · What are tools? · Agent loop",
) + [
    md("""
    ## 🧠 Concept: what makes something an *agent*?

    ### Why this matters
    "Agent" is used loosely. Some people use it for any chatbot, others only for fully autonomous systems. If you can't say
    precisely what an agent is, you can't decide when you *need* one, and agents are slower, costlier and harder to test than
    plain code. This module gives you a sharp definition and the loop that every later module builds on.

    ### The definition we'll use
    An **agent** is a system where a model **decides what to do next** and **when it's done**, and can **act on the world** through tools.
    Everything else (memory, planning, multiple agents) makes that loop work better.

    | | Decides **what** to do | Decides **when it's done** | Acts on the world |
    |---|---|---|---|
    | Plain LLM call | ❌ (you ask, it answers) | ❌ | ❌ |
    | Workflow / chain | ❌ (your code fixes the steps) | ❌ | ✅ |
    | **Agent** | ✅ (the model picks the next action) | ✅ | ✅ (via tools) |

    **Same task, three ways:** *"Find a free slot and book a meeting with Priya."*
    - **LLM call:** it writes a nice email suggesting times. Nothing gets booked.
    - **Workflow:** your code always calls `get_calendar()`, then `find_slot()`, then `book()`. That's reliable, but it breaks if Priya's calendar is private or the slot vanishes.
    - **Agent:** the model sees the calendar, notices Priya is away, decides to check her colleague's availability, books, and confirms. It adapts, but it can also wander, loop or make mistakes.

    ### The loop
    ```
            ┌──────────────────────────────────────────────┐
            ▼                                              │
      ┌───────────┐    ┌───────────┐    ┌───────────┐    ┌─┴─────────┐
      │ PERCEIVE  │ ─► │  REASON   │ ─► │    ACT    │ ─► │  OBSERVE  │
      │ task +    │    │ decide the│    │ call a    │    │ the tool's│
      │ what I see│    │ next step │    │ tool      │    │ result    │
      └───────────┘    └─────┬─────┘    └───────────┘    └───────────┘
                             │ "done" (or max steps reached)
                             ▼
                       final answer
    ```
    The book grows a `TinyAgent` by adding one capability per chapter:
    ```
    TinyAgent ──► llm      (M02)  the "brain" that reasons
              ├─► memory   (M04)  remembers the conversation and knowledge
              ├─► tools    (M06)  the "hands" that act
              └─► planner  (M09)  structures the loop: THOUGHT → ACTION → OBSERVATION
    ```

    ### Worked example: a thermostat "agent" (no LLM yet)
    Goal: bring a room from 18° to 21°. The "brain" is a simple rule. Watch the loop turn:

    | Step | Perceive (temp) | Reason (decide) | Act (tool) | Observe (new temp) |
    |---|---|---|---|---|
    | 1 | 18 | below target → `heat` | `heat()` | 19 |
    | 2 | 19 | below target → `heat` | `heat()` | 20 |
    | 3 | 20 | below target → `heat` | `heat()` | 21 |
    | 4 | 21 | at target → `done` | *(nothing)* | n/a |

    Actions taken: `["heat", "heat", "heat", "done"]`. Swap the rule for an LLM and give it real tools, and the *structure* stays exactly the same.
    That's the whole idea of this course: the loop is simple, and the hard parts are the brain, the tools, the memory and knowing when to stop.

    ### Common misconceptions
    - **"An agent is a smarter model."** No. It's a *system design*: the same model is a chatbot in one program and an agent in another.
    - **"More autonomy is always better."** No. Use the least autonomy that solves the problem: a workflow when the steps are known, an agent when they aren't.
    - **"The loop ends when the model is confident."** Only if you make it. Every real agent also needs a hard stop (`max_steps`, a time or cost budget), or a confused model can loop forever and burn tokens.
    """),
    task_card(
        "1.1", "create the `tiny` package and the agent skeleton",
        "Create the package that every later notebook imports from, with a `TinyAgent` whose methods return placeholder strings.",
        [("TinyAgent().run('What is 2 + 2?')", "'Received: What is 2 + 2?'"),
         ("TinyAgent()._execute_action('x')", "'Executed action: x'")],
        [
            "Run the `tiny/__init__.py` cell as it is. It creates the package file, and there's nothing to fill in.",
            "In `tiny/agent.py`, make `run` hand the task to `_step` and return what `_step` returns.",
            "Make `_step` return the text `Received: ` followed by the task.",
            "Make `_execute_action` return `Executed action: ` followed by the action.",
            "**Run the cell.** `%%writefile` saves it to `tiny/agent.py`; the check cell then imports it from there.",
        ],
        ["the strings must match **exactly**, including the space after the colon"],
        ["TinyAgent.run echoes the task", "_execute_action placeholder"],
        concepts="classes and methods, f-strings, `%%writefile` (saves a cell to a file)",
    ),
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
    hints(
        """
        Why split `run` and `_step` when both are one line today? Because `run` will become the **loop** (M09) and `_step` one turn of it.
        Building the shape now means later modules only fill it in. The leading underscore means "internal: callers use `run`".
        """,
        """
        Each method body is one `return` statement. Inside a method, call another method with `self._step(task)`.
        Use f-strings: `f"Received: {task}"`.
        """,
        """
        ```
        run(task):              return _step(task)
        _step(task):            return "Received: " + task
        _execute_action(a):     return "Executed action: " + a
        ```
        Remember to **re-run the `%%writefile` cell** after editing it. The check imports the saved file, not the cell.
        """,
    ),
    code('''
    from tiny.agent import TinyAgent

    check("TinyAgent.run echoes the task", lambda: expect(TinyAgent().run("What is 2 + 2?"), "Received: What is 2 + 2?", "TinyAgent().run(...)"),
          hint="Did you re-run the %%writefile cell after editing? With autoreload on, the check then sees your new file.")
    check("_execute_action placeholder", lambda: expect(TinyAgent()._execute_action("x"), "Executed action: x", "_execute_action('x')"))
    '''),
    md("""
    ## 🛠️ Exercise 1.2: an agent with no LLM (feel the loop)

    A thermostat "agent" must bring a room to a **target temperature**. Each loop iteration:

    1. **Perceive**: read the current temperature (the *observation*)
    2. **Reason**: decide an action: `"heat"` (+1°), `"cool"` (−1°) or `"done"`
    3. **Act**: call the tool, which changes the world
    4. **Observe**: the new temperature becomes the next perception

    The tools are given. They change a shared `state` dict, which stands in for "the world".
    """),
    md("""
    ### 🧪 Try it first: tools that change shared state
    Run this. A function that receives a dict can change it, and the caller sees the change. That's how our tools act on the "world".
    """),
    code('''
    def heat(state): state["temp"] += 1; return state["temp"]
    def cool(state): state["temp"] -= 1; return state["temp"]
    TOOLS = {"heat": heat, "cool": cool}

    world = {"temp": 18}
    TOOLS["heat"](world)          # look up a tool by name, then call it
    print(world)                  # {'temp': 19}: the tool changed the world
    '''),
    task_card(
        "1.2a", "the brain: `decide`",
        "Given the current temperature and the target, pick the next action.",
        [("decide(18, 21)", "'heat'"), ("decide(23, 21)", "'cool'"), ("decide(21, 21)", "'done'")],
        [
            "If the observation is below the target, the room needs warming.",
            "If it's above, it needs cooling.",
            "Otherwise it's exactly right, so you're done.",
        ],
        ["the equal case must return `done` (otherwise the agent never stops)"],
        ["thermostat heats up", "thermostat cools down"],
        concepts="`if` / `elif` / `else`, comparisons",
    ),
    task_card(
        "1.2b", "the loop: `thermostat_agent`",
        "Run perceive → decide → act until `done`, with a hard limit on the number of steps.",
        [("thermostat_agent(18, 21)", "['heat', 'heat', 'heat', 'done']"),
         ("thermostat_agent(23, 21)", "['cool', 'cool', 'done']"),
         ("thermostat_agent(0, 1000, max_steps=5)", "a list of exactly 5 actions")],
        [
            "Repeat at most `max_steps` times.",
            "Each time: read the temperature from `state` (perceive), ask `decide` (reason), and append the action to `actions`.",
            "If the action is `done`, return the actions straight away.",
            "Otherwise call the tool with that name on `state` (act). The next iteration then sees the new temperature (observe).",
            "If the loop runs out of steps, return the actions collected so far.",
        ],
        [
            "`done` is **recorded** in the list before you return",
            "when the step limit is hit, the list has exactly `max_steps` items (no `done` at the end)",
        ],
        ["thermostat heats up", "thermostat cools down", "thermostat respects max_steps"],
        concepts="`for _ in range(n)`, list `append`, dict lookup `TOOLS[name](state)`",
    ),
    code('''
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
    hints(
        """
        Map each line you write to a box in the loop diagram: reading `state["temp"]` is **perceive**, `decide` is **reason**,
        calling the tool is **act**, and the next iteration reading the changed state is **observe**.
        The step limit is a *safety net*: the loop should normally end because `decide` says `done`, not because steps ran out.
        """,
        """
        - A `for _ in range(max_steps):` loop gives you the limit for free; no counter variable is needed.
        - `return actions` inside the loop exits early when done; a `return actions` after the loop handles running out of steps.
        - Call a tool by name with `TOOLS[action](state)`.
        """,
        """
        ```
        decide(obs, target):
            if obs < target: return "heat"
            if obs > target: return "cool"
            return "done"

        thermostat_agent(start, target, max_steps):
            state ← {temp: start};  actions ← []
            repeat max_steps times:
                action ← decide(state.temp, target)
                add action to actions
                if action is "done": return actions
                call TOOLS[action] with state
            return actions
        ```
        """,
    ),
    code('''
    check("thermostat heats up", lambda: expect(thermostat_agent(18, 21), ["heat", "heat", "heat", "done"], "thermostat_agent(18, 21)"),
          hint="Is 'done' appended to the list before you return?")
    check("thermostat cools down", lambda: expect(thermostat_agent(23, 21), ["cool", "cool", "done"], "thermostat_agent(23, 21)"))
    check("thermostat respects max_steps", lambda: expect(len(thermostat_agent(0, 1000, max_steps=5)), 5, "number of actions with max_steps=5"),
          hint="The loop must stop after max_steps iterations even if decide never says 'done'.")
    '''),
    md("""
    ### 🚀 Stretch (optional, no checks)
    - Make the brain smarter: allow `"heat2"` (+2°) when the room is more than 3° away. Does the agent finish in fewer steps?
    - Add a noisy world: each tool call sometimes changes the temperature by 0 instead of 1. Does the loop still finish? This is why agents *observe* instead of assuming their actions worked.
    """),
    takeaways(
        [
            "An **agent** decides *what* to do and *when it's done*, and acts through tools. A workflow follows fixed steps; a plain LLM call only answers.",
            "Every agent is the same loop: **perceive → reason → act → observe**, until done.",
            "Swapping a hand-written rule for an LLM changes the *brain*, not the loop.",
            "Always have a hard stop (`max_steps`), because a model can loop forever.",
            "`tiny/` is the package you'll grow, one capability per module.",
        ],
        {
            "Agent": "a system where a model chooses actions in a loop and decides when to stop",
            "Workflow": "a fixed sequence of steps written in code; it may use LLMs, but they don't choose the steps",
            "Tool": "a function the agent can call to act on the world or fetch information",
            "Observation": "what the agent sees after acting (a tool's result or the new state)",
            "Stopping mechanism": "the rule that ends the loop: the model says done, or a step, time or cost limit is hit",
        },
        [
            "Say whether a system is an LLM call, a workflow or an agent, and why",
            "Point to perceive, reason, act and observe in a piece of code",
            "Explain why every agent needs a hard stop",
            "Create and import modules in the `tiny/` package",
        ],
    ),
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
    "M02", "The Brain: an LLM Wrapper", "Ch2 · Large Language Models", 90,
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
        "Ollama's [OpenAI compatibility](https://docs.ollama.com/api/openai-compatibility) page (`reasoning_effort`, `max_completion_tokens`, streaming) and OpenAI's [reasoning guide](https://developers.openai.com/api/docs/guides/reasoning) (checked 2026-12-21)",
    ],
    "Model mechanics · Generation controls · Streaming · Reasoning vs standard models",
) + [
    md("""
    ## 🧠 Concept: one wrapper between your agent and every provider

    ### Why this matters
    In M00 you made one raw call. An agent makes **dozens**, from many places in its code: the loop, the planner, the memory summarizer,
    the evaluator. If each of those builds JSON and digs through `choices[0]["message"]` itself, every provider quirk
    (a renamed field, a reasoning model, a streaming flag) has to be fixed in ten places. So we put **one class** in between:
    the rest of the agent only ever sees a small, provider-neutral `Response`.

    ### An analogy
    The `LLM` class is a **travel plug adapter**. Your appliances (the agent's loop, memory, planner) have one kind of plug: `Response`.
    The wall sockets differ from country to country (Ollama, vLLM, OpenAI, OpenRouter…). The adapter handles the differences once,
    so you never rewire the appliances.

    ### Inside the `LLM` class
    ```
                 messages, tools, **params
                            │
                            ▼
                ┌───────────────────────┐   pure: no network, easy to test
                │ _build_body           │   defaults + per-call params (+ tools, + reasoning_effort)
                └───────────┬───────────┘
                            ▼ dict
                ┌───────────────────────┐   I/O: the only part that talks to the server (given to you)
                │ _post                 │   POST {base_url}/chat/completions
                └───────────┬───────────┘
              stream=False  │  stream=True
                ┌───────────┴────────────┐
                ▼                        ▼
      ┌──────────────────┐     ┌────────────────────┐
      │ _parse (pure)    │     │ _parse_sse_line    │  one "data: {...}" line at a time
      │ JSON → Response  │     │ (pure) → text delta│
      └────────┬─────────┘     └─────────┬──────────┘
               ▼                         ▼
     Response(content, reasoning,    "Hel", "lo", "!" … yielded as they arrive
              tool_call, metadata)
    ```

    ### Generation controls (all optional body fields)

    | Param | Effect |
    |---|---|
    | `temperature` | randomness. 0 ≈ deterministic, >1 creative/chaotic |
    | `top_p` | sample only from the smallest token set whose probability adds up to `p` |
    | `max_tokens` / `max_completion_tokens` | hard cap on output length (`finish_reason="length"` if hit). On Ollama, `max_completion_tokens` wins if both are set, and the cap **includes reasoning tokens** |
    | `stop` | strings that end generation early |
    | `frequency_penalty` / `presence_penalty` | discourage repetition / encourage new topics |
    | `reasoning_effort` | for reasoning models: how much to "think". Values depend on the provider and model (OpenAI lists `none`, `minimal`, `low`, `medium`, `high`, `xhigh`; Ollama accepts the model's own levels, see `/api/show`) |

    **Reasoning models** produce "thinking" before the answer. OpenAI-compatible servers return it next to `content`, under
    `message.reasoning` (vLLM's current name, and what Ollama's endpoint returns) or the older `message.reasoning_content`.
    Our `_parse` accepts both, so the rest of the agent never cares which server it's talking to.

    ### Worked example 1: what `_build_body` produces
    `LLM("gemma4:e4b", temperature=0.2, think=False)` then `_build_body(msgs, temperature=0.9, max_tokens=50)`:
    ```
    defaults  (from __init__)    {"temperature": 0.2}
    per-call  (**params)         {"temperature": 0.9, "max_tokens": 50}     ← per-call wins
    tools                        None                                       ← so no "tools" key at all
    think=False                  → "reasoning_effort": "none"

    body = {"model": "gemma4:e4b", "messages": msgs,
            "temperature": 0.9, "max_tokens": 50, "reasoning_effort": "none"}
    ```

    ### Worked example 2: from raw JSON to a `Response`
    ```
    {"model": "gemma",
     "choices": [{"finish_reason": "tool_calls",
                  "message": {"content": "",
                              "reasoning_content": "I should look up the weather",     ──► reasoning
                              "tool_calls": [{"id": "c1", ...}, {"id": "c2", ...}]}}],  ──► tool_call = the FIRST one
     "usage": {"prompt_tokens": 20, "completion_tokens": 7}}
                                                                                         ──► metadata = {"model": "gemma",
                                                                                               "prompt_tokens": 20, "completion_tokens": 7,
                                                                                               "finish_reason": "tool_calls"}
    ```

    ### Worked example 3: why agents get expensive
    Models are stateless, so an agent re-sends its whole history at every step. Say the system prompt + task is 500 tokens
    and each step adds 300 (the model's reply + a tool result):

    | Step | Prompt tokens sent | Running total |
    |---|---|---|
    | 1 | 500 | 500 |
    | 2 | 800 | 1 300 |
    | 3 | 1 100 | 2 400 |
    | … | … | … |
    | 10 | 3 200 | **18 500** |

    Ten steps cost about **37×** a single call, not 10×: the total grows roughly with the *square* of the number of steps.
    That's why the trajectory records tokens (exercise 2.2), why memory strategies exist (M04), and why prompt caching matters in production (M15).

    ### Common misconceptions
    - **"Streaming makes the model faster."** No. The total time is about the same; you just see the first tokens sooner. It helps a *human* reading along, not an agent that needs the full reply before acting.
    - **"`temperature=0` disables reasoning or tools."** No. It only changes how the next token is picked. Reasoning is controlled by `reasoning_effort` (our `think` flag).
    - **"Every server returns the same fields."** Mostly, but not quite: reasoning is `reasoning` on some servers and `reasoning_content` on others, and accepted `reasoning_effort` values differ per model. Keep those differences inside `LLM`.
    - **"If `content` is empty, the call failed."** Not necessarily. With a tool call, `content` is often empty and the useful part is in `tool_calls`.

    > 📚 Sources: book Ch2 §4–6; [Ollama OpenAI compatibility](https://docs.ollama.com/api/openai-compatibility) (`reasoning_effort` values are model-defined, `max_completion_tokens` includes reasoning tokens);
    > [OpenAI reasoning guide](https://developers.openai.com/api/docs/guides/reasoning) and [Chat Completions streaming events](https://developers.openai.com/api/reference/resources/chat/subresources/completions/streaming-events);
    > [vLLM reasoning outputs](https://docs.vllm.ai/en/latest/features/reasoning_outputs/) (`reasoning_content` renamed to `reasoning`). All checked 2026-12-21.
    > Ollama's docs don't name the reasoning field of its `/v1` endpoint; `reasoning` is what it returns in practice (unverified in the docs), which is why we accept both names.
    """),
    md("""
    ### 🧪 Try it first: merging dicts, and three-state flags
    Run this. Two things you'll need in `_build_body`: when you merge dicts with `**`, **later keys win**;
    and a flag that can be `True`, `False` or `None` needs `is` comparisons, because `None` is falsy just like `False`.
    """),
    code('''
    defaults = {"temperature": 0.2, "max_tokens": 512}
    per_call = {"temperature": 0.9}
    print({**defaults, **per_call})     # temperature 0.9: the later dict wins
    print({**per_call, **defaults})     # temperature 0.2: order matters!

    for flag in (True, False, None):
        print(f"{flag!r:5}  bool(flag)={bool(flag)!s:5}  flag is False={flag is False}")
    # bool(None) and bool(False) are both False, so `if not flag:` can't tell them apart
    '''),
    md("""
    ### 🧪 Try it first: reading optional fields safely
    Real responses leave fields out. `dict.get` returns `None` instead of raising `KeyError`, and `a or b` falls back to `b` when `a` is
    missing, `None` or empty. (The example uses made-up keys, so it doesn't give away `_parse`.)
    """),
    code('''
    user = {"name": "Ana", "nickname": None}
    print(user.get("email"))                          # None: missing key, no KeyError
    print(user.get("nickname") or user.get("name"))   # 'Ana': falls back when the first is None
    print(user.get("tags") or [])                     # []: a safe default for a missing list
    '''),
    md("""
    ### 🧪 Try it first: what a streamed response looks like
    With `"stream": true` the server sends **Server-Sent Events**: text lines, each starting with `data: ` and carrying a small JSON chunk,
    separated by blank lines, ending with `data: [DONE]`. Run this to see the raw lines your `stream()` loop receives.
    Notice the **first chunk has no `content`** (only a role), and the blank lines between events.
    """),
    code('''
    RAW_STREAM = (b'data: {"choices":[{"delta":{"role":"assistant"}}]}\\n\\n'
                  b'data: {"choices":[{"delta":{"content":"Hel"}}]}\\n\\n'
                  b'data: {"choices":[{"delta":{"content":"lo"}}]}\\n\\n'
                  b'data: [DONE]\\n\\n')
    for raw in RAW_STREAM.split(b"\\n"):
        print(repr(raw.decode("utf-8").strip()))

    line = "event: ping"
    print(line.startswith("event:"), repr(line.removeprefix("event:").strip()))   # str helpers you may find useful
    '''),
    task_card(
        "2.1a", "`_build_body`: merge defaults, per-call params, tools and the think flag",
        "Build the JSON body (as a dict) for one call. Pure function: no network.",
        [("LLM('m', temperature=0.1)._build_body([user 'x'])", "{'model': 'm', 'messages': [...], 'temperature': 0.1}"),
         ("..._build_body([], temperature=0.9)", "temperature 0.9 (per-call beats default)"),
         ("..._build_body([], tools=[{'x': 1}])", "body has a 'tools' key"),
         ("LLM('m', think=True)._build_body([])", "reasoning_effort 'medium' (think=False → 'none', None → no key)")],
        [
            "Start the body with the model name and the messages.",
            "Add the default params from `__init__` (`self.params`), then the per-call params, so per-call values win.",
            "If tools were given, add them under `tools`. If not, leave the key out completely.",
            "Look at `self.think`: `True` adds `reasoning_effort: medium`, `False` adds `reasoning_effort: none`, `None` adds nothing.",
            "Return the dict.",
        ],
        [
            "per-call params override the defaults",
            "no `tools` key when `tools` is `None`",
            "`think=None` means **no** `reasoning_effort` key (not `none`)",
        ],
        ["body has model+messages+defaults", "per-call params override defaults", "tools only when given", "think flag → reasoning_effort"],
        concepts="dict unpacking `{**a, **b}`, `is True` / `is False`",
    ),
    task_card(
        "2.1b", "`_parse`: raw JSON → `Response`",
        "Turn a chat-completion dict into the provider-neutral `Response` dataclass.",
        [("RAW (in the check cell)", "Response(content='', reasoning='I should look up the weather', tool_call={'id': 'c1', ...}, metadata={...})")],
        [
            "Take the first choice, and its message.",
            "`content` comes from the message.",
            "`reasoning` is the message's `reasoning`, or, if that's missing, its `reasoning_content`.",
            "`tool_call` is the first entry of the message's `tool_calls`, or `None` when there are none.",
            "`metadata` is a dict with exactly four keys: `model` (top level), `prompt_tokens` and `completion_tokens` (from `usage`), `finish_reason` (from the choice).",
        ],
        [
            "the sample has `reasoning_content`, not `reasoning`",
            "`metadata` must equal the dict exactly: no extra keys",
        ],
        ["_parse extracts reasoning + tool_call + metadata"],
        concepts="`dict.get`, `a or b` fallbacks, dataclass construction with keyword arguments",
    ),
    task_card(
        "2.1c", "`_parse_sse_line`: one streamed line → text",
        "Return the text delta carried by one Server-Sent-Events line, or `None` if the line carries no text.",
        [("'data: {\"choices\":[{\"delta\":{\"content\":\"Hel\"}}]}'", "'Hel'"),
         ("'data: [DONE]'", "None"),
         ("''", "None")],
        [
            "If the line doesn't start with `data:`, there's nothing to return.",
            "Take what comes after `data:` and strip spaces.",
            "If that is `[DONE]`, the stream is over: return nothing.",
            "Otherwise decode the JSON and return the `content` inside the first choice's `delta` (it may be missing).",
        ],
        [
            "`[DONE]` is not JSON: check for it **before** decoding",
            "blank lines return `None`",
        ],
        ["SSE parsing"],
        concepts="`str.startswith`, slicing or `removeprefix`, `json.loads`, `@staticmethod` (no `self`)",
    ),
    md("Fill in the three `TODO`s in this cell, run it, then open the hints and run the checks below it."),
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
    md("#### Hints for 2.1a `_build_body`"),
    hints(
        """
        The body is just a dict, built in layers: the fixed part (`model`, `messages`), then the defaults, then the per-call overrides,
        then the optional extras. Order is the whole trick: whatever you add **last** wins. Notice that `generate` and `stream` both reuse
        this one function, which is why `stream=True` arrives here as an ordinary per-call param.
        """,
        """
        - One dict literal with two `**` unpackings does the merge: `{"model": ..., "messages": ..., **self.params, **params}`.
        - Then add keys conditionally with plain `if` statements.
        - Compare the flag with `self.think is True` and `self.think is False`; a bare `if not self.think` would treat `None` like `False`.
        """,
        """
        ```
        function _build_body(messages, tools, params):
            body ← {model: self.model, messages: messages}
            add every key of self.params to body
            add every key of params to body          (overwrites defaults with the same name)
            if tools were given: body.tools ← tools
            if self.think is True:  body.reasoning_effort ← "medium"
            if self.think is False: body.reasoning_effort ← "none"
            return body
        ```
        """,
    ),
    code('''
    from tiny.llm import LLM, Response

    llm_t = LLM("m", temperature=0.1)
    check("body has model+messages+defaults",
          lambda: expect(llm_t._build_body([{"role": "user", "content": "x"}]),
                         {"model": "m", "messages": [{"role": "user", "content": "x"}], "temperature": 0.1},
                         "LLM('m', temperature=0.1)._build_body([user 'x'])"),
          hint="Exactly these keys: model, messages, and the defaults. Did you add a 'tools' or 'reasoning_effort' key when they weren't asked for?")
    check("per-call params override defaults",
          lambda: expect(llm_t._build_body([], temperature=0.9)["temperature"], 0.9, "temperature with a per-call 0.9 over a default 0.1"),
          hint="Unpack the per-call params AFTER the defaults: later keys win.")
    check("tools only when given",
          lambda: expect("tools" in llm_t._build_body([], tools=[{"x": 1}]), True, "'tools' in body when tools are given")
          and expect("tools" in llm_t._build_body([]), False, "'tools' in body when tools=None"))
    check("think flag → reasoning_effort",
          lambda: expect(LLM("m", think=True)._build_body([]).get("reasoning_effort"), "medium", "reasoning_effort with think=True")
          and expect(LLM("m", think=False)._build_body([]).get("reasoning_effort"), "none", "reasoning_effort with think=False")
          and expect("reasoning_effort" in LLM("m")._build_body([]), False, "'reasoning_effort' in body with think=None"),
          hint="think=None must leave the key out. Use `is True` / `is False`, not truthiness.")
    '''),
    md("#### Hints for 2.1b `_parse`"),
    hints(
        """
        `_parse` is the **only** place that knows the provider's JSON shape. Everything after it works with `Response`.
        Be forgiving: servers leave out fields (`reasoning`, `tool_calls`, sometimes even `usage`), and a missing field must not crash the agent.
        Note where each value lives: `usage` and `model` are top-level, `finish_reason` is on the choice, the rest is on the message.
        """,
        """
        - `choice = data["choices"][0]`, then `msg = choice["message"]`.
        - Use `msg.get(...)` for optional fields and `a or b` for the reasoning fallback.
        - `(msg.get("tool_calls") or [])` gives you a list you can safely test before taking element `[0]`.
        - Build the result with keywords: `Response(content=..., reasoning=..., tool_call=..., metadata={...})`.
        """,
        """
        ```
        function _parse(data):
            choice ← first of data.choices;   msg ← choice.message
            calls  ← msg.tool_calls, or an empty list if missing
            usage  ← data.usage, or an empty dict if missing
            return Response(
                content   = msg.content,
                reasoning = msg.reasoning, or else msg.reasoning_content,
                tool_call = first of calls if calls is not empty, else None,
                metadata  = {model: data.model, prompt_tokens: usage.prompt_tokens,
                             completion_tokens: usage.completion_tokens, finish_reason: choice.finish_reason})
        ```
        """,
    ),
    code('''
    RAW = {"model": "gemma", "choices": [{"finish_reason": "tool_calls", "message": {
        "content": "", "reasoning_content": "I should look up the weather",
        "tool_calls": [{"id": "c1", "type": "function", "function": {"name": "get_weather", "arguments": "{}"}}]}}],
        "usage": {"prompt_tokens": 20, "completion_tokens": 7}}

    def _parse_ok():
        r = llm_t._parse(RAW)
        return (expect((r.reasoning or "").startswith("I should"), True, f"reasoning starts with 'I should' (got {r.reasoning!r})")
                and expect((r.tool_call or {}).get("id"), "c1", "tool_call['id']")
                and expect(r.metadata, {"model": "gemma", "prompt_tokens": 20, "completion_tokens": 7, "finish_reason": "tool_calls"}, "metadata"))

    check("_parse extracts reasoning + tool_call + metadata", _parse_ok,
          hint="The sample uses `reasoning_content`, and `usage` / `model` are at the top level, not inside choices[0].")
    '''),
    md("#### Hints for 2.1c `_parse_sse_line`"),
    hints(
        """
        Streaming gives you a line at a time, and most lines aren't text: blank separators, role-only chunks, the final `[DONE]`.
        The function's job is to **filter**: return text only when there is some, `None` otherwise. The `stream()` method that calls it is
        already written; it skips `None`s for you.
        """,
        """
        - Guard first: `if not line.startswith("data:"): return None` handles blanks and other event lines.
        - `line[len("data:"):].strip()` (or `removeprefix`) gives the payload.
        - Compare the payload with `"[DONE]"` before calling `json.loads`.
        - Use `.get("delta", {}).get("content")` so a chunk without content gives `None` instead of a `KeyError`.
        """,
        """
        ```
        function _parse_sse_line(line):
            if line doesn't start with "data:": return None
            payload ← the rest of the line after "data:", stripped
            if payload is "[DONE]": return None
            chunk ← JSON-decode payload
            return chunk.choices[0].delta.content   (None if any part is missing)
        ```
        """,
    ),
    code('''
    check("SSE parsing",
          lambda: expect(LLM._parse_sse_line('data: {"choices":[{"delta":{"content":"Hel"}}]}'), "Hel", "a content chunk")
          and expect(LLM._parse_sse_line("data: [DONE]"), None, "the [DONE] line")
          and expect(LLM._parse_sse_line(""), None, "a blank line"),
          hint="Check for [DONE] before json.loads (it isn't JSON), and return None for lines without 'data:'.")
    '''),
    md("""
    ### 🔬 Live: generate and stream
    Runs only if your server is up. *What to look for:*
    - In the printed `Response`, which fields are filled? Is `reasoning` set (your model may think by default) or `None`?
    - Is `metadata["finish_reason"]` `stop`? What are the token counts?
    - While streaming, do the numbers appear bit by bit? That's `_parse_sse_line` at work. A stream that prints nothing usually means it returned `None` for every line.
    """),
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

    Agents are hard to debug: by the time you see a wrong answer, the mistake happened five steps ago.
    A **trajectory** is the agent's flight recorder. It stores each step: the thought (reasoning), the action (a tool call) and what came back
    (the observation), or the final answer, plus the token counts. We'll use it for debugging (M09), evaluation (M11) and tracing and cost (M15).

    ```
    trajectory.runs = [
      {"query": "What's the weather in Paris?",
       "steps": [ Step(thought="I should look it up", action={tool call}, observation="18°C, sunny", metadata={tokens}),
                  Step(thought="",                    answer="It's 18°C and sunny.",          metadata={tokens}) ]},
      {"query": "And tomorrow?", "steps": [...]},
    ]
    ```
    """),
    md("""
    ### 🧪 Try it first: properties, flattening and missing numbers
    Run this. A `@property` is a method you read like an attribute (no parentheses). A comprehension with two `for`s flattens a list of lists.
    And `d.get(key) or 0` turns both a missing key and a `None` value into `0`.
    """),
    code('''
    class Box:
        def __init__(self):
            self.items = [3, 4]

        @property
        def size(self):              # read as box.size, not box.size()
            return len(self.items)

    print(Box().size)

    grid = [[1, 2], [3], []]
    print([x for row in grid for x in row])          # [1, 2, 3]: outer loop first, then inner

    meta = {"prompt_tokens": None}
    print(meta.get("prompt_tokens") or 0, meta.get("completion_tokens") or 0)   # 0 0
    '''),
    task_card(
        "2.2a", "record: `new_run` and `add`",
        "Start a run for each new query, and append a `Step` built from a `Response` to the latest run.",
        [("t.new_run('q')", "t.runs == [{'query': 'q', 'steps': []}]"),
         ("t.add(Response(reasoning='think', tool_call={...}), observation='obs')", "an action step: thought='think', action={...}, observation='obs'"),
         ("t.add(Response(content='final'))", "an answer step: answer='final'")],
        [
            "`new_run` appends a new dict with the query and an empty list of steps.",
            "In `add`, the thought is the response's reasoning, or an empty string if there is none.",
            "If an observation was passed, build an **action** step: the action is the response's tool call, plus the observation.",
            "If not, build an **answer** step: the answer is the response's content.",
            "Copy the response's metadata into the step, and append the step to the **latest** run's steps.",
        ],
        ["`thought` must be `\"\"` (not `None`) when there's no reasoning"],
        ["trajectory records action + answer steps"],
        concepts="appending to lists of dicts, `runs[-1]`, dataclass construction",
    ),
    task_card(
        "2.2b", "read: `steps` and `total_tokens`",
        "Give a flat view of every step, and add up the tokens.",
        [("after the two adds above", "len(t.steps) == 2"),
         ("metadata 5+2 and 9+1", "t.total_tokens() == 17")],
        [
            "`steps` goes through every run, and every step in it, and returns one flat list.",
            "`total_tokens` adds prompt and completion tokens over all steps.",
            "A missing token count counts as 0.",
        ],
        ["metadata may lack token keys (or hold `None`): count those as 0"],
        ["trajectory records action + answer steps"],
        concepts="`@property`, nested comprehensions, `sum(...)`, `dict.get(k) or 0`",
    ),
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
    md("#### Hints for 2.2a `new_run` / `add`"),
    hints(
        """
        A step is **either** an action step (the model called a tool and we saw a result) **or** an answer step (the model replied).
        The presence of an `observation` is how `add` tells them apart. Steps always go to the *latest* run, the one `new_run` just started.
        """,
        """
        - `self.runs.append({"query": query, "steps": []})`.
        - `self.runs[-1]["steps"]` is the latest run's list.
        - Test `observation is not None` (an empty-string observation is still an observation).
        - `Step(thought=..., action=..., observation=..., metadata=dict(response.metadata))`: copying with `dict(...)` avoids sharing one dict.
        """,
        """
        ```
        new_run(query):   append {query: query, steps: []} to runs

        add(response, observation):
            thought ← response.reasoning, or "" if it's missing
            if observation was given:
                step ← Step(thought, action = response.tool_call, observation = observation, metadata = copy of response.metadata)
            else:
                step ← Step(thought, answer = response.content, metadata = copy of response.metadata)
            append step to the steps of the last run
        ```
        """,
    ),
    md("#### Hints for 2.2b `steps` / `total_tokens`"),
    hints(
        """
        `runs` is a list of dicts that each hold a list: two levels. `steps` hides that nesting so callers can just loop over steps.
        `total_tokens` then builds on `steps`: reuse it instead of walking the runs again.
        """,
        """
        - A two-`for` comprehension, like the `grid` example above, flattens `runs` → steps.
        - `sum(... for s in self.steps)` with `(s.metadata.get("prompt_tokens") or 0)` handles missing values.
        """,
        """
        ```
        steps:          return [every step, for every run in runs, for every step in run.steps]

        total_tokens(): return the sum over self.steps of
                           (prompt_tokens or 0) + (completion_tokens or 0)    from each step's metadata
        ```
        """,
    ),
    code('''
    from tiny.trajectory import Trajectory

    def _traj():
        t = Trajectory(); t.new_run("q")
        t.add(Response(content="", reasoning="think", tool_call={"tool": "x"}, metadata={"prompt_tokens": 5, "completion_tokens": 2}), observation="obs")
        t.add(Response(content="final", metadata={"prompt_tokens": 9, "completion_tokens": 1}))
        s = t.steps
        return (expect(len(s), 2, "number of steps")
                and expect(s[0].action, {"tool": "x"}, "steps[0].action")
                and expect(s[0].observation, "obs", "steps[0].observation")
                and expect(s[1].answer, "final", "steps[1].answer")
                and expect(t.total_tokens(), 17, "total_tokens() (5+2 + 9+1)"))

    check("trajectory records action + answer steps", _traj,
          hint="An observation means an action step; no observation means an answer step. Steps go to runs[-1].")
    '''),
    task_card(
        "2.3", "give `TinyAgent` a brain",
        "Replace the M01 placeholder: `run` now asks the LLM and records what happened.",
        [("TinyAgent(ScriptedLLM(['4'])).run('What is 2+2?')", "'4'")],
        [
            "Start a new trajectory run for this task.",
            "Call the LLM's `generate` with a list holding one user message: the task.",
            "Record the response in the trajectory (it's an answer step: no observation).",
            "Return the response's content.",
        ],
        [
            "the LLM must receive **exactly** `[{'role': 'user', 'content': task}]`: no system message yet (that's M04)",
            "the trajectory's first step must hold the answer",
        ],
        ["TinyAgent calls the LLM and records the answer"],
        concepts="calling methods on objects you were given (dependency injection), `ScriptedLLM` (a fake LLM for tests)",
    ),
    md("""
    ### 🧪 Try it first: the fake LLM used by the checks
    `ScriptedLLM` replays canned replies and records every call, so checks can test your agent **without a server**.
    Run this to see what it records. (It builds `Response` objects from your `tiny/llm.py`, so exercise 2.1's cell must have run.)
    """),
    code('''
    demo_llm = ScriptedLLM(["Hello!"])
    r = demo_llm.generate([{"role": "user", "content": "hi"}], temperature=0)
    print(type(r).__name__, repr(r.content))
    print(demo_llm.calls)            # what was sent: [{'messages': [...], 'tools': None}]
    '''),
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
    hints(
        """
        The agent doesn't create its LLM; it's **handed** one in `__init__`. That's what lets the check pass a `ScriptedLLM` instead of a real
        server, and later lets you swap providers without touching the agent. This `run` is one perceive → reason step; there are no tools yet.
        """,
        """
        - `self.trajectory.new_run(task)` first.
        - `self.llm.generate([{"role": "user", "content": task}])` returns a `Response`.
        - `self.trajectory.add(response)` with no observation records an answer step.
        """,
        """
        ```
        run(task):
            start a new trajectory run for task
            response ← self.llm.generate([ {role: "user", content: task} ])
            record response in the trajectory
            return response.content
        ```
        """,
    ),
    code('''
    from tiny.agent import TinyAgent

    def _agent():
        fake = ScriptedLLM(["4"])
        agent = TinyAgent(fake)
        out = agent.run("What is 2+2?")
        return (expect(out, "4", "TinyAgent(...).run('What is 2+2?')")
                and expect(fake.calls[0]["messages"], [{"role": "user", "content": "What is 2+2?"}], "messages sent to the LLM")
                and expect(agent.trajectory.steps[0].answer, "4", "trajectory.steps[0].answer"))

    check("TinyAgent calls the LLM and records the answer", _agent,
          hint="Did you call trajectory.new_run before trajectory.add? Is the message list exactly one user message?")
    live(lambda: print(TinyAgent(LLM(**llm_config())).run("Who wrote 'Frankenstein'? One line.")))
    '''),
    takeaways(
        [
            "One `LLM` class hides every provider difference; the rest of the agent only sees `Response`.",
            "Keep **pure** functions (`_build_body`, `_parse`, `_parse_sse_line`) apart from I/O (`_post`), so they can be tested offline.",
            "Per-call params override defaults; optional keys (`tools`, `reasoning_effort`) are added only when needed.",
            "Reasoning arrives as `reasoning` or `reasoning_content` depending on the server, and `reasoning_effort` values depend on the model.",
            "Streaming improves time-to-first-token for humans; it doesn't make generation faster.",
            "Agents re-send their history, so cost grows roughly with the square of the steps. The `Trajectory` records tokens so you can see it.",
        ],
        {
            "Context window": "the maximum number of tokens (prompt + output) a model can handle in one call",
            "Generation controls": "body fields like `temperature`, `top_p`, `max_tokens`, `stop` that shape the output",
            "Reasoning model": "a model trained to think before answering; the thinking comes back separately from `content`",
            "`reasoning_effort`": "how much thinking to ask for; accepted values depend on the provider and model",
            "SSE (Server-Sent Events)": "a streaming format: `data: <json>` lines, ending with `data: [DONE]`",
            "Trajectory": "the record of an agent run: thoughts, actions, observations, answers and token counts",
            "Dependency injection": "passing a component (here the LLM) into an object instead of creating it inside",
        },
        [
            "Build a request body that merges defaults and per-call settings",
            "Parse any OpenAI-compatible response, including reasoning and tool calls, into one type",
            "Parse a streamed SSE response line by line",
            "Record an agent's steps and token usage in a trajectory",
            "Test agent code offline with a fake LLM",
        ],
    ),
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
    "M03", "Reasoning Strategies", "Ch3 · Reasoning LLMs", 75,
    [
        "Use chain-of-thought (few-shot and zero-shot) prompting",
        "Implement **self-consistency** (sample N, majority vote)",
        "Implement **best-of-N** with a verifier",
        "Compare with **native reasoning** models (`think=True`)",
        "🆕 Chain of Draft, least-to-most, tool-integrated reasoning and process reward models",
    ],
    [
        f"Book Ch3 · reference: [{REF}/chapter03/chapter03.ipynb]({REF}/chapter03/chapter03.ipynb)",
        "Research note: [docs/research/reasoning-techniques.md](../docs/research/reasoning-techniques.md) (papers for every 🆕 technique)",
        "Wei et al. 2022, *Chain-of-Thought Prompting* ([arXiv:2201.11903](https://arxiv.org/abs/2201.11903)) · Wang et al. 2022, *Self-Consistency* ([arXiv:2203.11171](https://arxiv.org/abs/2203.11171))",
    ],
    "Chain of Thought (CoT) · Reasoning vs standard models · Tree-of-Thought (intro)",
) + [
    md("""
    ## 🧠 Concept: spending more compute at *inference time*

    ### Why this matters
    A model writes one token at a time, and each token gets the same fixed amount of computation. A hard question answered in
    three tokens gets very little "thinking". Every technique in this module buys accuracy by **spending more tokens**: writing out steps,
    sampling several attempts, or checking the work. An agent's planner (M09) is the same idea applied to *actions*, so these patterns come back all course long.

    ### An analogy
    - **Chain-of-thought** is a maths teacher saying *"show your work"*: writing the steps makes it less likely you'll jump to a wrong answer.
    - **Self-consistency** is asking **five students** to solve the problem independently and going with the most common answer.
    - **Best-of-N** is collecting five essays and letting a **grader** pick the best one.
    - **A process reward model** is a grader who marks **every line** of the working, not just the final answer.

    ### The techniques at a glance
    ```
    Chain-of-thought            question ─► "step 1 … step 2 … ANSWER: 42"   (one sample, steps written out)

    Self-consistency            question ─┬─► sample 1 ─► ANSWER: 42 ─┐
      (needs an answer to vote on)        ├─► sample 2 ─► ANSWER: 41 ─┼─► majority vote ─► 42
                                          └─► sample 3 ─► ANSWER: 42 ─┘

    Best-of-N                   question ─┬─► answer A ─► verifier: 0.2 ─┐
      (needs a verifier)                  ├─► answer B ─► verifier: 0.9 ─┼─► highest score ─► B
                                          └─► answer C ─► verifier: 0.5 ─┘
    ```
    - **Few-shot CoT:** show worked examples that reason step by step. The model copies the pattern.
    - **Zero-shot CoT:** just append *"Let's think step by step."* (Kojima et al. 2022).
    - **Native reasoning:** models trained (e.g. with RL) to think before answering. The thinking comes back separately (`Response.reasoning` from M02).

    We ask for the final answer on a line like `ANSWER: 42`, so code can find it. That's the job of `extract_answer`, and every other function builds on it.

    ### Worked example: self-consistency on the bat-and-ball puzzle
    *"A bat and a ball cost $1.10. The bat costs $1.00 more than the ball. How much is the ball?"* (correct: 0.05). Five samples at temperature 0.8:

    | Sample | Last line of the reply | `extract_answer` |
    |---|---|---|
    | 1 | `ANSWER: 0.05` | `"0.05"` |
    | 2 | `ANSWER: 0.10` | `"0.10"` (the intuitive mistake) |
    | 3 | `ANSWER: 0.05` | `"0.05"` |
    | 4 | *(rambled, no ANSWER line)* | `None` → ignored |
    | 5 | `ANSWER: 0.05` | `"0.05"` |

    Votes: `0.05` ×3, `0.10` ×1, so the result is `"0.05"`. One sample at temperature 0 might have said `0.10`; voting smooths out unlucky paths.
    Notice it only works because answers are **short and comparable**. You can't vote on essays; that's what best-of-N with a verifier is for.

    ### Common misconceptions
    - **"CoT always helps."** No. Wei et al. found the gains appear mainly in large models, and native reasoning models already think, so adding *"think step by step"* mostly adds tokens. OpenAI's prompting advice for reasoning models is to give a clear goal and output format *"without prescribing every intermediate step"*.
    - **"More samples is always better."** Accuracy gains flatten out quickly while cost grows linearly with N.
    - **"The reasoning text is exactly how the model decided."** Not necessarily. The written chain is useful for debugging, but it isn't guaranteed to be a faithful account of the computation.
    - **"Temperature 0 with N samples is self-consistency."** No: at temperature 0 the samples are (nearly) identical, so there's nothing to vote on. You need temperature > 0.

    > 📚 Sources: Wei et al. 2022 [arXiv:2201.11903](https://arxiv.org/abs/2201.11903); Kojima et al. 2022 [arXiv:2205.11916](https://arxiv.org/abs/2205.11916);
    > Wang et al. 2022 [arXiv:2203.11171](https://arxiv.org/abs/2203.11171); verifiers for best-of-N: Cobbe et al. 2021 [arXiv:2110.14168](https://arxiv.org/abs/2110.14168);
    > OpenAI, [advice on prompting reasoning models](https://developers.openai.com/api/docs/guides/reasoning/advice-on-prompting) (checked 2026-12-21).
    """),
    md("""
    ### 🧪 Try it first: `re.findall`, `Counter` and `max(key=...)`
    Run this. It uses a made-up `SCORE:` marker so it doesn't give away `extract_answer`. Notice that `findall` with a group `( )` returns only the group,
    and that `.` stops at the end of a line.
    """),
    code('''
    import re
    from collections import Counter

    text = "SCORE: 3\\nsome notes\\nSCORE:  9 "
    print(re.findall(r"SCORE:(.*)", text))        # every match, in order; the group is what's returned
    print(re.findall(r"SCORE:(.*)", "nothing"))   # [] when there's no match

    votes = ["b", "a", "b", "c", "b"]
    print(Counter(votes).most_common(1))           # [('b', 3)]: list of (value, count), most common first
    print(Counter([]).most_common(1))              # []: careful with an empty list!

    words = ["kiwi", "banana", "fig"]
    print(max(words, key=len))                     # 'banana': max by a score function
    '''),
    task_card(
        "3.1", "`extract_answer` and `zero_shot_cot`",
        "Find the final answer in a reply, then use it to build zero-shot chain-of-thought.",
        [("extract_answer('ANSWER: 3\\nhmm\\nANSWER:  42 ')", "'42' (the LAST one, stripped)"),
         ("extract_answer('nope')", "None"),
         ("zero_shot_cot(ScriptedLLM(['...\\nANSWER: 7']), 'Q?')", "'7'")],
        [
            "`extract_answer`: find every `ANSWER:` in the text and keep what follows each, up to the end of its line.",
            "If there were none, return `None`; otherwise return the last one with spaces stripped.",
            "`zero_shot_cot`: send one user message, the question with `COT_SUFFIX` added at the end. Pass `**params` through to `generate`.",
            "Return `extract_answer` of the reply's content.",
        ],
        [
            "the **last** `ANSWER:` wins (models sometimes write a draft answer first)",
            "surrounding spaces are stripped",
            "the user message must **end with** the suffix",
        ],
        ["extract_answer takes the last ANSWER", "zero_shot_cot appends the suffix"],
        concepts="`re.findall`, `str.strip`, string concatenation, `**params` pass-through",
    ),
    task_card(
        "3.2", "`self_consistency`",
        "Sample several chain-of-thought answers and return the most common one.",
        [("replies ANSWER: 5, ANSWER: 6, ANSWER: 5, garbage, ANSWER: 5", "'5'")],
        [
            "Call `zero_shot_cot` `n` times, passing the `temperature` (it must vary to be worth voting).",
            "Drop the `None`s (replies without an `ANSWER:` line).",
            "Count the remaining answers and return the most common. If nothing is left, return `None`.",
        ],
        ["a reply with no `ANSWER:` line gives `None`, which must not be counted as a vote"],
        ["self_consistency majority vote"],
        concepts="list comprehensions, `Counter.most_common`",
    ),
    task_card(
        "3.3", "`best_of_n`",
        "Sample several raw answers and let a verifier pick the best.",
        [("replies 'short', 'a much longer answer', 'mid one' with verifier=len", "'a much longer answer'")],
        [
            "Ask the plain question (no suffix) `n` times at the given temperature, keeping each reply's **content**.",
            "Return the answer the verifier scores highest.",
        ],
        ["the verifier is any function `str → number` (here `len`)"],
        ["best_of_n uses the verifier"],
        concepts="`max(items, key=fn)`, passing functions as arguments",
    ),
    md("""
    The cell below holds **all** of this module's functions. Fill in the first four now (3.1–3.3);
    the ones below the 🆕 line are for the "More reasoning techniques" section further down. Unfinished ones simply show ❌ until then.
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
    md("#### Hints for 3.1 `extract_answer` / `zero_shot_cot`"),
    hints(
        """
        Reasoning text is free-form, so we agree on a **marker** (`ANSWER:`) that code can find. That contract between the prompt (`COT_SUFFIX`)
        and the parser (`extract_answer`) is what makes every strategy in this module possible: once you can pull out a short answer, you can
        vote on it, compare it or score it.
        """,
        """
        - `re.findall(r"ANSWER:(.*)", text)` returns what follows each marker on its line (see the 🧪 cell).
        - An empty list means no answer. Otherwise take `[-1]` and `.strip()`.
        - Guard against `text` being `None` (a model can return no content): `text or ""`.
        - `zero_shot_cot` is two lines: one `llm.generate([...], **params)` call, then `extract_answer(response.content)`.
        """,
        """
        ```
        extract_answer(text):
            matches ← everything after "ANSWER:" up to the end of the line, for each occurrence in text (or in "" if text is None)
            if matches is empty: return None
            return last of matches, stripped

        zero_shot_cot(llm, question, params):
            reply ← llm.generate([ {role: user, content: question + COT_SUFFIX} ], params)
            return extract_answer(reply.content)
        ```
        """,
    ),
    code('''
    from tiny.reasoning import extract_answer, zero_shot_cot, self_consistency, best_of_n

    check("extract_answer takes the last ANSWER",
          lambda: expect(extract_answer("ANSWER: 3\\nhmm\\nANSWER:  42 "), "42", "extract_answer('ANSWER: 3 ... ANSWER:  42 ')")
          and expect(extract_answer("nope"), None, "extract_answer('nope')"),
          hint="Take the LAST match and strip it. With no match, return None (not '' and not an exception).")

    def _zs():
        f = ScriptedLLM(["...\\nANSWER: 7"])
        return (expect(zero_shot_cot(f, "Q?"), "7", "zero_shot_cot(...)")
                and expect(f.calls[0]["messages"][0]["content"].endswith("'ANSWER: <answer>'."), True, "the user message ends with COT_SUFFIX"))
    check("zero_shot_cot appends the suffix", _zs)
    '''),
    md("#### Hints for 3.2 `self_consistency`"),
    hints(
        """
        Self-consistency is a **vote**, and votes need two things: diversity (temperature > 0, so different reasoning paths appear) and
        comparable ballots (short extracted answers, not whole replies). Invalid ballots (`None`) are thrown away, not counted.
        """,
        """
        - Reuse `zero_shot_cot(llm, question, temperature=temperature)` in a comprehension over `range(n)`.
        - Filter with `[a for a in answers if a is not None]`.
        - `Counter(valid).most_common(1)` gives `[(answer, count)]`, or `[]` when there were no valid answers.
        """,
        """
        ```
        self_consistency(llm, question, n, temperature):
            answers ← zero_shot_cot(llm, question, temperature) repeated n times
            valid   ← the answers that are not None
            if valid is empty: return None
            return the most common value in valid
        ```
        """,
    ),
    code('''
    check("self_consistency majority vote",
          lambda: expect(self_consistency(ScriptedLLM(["ANSWER: 5", "ANSWER: 6", "ANSWER: 5", "garbage", "ANSWER: 5"]), "Q", n=5), "5",
                         "self_consistency over 5 replies"),
          hint="Call zero_shot_cot n times (the fake LLM has exactly 5 replies), drop the None from 'garbage', then vote.")
    '''),
    md("#### Hints for 3.3 `best_of_n`"),
    hints(
        """
        Best-of-N swaps the vote for a **judge**. That makes it work for long answers you can't compare directly (code, summaries), as long as you
        have something that scores them: unit tests, a rule, or another LLM. The quality of best-of-N is capped by the quality of the verifier.
        """,
        """
        - Collect `llm.generate([{"role": "user", "content": question}], temperature=temperature).content` for each of `n` samples.
        - `max(answers, key=verifier)` returns the highest-scoring answer (the first one on ties).
        """,
        """
        ```
        best_of_n(llm, question, verifier, n, temperature):
            answers ← the content of llm.generate([ {role: user, content: question} ], temperature), n times
            return the answer with the highest verifier(answer)
        ```
        """,
    ),
    code('''
    check("best_of_n uses the verifier",
          lambda: expect(best_of_n(ScriptedLLM(["short", "a much longer answer", "mid one"]), "Q", verifier=len, n=3),
                         "a much longer answer", "best_of_n with verifier=len"),
          hint="Return the answer TEXT with the highest score, not the score itself.")
    '''),
    md("""
    ## 🆕 More reasoning techniques

    Source: [docs/research/reasoning-techniques.md](../docs/research/reasoning-techniques.md) (verified 2026-12-17). Implement the new functions in the `tiny/reasoning.py` cell above,
    re-run it, then run the checks at the end of this section.

    | Technique | Idea | When |
    |---|---|---|
    | **Chain of Draft** | CoT, but each step is a ≤5-word draft. The paper reports similar accuracy with as little as 7.6% of the tokens | cost- and latency-sensitive agents |
    | **Least-to-most** | first *decompose* into easier subquestions, then solve them in order, feeding earlier answers forward | problems harder than the examples you have |
    | **Tool-integrated reasoning (TIR)** | the model interleaves reasoning with code it runs (ToRA) | maths, data: anything where LLM arithmetic is unreliable |
    | **Process reward model (PRM)** | score **every step**, not just the answer, and rank N solutions by their weakest step | best-of-N where wrong reasoning can still land on the right answer |
    | **Multimodal CoT** *(concept)* | generate a rationale from text + image first, then the answer | vision tasks (M13) |

    ### How least-to-most and TIR shape the conversation
    Both grow **one** message list, so later calls see everything said before:
    ```
    least_to_most                                   tir_solve
    ─────────────                                   ─────────
    user:      DECOMPOSE(question)                  user:      question + TIR_SUFFIX
    assistant: "1. sub-A  2. sub-B"                 assistant: "Let me compute." + [python block: print(17**3)]
    user:      sub-A                                user:      [output block: 4913]        ← run_code's result
    assistant: answer-A                             assistant: "So it's 4913. ANSWER: 4913" ← has ANSWER: stop
    user:      sub-B
    assistant: answer-B
    user:      question + COT_SUFFIX
    assistant: "... ANSWER: 3"   → extract_answer
    ```

    ### Worked example: ranking by the weakest step (PRM)
    Three solutions, each step scored by a step scorer:

    | Solution | Step scores | min = solution score |
    |---|---|---|
    | `2+2=5` / `5-1=4` / `ANSWER: 4` | 0.05, 0.9, 0.9 | **0.05** (right answer, wrong reasoning!) |
    | `2+2=4` / `4-0=4` / `ANSWER: 4` | 0.9, 0.9, 0.9 | **0.9** ← best |
    | `2+2=4` / `ANSWER: 3` | 0.9, 0.2 | **0.2** |

    An outcome-only verifier would rate solutions 1 and 2 the same (both say 4). The PRM catches the broken step in solution 1.
    Why `min` and not the average? A chain of reasoning is only as strong as its weakest link: one wrong step invalidates everything after it.

    ### Common misconceptions
    - **"Chain of Draft is just asking for a shorter answer."** No. It still reasons step by step; each step is a terse draft, so you keep the structure but drop the prose.
    - **"TIR means the model runs the code."** No. *Your* code runs it (`run_code`) and sends the output back as a message. In real systems that runner must be sandboxed (M14, M15).
    - **"A PRM needs a special model."** Lightman et al. trained one, but you can approximate one with an LLM judge (`llm_step_scorer`). It's cheaper to build, and noisier.
    """),
    md("""
    ### 🧪 Try it first: numbered lines, fenced code blocks and clamping
    Run this. The examples use different data than the exercises, so they show the tools without solving anything.
    """),
    code('''
    import re

    todo = "Shopping:\\n1. eggs\\n2. milk\\n\\n3. bread"
    for line in todo.splitlines():
        num, dot, rest = line.strip().partition(". ")
        print(repr(line), "→", (num.isdigit(), rest))        # partition splits once, at the first ". "

    reply = "Here is data:\\n```json\\n{\\"a\\": 1}\\n```\\nDone."
    m = re.search(r"```json\\s*\\n(.*?)```", reply, re.DOTALL)  # DOTALL lets . match newlines; *? stops at the FIRST closing fence
    print(repr(m.group(1)) if m else None)
    print(re.search(r"```json", "no fence here"))             # None when there's no match

    print(re.search(r"\\d*\\.?\\d+", "maybe 0.7 or 0.9").group())   # first number in a string: '0.7'
    print(max(0.0, min(1.0, 1.7)), max(0.0, min(1.0, -2)))     # clamping to [0, 1]: 1.0 0.0
    '''),
    task_card(
        "3.4", "🆕 `chain_of_draft`",
        "Zero-shot CoT with a different suffix that asks for terse drafts.",
        [("chain_of_draft(ScriptedLLM(['20-12=8; 8/2=4\\nANSWER: 4']), 'Q?')", "'4'")],
        [
            "Same shape as `zero_shot_cot`: one user message, the question followed by `COD_SUFFIX`.",
            "Pass `**params` through, and return the extracted answer.",
        ],
        ["the message must be **exactly** the question followed by `COD_SUFFIX`"],
        ["chain_of_draft uses the draft suffix"],
        concepts="the same tools as 3.1",
    ),
    task_card(
        "3.5", "🆕 `least_to_most`",
        "Decompose, solve the subquestions in order in one growing conversation, then answer the original question.",
        [("4 scripted replies: the decomposition, '5 minutes', '3 trips', '...ANSWER: 3'", "'3', with exactly 4 LLM calls")],
        [
            "Start the message list with one user message: `DECOMPOSE` with the question filled in. Get the reply and append it as an assistant message.",
            "Turn the reply into subquestions: keep the lines that start with a number and a dot, and drop that `1. ` prefix.",
            "For each subquestion: append it as a user message, call the LLM with the **whole** list, append the reply as an assistant message.",
            "Finally append the original question + `COT_SUFFIX` as a user message, call the LLM, and return the extracted answer.",
        ],
        [
            "message 1 (index 1) is the decomposition reply **as the assistant said it**",
            "message 2 is the first subquestion **without** its `1. ` prefix",
            "exactly `1 + len(subquestions) + 1` LLM calls",
        ],
        ["least_to_most decomposes then solves in order"],
        concepts="`str.format`, `splitlines`, `partition` or a regex, appending to a message list",
    ),
    task_card(
        "3.6", "🆕 `tir_solve`",
        "Let the model alternate between reasoning and code: run each code block it writes and send back the output.",
        [("replies: a python code block printing 17**3, then 'ANSWER: 4913'", "'4913'; the 2nd call ends with the output block holding 4913")],
        [
            "Start with one user message: the question + `TIR_SUFFIX`.",
            "Each round: get a reply, append it as an assistant message.",
            "If the reply contains `ANSWER:`, return the extracted answer.",
            "Otherwise, if it contains a fenced python code block, run the code inside it with `run_code` and append a user message holding the output in an `output` fence (exact format below).",
            "If it has neither, stop. After the loop, return `extract_answer` of the last reply.",
        ],
        ["the fed-back message must be exactly: three backticks and the word `output`, a newline, the code's output, a newline, three backticks"],
        ["tir_solve runs code and feeds back the output"],
        concepts="`re.search(..., re.DOTALL)`, `m.group(1)`, `for _ in range(max_rounds)`, f-strings",
    ),
    task_card(
        "3.7", "🆕 `prm_best_of_n` and `llm_step_scorer`",
        "Rank sampled solutions by their weakest step, and build a step scorer from an LLM judge.",
        [("3 solutions, scorer gives '2+2=5' 0.05, 'ANSWER: 3' 0.2, others 0.9", "(the second solution, 0.9)"),
         ("judge replies '0.85', 'probably 1.7', 'no idea'", "0.85, 1.0, 0.0")],
        [
            "`prm_best_of_n`: sample `n` zero-shot-CoT solutions at the given temperature and keep their **full text**.",
            "Split each into steps: the non-empty lines, stripped.",
            "Score step *i* with `step_scorer(question, the steps before it, step i)`; the solution's score is the minimum (0.0 if it has no steps).",
            "Return the best (text, score); on a tie, keep the first.",
            "`llm_step_scorer`: return an inner function that asks the judge (temperature 0) a prompt holding the question, previous steps and new step, plus the probability instruction.",
            "Parse the first number in the judge's reply, clamp it to [0, 1]; return 0.0 if there's no number.",
        ],
        [
            "a solution's score is the **minimum** of its step scores",
            "the judge's prompt must contain the new step",
            "`1.7` clamps to `1.0`; no number gives `0.0`",
        ],
        ["prm_best_of_n ranks by the weakest step", "llm_step_scorer parses and clamps"],
        concepts="closures (a function that returns a function), `min`, `re.search`, `float`, clamping with `max(lo, min(hi, x))`",
    ),
    md("#### Hints for 3.4 `chain_of_draft`"),
    hints(
        """
        This is `zero_shot_cot` with one thing changed: the instruction. The interesting part is not the code but the effect:
        compare the token counts of both in the live cell at the end.
        """,
        """
        Copy the shape of your `zero_shot_cot`, swapping `COT_SUFFIX` for `COD_SUFFIX`.
        """,
        """
        ```
        chain_of_draft(llm, question, params):
            reply ← llm.generate([ {role: user, content: question + COD_SUFFIX} ], params)
            return extract_answer(reply.content)
        ```
        """,
    ),
    md("#### Hints for 3.5 `least_to_most`"),
    hints(
        """
        Two stages, one conversation. Because every call gets the **whole** message list, the answer to subquestion 1 is visible when the model
        solves subquestion 2: that's the "feeding earlier answers forward" of the paper. Look at the check: it inspects the final call's messages
        by index, so the order user / assistant / user / assistant matters.
        """,
        """
        - `DECOMPOSE.format(question=question)` fills in the template.
        - For parsing, loop over `reply.splitlines()`; `line.strip().partition(". ")` gives `(number, ". ", rest)`, and `number.isdigit()` tells you if it was a numbered line (see the 🧪 cell).
        - Append dicts like `{"role": "assistant", "content": text}` to one list and pass that same list to every `generate` call.
        """,
        """
        ```
        least_to_most(llm, question):
            messages ← [ {user: DECOMPOSE filled with question} ]
            plan ← llm.generate(messages).content;  append {assistant: plan}
            subquestions ← for each line of plan that starts with "<digits>. ": the text after that prefix
            for each sub in subquestions:
                append {user: sub}
                append {assistant: llm.generate(messages).content}
            append {user: question + COT_SUFFIX}
            return extract_answer(llm.generate(messages).content)
        ```
        """,
    ),
    md("#### Hints for 3.6 `tir_solve`"),
    hints(
        """
        This is a tiny **agent loop** (M01!): the model reasons, *acts* by writing code, and *observes* the output you send back. The loop ends
        when the model says `ANSWER:` (done), when it neither answers nor writes code (stuck), or when `max_rounds` runs out (the hard stop).
        """,
        """
        - The regex in the TODO comment captures the code between the fences: `m = re.search(r"...", reply, re.DOTALL)`, then `m.group(1)`.
        - Build the output message with an f-string, with a newline character after the opening fence and before the closing one.
        - Keep the last reply in a variable defined **before** the loop, so you can return `extract_answer(reply)` after it.
        """,
        """
        ```
        tir_solve(llm, question, run_code, max_rounds):
            messages ← [ {user: question + TIR_SUFFIX} ];   reply ← ""
            repeat max_rounds times:
                reply ← llm.generate(messages).content;  append {assistant: reply}
                if "ANSWER:" in reply: return extract_answer(reply)
                code ← the text inside the first python fence in reply, if any
                if there is no code: stop the loop
                append {user: FENCE + "output" + newline + run_code(code) + newline + FENCE}     (FENCE = three backticks)
            return extract_answer(reply)
        ```
        """,
    ),
    md("#### Hints for 3.7 `prm_best_of_n` / `llm_step_scorer`"),
    hints(
        """
        `prm_best_of_n` is `best_of_n` with a smarter verifier: instead of scoring the whole answer, it scores each line *in context*
        (the scorer sees the steps before it). `llm_step_scorer` is a **factory**: it returns a function that remembers `judge_llm`.
        LLM judges reply in messy ways (`"probably 1.7"`), so parse defensively.
        """,
        """
        - Steps: `[ln.strip() for ln in text.splitlines() if ln.strip()]`; the previous steps for step *i* are `steps[:i]` (use `enumerate`).
        - Keep the best so far and replace it only on a strictly **greater** score, so ties keep the first.
        - In the factory, define `def scorer(question, previous_steps, step): ...` inside and `return scorer`.
        - The first number: `re.search(r"...", reply)` with the pattern from the 🧪 cell; clamp with `max(0.0, min(1.0, value))`.
        """,
        """
        ```
        prm_best_of_n(llm, question, step_scorer, n, temperature):
            best ← none;  best_score ← none
            repeat n times:
                text  ← llm.generate([ {user: question + COT_SUFFIX} ], temperature).content
                steps ← non-empty stripped lines of text
                score ← min over i of step_scorer(question, steps before i, steps[i]),  or 0.0 if no steps
                if best_score is none or score > best_score: best, best_score ← text, score
            return (best, best_score)

        llm_step_scorer(judge_llm):
            define scorer(question, previous_steps, step):
                prompt ← question + previous steps + new step + "Is the new step correct? Reply with only a probability between 0 and 1."
                reply  ← judge_llm.generate([ {user: prompt} ], temperature = 0).content
                number ← first number in reply, or none
                return 0.0 if none, else number clamped to [0, 1]
            return scorer
        ```
        """,
    ),
    code('''
    from tiny.reasoning import chain_of_draft, least_to_most, tir_solve, prm_best_of_n, llm_step_scorer, COD_SUFFIX

    def _cod():
        f = ScriptedLLM(["20-12=8; 8/2=4\\nANSWER: 4"])
        return (expect(chain_of_draft(f, "Q?"), "4", "chain_of_draft(...)")
                and expect(f.calls[0]["messages"][0]["content"], "Q?" + COD_SUFFIX, "the user message"))
    check("chain_of_draft uses the draft suffix", _cod)

    def _l2m():
        llm = ScriptedLLM(["1. How long is one trip?\\n2. How many trips fit in 15 minutes?", "5 minutes", "3 trips", "...\\nANSWER: 3"])
        out = least_to_most(llm, "Amy climbs and slides in 5 min. How many times in 15 min?")
        msgs = llm.calls[-1]["messages"]
        return (expect(out, "3", "least_to_most(...)")
                and expect(len(llm.calls), 4, "number of LLM calls")
                and expect(msgs[1]["content"], "1. How long is one trip?\\n2. How many trips fit in 15 minutes?", "messages[1] (the decomposition, as an assistant message)")
                and expect(msgs[2], {"role": "user", "content": "How long is one trip?"}, "messages[2] (first subquestion, prefix removed)")
                and expect(msgs[5]["content"], "3 trips", "messages[5] (answer to the second subquestion)"))
    check("least_to_most decomposes then solves in order", _l2m,
          hint="One growing list: user DECOMPOSE, assistant plan, then user/assistant per subquestion, then user question+COT_SUFFIX.")

    def _tir():
        llm = ScriptedLLM(["Let me compute.\\n```python\\nprint(17**3)\\n```", "So the result is 4913.\\nANSWER: 4913"])
        out = tir_solve(llm, "What is 17 cubed?", run_code=lambda c: "4913" if "17**3" in c else "?")
        return (expect(out, "4913", "tir_solve(...)")
                and expect(llm.calls[1]["messages"][-1]["content"], "```output\\n4913\\n```", "the message sent back after running the code"))
    check("tir_solve runs code and feeds back the output", _tir,
          hint="The fed-back message is exactly ```output, newline, the output, newline, ``` (no extra spaces).")

    def _prm():
        sols = ["2+2=5\\n5-1=4\\nANSWER: 4", "2+2=4\\n4-0=4\\nANSWER: 4", "2+2=4\\nANSWER: 3"]
        bad = {"2+2=5": 0.05, "ANSWER: 3": 0.2}
        best, score = prm_best_of_n(ScriptedLLM(sols), "Q", step_scorer=lambda q, prev, step: bad.get(step, 0.9), n=3)
        return (expect(best, sols[1], "best solution")
                and expect(abs(score - 0.9) < 1e-9, True, f"its score is 0.9 (got {score!r})"))
    check("prm_best_of_n ranks by the weakest step", _prm,
          hint="A solution's score is the MIN of its step scores, and you return the full solution text.")

    def _judge():
        j = ScriptedLLM(["0.85", "probably 1.7", "no idea"])
        sc = llm_step_scorer(j)
        vals = [sc("Q", ["a"], "b") for _ in range(3)]
        return (expect(vals, [0.85, 1.0, 0.0], "scores parsed from '0.85', 'probably 1.7', 'no idea'")
                and expect("b" in str(j.calls[0]["messages"]), True, "the new step appears in the judge's prompt"))
    check("llm_step_scorer parses and clamps", _judge,
          hint="Find the first number anywhere in the reply, clamp it to [0, 1], and return 0.0 when there's none.")
    '''),
    md("""
    ## 🔬 Explore: compare strategies on a tricky question (live)
    *What to look for:*
    - Does the **direct** answer fall for the intuitive `0.10`? Does zero-shot CoT fix it?
    - Does **self-consistency** agree with zero-shot? It costs 5× the calls: was it worth it here?
    - In the **native** reasoning output, compare the length of the thinking with the zero-shot reasoning. Is the answer better, or just slower?
    - Try adding `chain_of_draft(llm, Q, temperature=0)` and comparing token counts (`llm.generate(...).metadata`) with zero-shot CoT.
    """),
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
    takeaways(
        [
            "All these techniques trade **tokens for accuracy** at inference time.",
            "A fixed answer marker (`ANSWER:`) turns free-form reasoning into something code can compare, vote on or score.",
            "Self-consistency needs comparable answers and temperature > 0; best-of-N needs a verifier, and is only as good as it.",
            "Least-to-most and TIR grow **one** conversation, so later calls see earlier results. TIR is a tiny agent loop with code as the tool.",
            "A process reward model scores each step; ranking by the weakest step catches right answers reached by wrong reasoning.",
            "Native reasoning models already think: adding CoT prompts to them mostly costs tokens.",
        ],
        {
            "Chain-of-thought (CoT)": "prompting the model to write intermediate reasoning steps before the answer",
            "Self-consistency": "sample several reasoning paths and take a majority vote over the final answers",
            "Best-of-N": "sample N candidates and pick the one a verifier scores highest",
            "Verifier / reward model": "anything that scores an answer: tests, a rule or another model",
            "ORM vs PRM": "an outcome reward model scores the final answer; a process reward model scores every step",
            "Tool-integrated reasoning": "reasoning interleaved with code execution whose output feeds back into the conversation",
            "Inference-time compute": "spending more computation while answering (more tokens, more samples) instead of training a bigger model",
        },
        [
            "Prompt for step-by-step reasoning and parse out a final answer",
            "Implement majority voting and verifier-based selection",
            "Run a multi-call reasoning strategy as one growing conversation",
            "Explain when a process reward model beats an outcome verifier",
            "Decide when native reasoning is worth its cost",
        ],
    ),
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
    "M04", "Short-Term Memory", "Ch4 · Memory", 75,
    [
        "Understand why LLMs are stateless and memory is *your* job",
        "Build `Memory` (full history), `TrimmingMemory` (sliding window), `SummarizationMemory` (compression)",
        "Make `TinyAgent` conversational with a system prompt",
        "**Beyond the book:** a token-budget memory",
    ],
    [
        f"Book Ch4 · reference: [{REF}/chapter04/chapter04.ipynb]({REF}/chapter04/chapter04.ipynb), [{REF}/chapter04/chapter04_short_term_memory.ipynb]({REF}/chapter04/chapter04_short_term_memory.ipynb)",
        "OpenAI [Chat Completions reference](https://developers.openai.com/api/reference/python/resources/chat/subresources/completions/methods/create): a `tool` message carries the `tool_call_id` of the assistant tool call it answers (checked 2026-12-21)",
        "Liu et al. 2023, *Lost in the Middle* ([arXiv:2307.03172](https://arxiv.org/abs/2307.03172)): why a huge context isn't free memory",
    ],
    "Short-term memory · Within prompt · Summarization/compression · Forgetting/aging strategies",
) + [
    md("""
    ## 🧠 Concept: memory is what you put in the next prompt

    ### Why this matters
    You saw in M00 that the model remembers **nothing** between calls. "Memory" is simply *what we choose to put into the next prompt*.
    Send everything and the agent gets slower and more expensive every turn (M02's worked example), until it overflows the context window.
    Send too little and it forgets the user's name. Choosing what to keep is one of the main design decisions in any agent.

    ### An analogy
    The prompt is a **whiteboard** of fixed size, wiped clean before every call. Before each call you redraw what the model should see.
    - *Full history*: copy every word ever said onto the board, until you run out of space.
    - *Trimming*: keep the title (the system prompt) and the last few lines, erasing the oldest.
    - *Summarization*: a meeting secretary replaces the old discussion with short **minutes**.
    - *Token budget*: keep as many recent lines as physically fit on the board.

    ### What each strategy sends
    ```
    stored:     [system] [u1] [a1] [u2] [a2] [u3] [a3] [u4]

    Memory            ─► [system] [u1] [a1] [u2] [a2] [u3] [a3] [u4]          everything
    TrimmingMemory(3) ─► [system]                     [u3] [a3] [u4]          system + last 3
    Summarization     ─► [system: "summary of u1…a3"]           (+ new turns until the next reply)
    TokenBudget(N)    ─► [system]           [u2] [a2] [u3] [a3] [u4]          as many recent ones as fit in N tokens
    ```

    | Strategy | Keeps | Pros | Cons |
    |---|---|---|---|
    | Full history | everything | perfect recall | cost and context grow without limit |
    | Trimming (window) | system + last N messages | cheap, predictable | forgets old facts suddenly |
    | Summarization | system + running summary | long horizons | lossy, costs an extra LLM call |
    | Token budget | as many recent messages as fit | uses the context well | needs a token estimate |

    ### Worked example: the token budget, step by step
    `TokenBudgetMemory(max_tokens=12)`, estimate = `len(content) // 4 + 1`. Stored: system `"S"` (cost 1), then five user messages of 16 characters (cost 5 each).
    ```
    start with the system messages:          used = 1
    newest user message  (cost 5): 1+5 = 6   ≤ 12  keep
    next newest          (cost 5): 6+5 = 11  ≤ 12  keep
    next                 (cost 5): 11+5 = 16 > 12  stop: this and everything older is dropped
    result, in chronological order: [system, user, user]
    ```
    Walk from **newest to oldest** (recent messages matter most), then put the kept ones back in chronological order.

    ### ⚠️ Tool-call pairs
    In a tool-using agent, an assistant message with `tool_calls` and the `tool` message(s) answering it belong together:
    each `tool` message names, via `tool_call_id`, the call it answers, and OpenAI-compatible servers typically reject (HTTP 400) a `tool` message
    whose call isn't in the preceding assistant message. (That rejection is observed behaviour; the reference documents the field, not the error.)
    A naive trimmer can cut the pair in half.
    We ignore this in Stage 1 (no native tools until M07); Stage 2's trimming handles it properly.

    ### Common misconceptions
    - **"A 1M-token context window solves memory."** It postpones the problem. Every token is paid for again on every call, latency grows, and models use information in the middle of long contexts less reliably (*Lost in the Middle*).
    - **"Summaries are a safe compression."** They're lossy: an LLM decides what's important, and exact values (IDs, numbers, names) are often the first to go.
    - **"Trimming by message count controls cost."** Only roughly: one pasted document can be bigger than fifty short messages. That's why the token-budget strategy exists.
    - **"The system prompt can be trimmed like the rest."** Never: it holds the agent's instructions. All our strategies keep system messages.

    > 📚 Sources: book Ch4 (short-term memory); [OpenAI Chat Completions reference](https://developers.openai.com/api/reference/python/resources/chat/subresources/completions/methods/create) (`tool_call_id`);
    > Liu et al. 2023 [arXiv:2307.03172](https://arxiv.org/abs/2307.03172). Checked 2026-12-21.
    """),
    md("""
    ### 🧪 Try it first: slicing from the end, filtering and walking backwards
    Run this. Watch the `[-0:]` line: it returns the **whole** list, not an empty one, a classic slicing trap.
    """),
    code('''
    msgs = [{"role": "system", "content": "S"}] + [{"role": "user", "content": f"u{i}"} for i in range(5)]

    others = [m for m in msgs if m["role"] != "system"]           # filter by role
    print([m["content"] for m in others[-2:]])                    # last 2: ['u3', 'u4']
    print(len(others[-0:]))                                       # 5 (!): -0 is 0, so this is others[0:]

    for m in reversed(others):                                    # newest first, without copying the list
        print(m["content"], end=" ")
    print()
    kept = ["u4", "u3"]
    print(kept[::-1])                                             # reverse a list: ['u3', 'u4']

    print("Hello {name}, you have {n} messages".format(name="Ana", n=3))   # named placeholders
    print("\\n".join(f"{m['role']}: {m['content']}" for m in msgs[:3]))     # 'role: content' lines
    '''),
    task_card(
        "4.1a", "`Memory.add`: store a message",
        "Append one message dict in OpenAI format, with the optional tool fields only when given.",
        [("add('user', 'hi')", "{'role': 'user', 'content': 'hi'}"),
         ("add('assistant', '', tool_call={'id': '1'})", "{'role': 'assistant', 'content': '', 'tool_calls': [{'id': '1'}]}"),
         ("add('tool', 'ok', tool_call_id='1')", "{'role': 'tool', 'content': 'ok', 'tool_call_id': '1'}")],
        [
            "Build a dict with the role and the content.",
            "If a tool call was given, add it under `tool_calls`, **wrapped in a list**.",
            "If a tool call id was given, add it under `tool_call_id`.",
            "Append the dict to `self.messages`.",
        ],
        [
            "no `tool_calls` / `tool_call_id` keys when they're not given",
            "`tool_calls` is a **list** holding the one call",
        ],
        ["Memory stores messages, tool_calls, tool_call_id"],
        concepts="dicts, `is not None`, list `append`",
    ),
    task_card(
        "4.1b", "`TrimmingMemory.add`: a sliding window",
        "Store the message as usual, then keep only the system messages plus the last `max_messages` others.",
        [("max_messages=2, add system 'S', then users u0…u4", "contents ['S', 'u3', 'u4']")],
        [
            "Store the message with the parent class's `add` (pass the extra keyword arguments along).",
            "Split the stored messages into system ones and the rest.",
            "Keep all system messages, followed by the last `max_messages` of the rest.",
        ],
        ["system messages are **never** trimmed, and stay at the front"],
        ["TrimmingMemory keeps system + last N"],
        concepts="`super().add(...)`, list comprehensions, negative slicing",
    ),
    task_card(
        "4.1c", "`SummarizationMemory.add`: compress after each reply",
        "After every assistant message, ask the LLM to fold the conversation into one summary, which becomes the only message.",
        [("add('user', \"I'm Alex and I like tea\"), add('assistant', 'Nice to meet you!')", "[{'role': 'system', 'content': 'User is Alex, likes tea.'}]")],
        [
            "Store the message with the parent class's `add`.",
            "If the role isn't `assistant`, stop there.",
            "Otherwise: the old summary is the content of the system message(s) (empty at first); the conversation is the other messages as `role: content` lines.",
            "Fill `PROMPT` with both, send it to the LLM as one user message, and take the reply's content as the new summary.",
            "Replace all messages with a single system message holding the new summary.",
        ],
        [
            "the LLM's prompt must contain the conversation (the check looks for `Alex`)",
            "afterwards there is exactly **one** message, with role `system`",
        ],
        ["SummarizationMemory compresses into a system summary"],
        concepts="`str.format`, `str.join`, calling `self.llm.generate`",
    ),
    task_card(
        "4.1d", "`TokenBudgetMemory.get_messages`: fit a token budget",
        "Return the system messages plus as many of the most recent other messages as fit within `max_tokens`.",
        [("max_tokens=12, system 'S' (1) + five 16-char users (5 each)", "roles ['system', 'user', 'user']")],
        [
            "Split into system messages and the rest.",
            "Start the running total with the cost of the system messages (use `estimate`).",
            "Walk the rest from newest to oldest. Keep a message if it still fits; stop at the first one that doesn't.",
            "Return the system messages followed by the kept ones, back in chronological order.",
        ],
        [
            "the budget includes the system messages' cost",
            "stop at the first message that doesn't fit (don't skip it and keep older ones)",
            "the result is in chronological order",
        ],
        ["TokenBudgetMemory fits the budget"],
        concepts="`reversed`, running totals, `break`, reversing a list",
    ),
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
    md("#### Hints for 4.1a `Memory.add`"),
    hints(
        """
        Every strategy in this module stores messages the same way, so this base `add` is reused by all of them through `super()`.
        The message format is exactly what the API expects, so `get_messages()` can be passed straight to `llm.generate`.
        Optional keys are left out entirely when unused: some servers reject `"tool_calls": null`.
        """,
        """
        - Start with `message = {"role": role, "content": content}`.
        - `if tool_call is not None: message["tool_calls"] = [tool_call]`, and the same idea for `tool_call_id`.
        - `**kwargs` swallows any extra arguments; you don't need to use it.
        """,
        """
        ```
        add(role, content, tool_call, tool_call_id):
            message ← {role: role, content: content}
            if tool_call is given:    message.tool_calls ← [tool_call]
            if tool_call_id is given: message.tool_call_id ← tool_call_id
            append message to self.messages
        ```
        """,
    ),
    md("#### Hints for 4.1b `TrimmingMemory.add`"),
    hints(
        """
        Trimming happens **on write**: after every `add`, the stored list is cut back to size, so `get_messages` (inherited) needs no changes.
        The rule has two parts that must not interfere: system messages are protected, everything else is a sliding window.
        """,
        """
        - `super().add(role, content, **kwargs)` stores it the normal way.
        - Two comprehensions split by `m["role"] == "system"`.
        - `rest[-self.max_messages:]` keeps the last N. Mind the `[-0:]` trap from the 🧪 cell if `max_messages` could be 0.
        """,
        """
        ```
        TrimmingMemory.add(role, content, kwargs):
            store the message using the parent's add
            system ← messages whose role is "system"
            rest   ← all other messages, in order
            self.messages ← system followed by the last max_messages of rest
        ```
        """,
    ),
    md("#### Hints for 4.1c `SummarizationMemory.add`"),
    hints(
        """
        A summary is a **running** compression: each time, the LLM sees the previous summary plus the new turns and writes an updated summary.
        Triggering on assistant messages means a summary is made once per exchange (user question + reply), not twice.
        Note that this costs one extra LLM call per turn: that's the price of long memory.
        """,
        """
        - The old summary: join the contents of messages with role `system` (there's at most one after the first round; empty at the start).
        - The conversation: one `f"{m['role']}: {m['content']}"` line per non-system message, joined with newlines (the last line of the 🧪 cell).
        - `self.PROMPT.format(summary=..., conversation=...)`, then `self.llm.generate([{"role": "user", "content": prompt}]).content`.
        """,
        """
        ```
        SummarizationMemory.add(role, content, kwargs):
            store the message using the parent's add
            if role is not "assistant": return
            summary      ← contents of the system messages, joined (empty if none)
            conversation ← one "role: content" line per non-system message
            prompt       ← PROMPT filled with summary and conversation
            new_summary  ← content of self.llm.generate([ {user: prompt} ])
            self.messages ← [ {system: new_summary} ]
        ```
        """,
    ),
    md("#### Hints for 4.1d `TokenBudgetMemory.get_messages`"),
    hints(
        """
        Unlike trimming, this strategy keeps **everything** stored and decides at read time what to send. Follow the worked example above:
        the system messages are paid for first, then recent messages are added until the next one would overflow the budget.
        """,
        """
        - `used = sum(self.estimate(m) for m in system)`.
        - `for m in reversed(rest):` compute the cost; `if used + cost > self.max_tokens: break`; otherwise add it and append `m` to `kept`.
        - `kept` is newest-first, so return `system + kept[::-1]`.
        """,
        """
        ```
        get_messages():
            system ← system messages;  rest ← the others, in order
            used ← total estimate of system;  kept ← []
            for each message m in rest, newest first:
                if used + estimate(m) > max_tokens: stop
                used ← used + estimate(m);  add m to kept
            return system followed by kept in chronological order
        ```
        """,
    ),
    code('''
    from tiny.memory import Memory, TrimmingMemory, SummarizationMemory, TokenBudgetMemory

    def _mem():
        m = Memory(); m.add("user", "hi"); m.add("assistant", "", tool_call={"id": "1"}); m.add("tool", "ok", tool_call_id="1")
        return expect(m.get_messages(), [{"role": "user", "content": "hi"},
                                         {"role": "assistant", "content": "", "tool_calls": [{"id": "1"}]},
                                         {"role": "tool", "content": "ok", "tool_call_id": "1"}], "stored messages")
    check("Memory stores messages, tool_calls, tool_call_id", _mem,
          hint="tool_calls is a LIST holding the call, and keys you weren't given must be absent (not None).")

    def _trim():
        m = TrimmingMemory(max_messages=2); m.add("system", "S")
        for i in range(5): m.add("user", f"u{i}")
        return expect([x["content"] for x in m.get_messages()], ["S", "u3", "u4"], "contents after 5 user messages with max_messages=2")
    check("TrimmingMemory keeps system + last N", _trim,
          hint="Keep every system message at the front, then only the last max_messages of the others.")

    def _summ():
        fake = ScriptedLLM(["User is Alex, likes tea."])
        m = SummarizationMemory(fake); m.add("user", "I'm Alex and I like tea"); m.add("assistant", "Nice to meet you!")
        return (expect(m.get_messages(), [{"role": "system", "content": "User is Alex, likes tea."}], "messages after the assistant reply")
                and expect("Alex" in fake.calls[0]["messages"][0]["content"], True, "the conversation is in the summarization prompt"))
    check("SummarizationMemory compresses into a system summary", _summ,
          hint="Summarize only when role == 'assistant', and replace ALL messages with one system message.")

    def _budget():
        m = TokenBudgetMemory(max_tokens=12); m.add("system", "S")       # cost 1
        for i in range(5): m.add("user", "x" * 16)                       # cost 5 each
        return expect([x["role"] for x in m.get_messages()], ["system", "user", "user"], "roles sent with max_tokens=12")
    check("TokenBudgetMemory fits the budget", _budget,
          hint="Count the system messages' cost first, then add the newest messages until the next one would go over.")
    '''),
    task_card(
        "4.2", "a conversational `TinyAgent`",
        "Give the agent a memory and a system prompt, so it can hold a multi-turn conversation.",
        [("a = TinyAgent(fake); a.run('My name is Sam'); a.run(\"What's my name?\")",
          "the 2nd LLM call receives roles ['system', 'user', 'assistant', 'user']")],
        [
            "In `__init__`, add the system prompt to memory as a `system` message.",
            "In `run`: start a trajectory run, and add the task to memory as a `user` message.",
            "Call the LLM with **all** the messages memory returns.",
            "Add the reply to memory as an `assistant` message, record it in the trajectory, and return its content.",
        ],
        [
            "the system prompt is added **once**, in `__init__`, not on every run",
            "the second call must contain the first exchange",
        ],
        ["TinyAgent remembers previous turns"],
        concepts="composition (the agent *has* a memory), `memory.get_messages()`",
    ),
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
    hints(
        """
        The agent no longer builds a fresh one-message list each time (M02). Memory is now the single source of truth for "what the model sees".
        Because the agent only talks to the `Memory` interface (`add`, `get_messages`), any strategy you built above plugs in unchanged.
        """,
        """
        - `self.memory.add("system", system_prompt)` in `__init__`, replacing the TODO comment.
        - In `run`: `self.memory.add("user", task)`, then `self.llm.generate(self.memory.get_messages())`.
        - Then `self.memory.add("assistant", response.content)` and `self.trajectory.add(response)`.
        """,
        """
        ```
        __init__: ...existing lines...;  add (system, system_prompt) to memory

        run(task):
            start a new trajectory run for task
            add (user, task) to memory
            response ← self.llm.generate(memory.get_messages())
            add (assistant, response.content) to memory
            record response in the trajectory
            return response.content
        ```
        """,
    ),
    code('''
    from tiny.agent import TinyAgent

    def _conv():
        fake = ScriptedLLM(["Hi Sam!", "Your name is Sam."])
        a = TinyAgent(fake); a.run("My name is Sam"); a.run("What's my name?")
        sent = fake.calls[1]["messages"]
        return (expect([m["role"] for m in sent], ["system", "user", "assistant", "user"], "roles in the 2nd call")
                and expect(sent[1]["content"], "My name is Sam", "the first user message"))
    check("TinyAgent remembers previous turns", _conv,
          hint="Did you store the assistant's reply in memory after each call? Is the system prompt added only once, in __init__?")
    '''),
    md("""
    ### 🔬 Live: watch a trimming agent forget
    With `max_messages=2` the agent only sees its system prompt plus the last two messages. *What to look for:*
    - By the third question, the turn with the favourite number has been trimmed away. Does the model admit it doesn't know, or does it guess (hallucinate)?
    - Change it to `Memory()` and re-run: now it should remember. Then try `TokenBudgetMemory(max_tokens=40)`: which turns survive?
    """),
    code('''
    def _live():
        from tiny.llm import LLM
        a = TinyAgent(LLM(**llm_config()), memory=TrimmingMemory(max_messages=2))
        for q in ["My favourite number is 7.", "I live in Chennai.", "What's my favourite number?"]:
            print("👤", q, "\\n🤖", a.run(q))
    live(_live)  # with max_messages=2 the agent should FORGET the number. Try Memory() too.
    '''),
    takeaways(
        [
            "LLMs are stateless: memory is the set of messages **you** choose to send each call.",
            "Full history is perfect but grows without limit; trimming is cheap but forgets suddenly; summaries last longer but lose detail; a token budget uses the context well.",
            "System messages are never trimmed.",
            "An assistant `tool_calls` message and its `tool` results must stay together when trimming.",
            "Because the agent only uses `add` / `get_messages`, memory strategies are interchangeable.",
        ],
        {
            "Short-term memory": "the conversation (and working state) sent with each call",
            "Sliding window": "keeping only the last N messages",
            "Running summary": "a summary updated each turn from the previous summary plus the new messages",
            "Token budget": "a limit on how many (estimated) tokens of history to send",
            "Stateless": "the model keeps nothing between calls; the client resends what it needs",
        },
        [
            "Explain why an agent needs memory code at all",
            "Implement window, summary and token-budget memory strategies",
            "Pick a memory strategy for a given conversation length and budget",
            "Make an agent hold a multi-turn conversation",
        ],
    ),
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
    "M05", "Long-Term Memory & RAG", "Ch4 · Memory (long-term)", 90,
    [
        "Turn text into vectors with an embedding model",
        "Implement cosine similarity and a tiny in-memory `VectorStore`",
        "Chunk documents with overlap",
        "Build `RAGMemory`: retrieve relevant chunks and put them into the prompt",
        "🆕 Diversify results with Maximal Marginal Relevance (MMR)",
    ],
    [
        f"Book Ch4 · reference: [{REF}/chapter04/chapter04_long_term_memory.ipynb]({REF}/chapter04/chapter04_long_term_memory.ipynb)",
        "Lewis et al. 2020, *Retrieval-Augmented Generation* ([arXiv:2005.11401](https://arxiv.org/abs/2005.11401)) · research note [docs/research/retrieval-mmr.md](../docs/research/retrieval-mmr.md)",
        "Ollama's [OpenAI compatibility](https://docs.ollama.com/api/openai-compatibility) page, `/v1/embeddings` section (checked 2026-12-21)",
    ],
    "Long-term memory · Embeddings & vector search · RAG · Episodic vs semantic memory · User profile storage",
) + [
    md("""
    ## 🧠 Concept: memory that outlives the conversation

    ### Why this matters
    Short-term memory (M04) is limited by the context window and disappears when the session ends. But agents need to know things that
    were never said in the chat: your company's docs, last week's conversation, a user's preferences. You can't paste all of that into every prompt.
    **Retrieval** solves it: store knowledge outside the model, and for each question fetch only the few pieces that matter.

    ### An analogy
    A **librarian** with an index of *meanings*. You ask "when can I deploy?"; the librarian doesn't look for the word "deploy",
    but for passages *about* deployment timing, and hands you the three best before you answer. Embeddings are the index, cosine similarity is
    how the librarian measures "about the same thing", and RAG is reading those passages right before answering.

    ### The RAG pipeline
    ```
     INDEXING (once)                                    QUERY (every user message)
     ───────────────                                    ──────────────────────────
     documents                                          "Can I ship on Dec 24?"
        │ chunk_text (size, overlap)                          │ embed
        ▼                                                     ▼
     chunks ──embed──► vectors ──► VectorStore ◄──search── query vector
                                       │ top-k by cosine (or MMR 🆕)
                                       ▼
                         "Use the context to answer.
                          Context:
                          - Production deploys are frozen from Dec 20 to Jan 3.
                          Question: Can I ship on Dec 24?"   ──► LLM ──► "No, there's a freeze…"
    ```

    ### Key ideas
    - **Embedding:** a list of numbers (a vector) that captures meaning. Similar texts get nearby vectors.
    - **Cosine similarity:** `a·b / (|a||b|)`, from -1 to 1: the angle between two vectors, ignoring their length. The standard "how close in meaning".
    - **Chunking:** documents are split into overlapping pieces, so each embedding is focused and fits the embedding model. The overlap keeps a sentence cut at a boundary readable in at least one chunk.
    - **RAG (Retrieval-Augmented Generation):** *retrieve* the top-k chunks for the query and *augment* the prompt with them (Lewis et al. 2020).
    - **Semantic memory** = facts and knowledge (RAG over documents). **Episodic memory** = past experiences (e.g. embed past conversations or trajectories and recall similar ones). The terms come from cognitive science and are used this way in the CoALA framework (Sumers et al. 2023).

    Production systems use a vector database (FAISS, Chroma, pgvector…) with approximate search for speed, but underneath it's this same maths.

    ### Worked example 1: cosine similarity by hand
    | a | b | a·b | abs(a) · abs(b) | cosine | meaning |
    |---|---|---|---|---|---|
    | [1, 2] | [2, 4] | 10 | 2.236 × 4.472 = 10 | **1.0** | same direction (length doesn't matter) |
    | [1, 0] | [0, 1] | 0 | 1 × 1 = 1 | **0.0** | unrelated |
    | [1, 1] | [1, 0] | 1 | 1.414 × 1 = 1.414 | **0.707** | partly similar |

    ### Worked example 2: chunking with overlap
    `chunk_text("abcdefghij", size=4, overlap=2)`, so step = 4 − 2 = 2:
    ```
    start 0: "abcd"
    start 2:   "cdef"
    start 4:     "efgh"
    start 6:       "ghij"   ← reaches the end of the text (6 + 4 ≥ 10): stop here
    ```
    Without the stop rule, start 8 would add a redundant `"ij"` that's already inside `"ghij"`.

    ### Common misconceptions
    - **"Embeddings understand the text like the LLM does."** They compress it into one vector; nuance (negation, numbers, dates) is easily lost. That's why retrieval quality must be tested.
    - **"Bigger chunks are always better: more context."** Large chunks mix topics and blur the embedding; tiny chunks lose context. Chunk size is a tuning knob.
    - **"RAG stops hallucination."** It reduces it when the right chunk is retrieved. If retrieval misses, the model may still answer confidently.
    - **"You need a vector database to do RAG."** For a few thousand chunks, a Python list and cosine similarity (what you'll build) is fine.

    > 📚 Sources: book Ch4 (long-term memory); Lewis et al. 2020 [arXiv:2005.11401](https://arxiv.org/abs/2005.11401); Sumers et al. 2023, *CoALA* [arXiv:2309.02427](https://arxiv.org/abs/2309.02427);
    > [Ollama OpenAI compatibility](https://docs.ollama.com/api/openai-compatibility) (`/v1/embeddings` supports `model` and `input`) and the [OpenAI embeddings reference](https://developers.openai.com/api/reference/resources/embeddings/methods/create)
    > (response: `data[0].embedding`). Checked 2026-12-21.
    """),
    md("""
    ### 🧪 Try it first: vectors in plain Python, and the fake embedder
    Run this. `zip` pairs up two lists, `math.sqrt` takes a square root, and `range` can step. `FakeEmbedder` (used by the checks) turns
    text into 26 letter counts, so texts with similar letters get similar vectors. It's no good for meaning, but deterministic and offline.
    """),
    code('''
    import math
    from _support import FakeEmbedder

    a, b = [1, 2, 3], [4, 5, 6]
    print(list(zip(a, b)))                       # [(1, 4), (2, 5), (3, 6)]
    print(sum(x for x in a), math.sqrt(16))      # 6 4.0

    print(list(range(0, 10, 3)))                 # [0, 3, 6, 9]: start, stop, step
    print("abcdef"[4:4 + 10])                    # 'ef': slicing past the end is safe

    pairs = [("x", 0.2), ("y", 0.9), ("z", 0.5)]
    print(sorted(pairs, key=lambda p: p[1], reverse=True)[:2])   # top 2 by score

    v = FakeEmbedder().embed("apple")
    print(len(v), [round(x) for x in v[:5]])     # 26 numbers: counts of a, b, c, d, e ...
    '''),
    task_card(
        "5.1", "`EmbeddingModel.embed` (live only)",
        "Call the server's OpenAI-compatible embeddings endpoint and return the vector.",
        [("EmbeddingModel('nomic-embed-text').embed('hello')", "a list of floats (768 numbers for nomic-embed-text)")],
        [
            "Build a POST request to `{base_url}/embeddings` with a JSON body holding `model` and `input`.",
            "Send it, decode the JSON response.",
            "Return the embedding of the first item in `data`.",
        ],
        [
            "no offline check: the live cell at the end uses it (skipped automatically if no server is running)",
            "if you get `HTTPError 404`, pull the model first: `ollama pull nomic-embed-text`",
        ],
        ["none offline: the live cell at the end"],
        concepts="the same `urllib.request` pattern as M00's `chat`",
    ),
    task_card(
        "5.2", "`cosine`",
        "Compute the cosine similarity of two vectors in pure Python.",
        [("cosine([1, 2, 3], [1, 2, 3])", "1.0"), ("cosine([1, 0], [0, 1])", "0.0")],
        [
            "Multiply the vectors element by element and add up the products (the dot product).",
            "Compute each vector's length: the square root of the sum of its squares.",
            "Divide the dot product by the product of the lengths.",
            "If either length is 0, return 0.0 instead of dividing by zero.",
        ],
        ["floating-point results are compared with a small tolerance, not `==`"],
        ["cosine identical = 1", "cosine orthogonal = 0"],
        concepts="`zip`, `sum`, `math.sqrt`, generator expressions",
    ),
    task_card(
        "5.3", "`chunk_text`",
        "Split a text into fixed-size, overlapping chunks.",
        [("chunk_text('abcdefghij', size=4, overlap=2)", "['abcd', 'cdef', 'efgh', 'ghij']"),
         ("chunk_text('abc', size=2, overlap=2)", "raises ValueError")],
        [
            "If the overlap is not smaller than the size, raise `ValueError` (the step would be zero or negative).",
            "The step between chunk starts is `size - overlap`.",
            "From each start, take `size` characters.",
            "Stop after the first chunk that reaches the end of the text.",
        ],
        [
            "no extra trailing chunk once the end has been reached",
            "`overlap >= size` raises `ValueError`",
        ],
        ["chunk_text overlaps", "chunk_text rejects overlap >= size"],
        concepts="`range(start, stop, step)`, slicing, `raise ValueError(...)`, `break`",
    ),
    task_card(
        "5.4", "`VectorStore.add` and `VectorStore.search`",
        "Store texts with their vectors, and return the most similar texts for a query.",
        [("add(['zzzz zzz', 'apple banana', 'aaa bbb']); search('banana apple', k=2)", "[('apple banana', 0.9…), (…)], best first")],
        [
            "`add`: for each text, store the text and its embedding, keeping the two lists in the same order.",
            "`search`: embed the query.",
            "Score every stored text by cosine similarity between the query vector and its vector.",
            "Sort by score, best first, and return the top `k` as `(text, score)` pairs.",
        ],
        [
            "exactly `k` results (when there are at least `k` texts)",
            "sorted best first",
        ],
        ["VectorStore ranks by similarity"],
        concepts="parallel lists, `zip`, `sorted(..., key=..., reverse=True)`",
    ),
    task_card(
        "5.5", "`RAGMemory.add`",
        "A memory that, for every user message, retrieves context and stores the augmented message instead.",
        [("add('user', 'where is the wifi password?')", "stored content contains the retrieved 'red binder' sentence"),
         ("add('assistant', 'x')", "stored unchanged: 'x'")],
        [
            "If the role is `user`: search the store with the message (top `self.k`).",
            "Build the context: one `- text` line per result.",
            "Fill `TEMPLATE` with the context and the original question; that becomes the content.",
            "In every case, store the (possibly augmented) message with the parent class's `add`.",
        ],
        ["only **user** messages are augmented; assistant messages are stored as they are"],
        ["RAGMemory augments only user messages"],
        concepts="inheritance and `super().add`, `str.format`, `str.join`",
    ),
    md("""
    The cell below holds all of `tiny/rag.py`. Fill in exercises 5.1–5.5 now. `search_mmr` and `mmr` are for the 🆕 MMR section further down;
    they show ❌ until then.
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
    md("#### Hints for 5.1 `EmbeddingModel.embed`"),
    hints(
        """
        Embedding is just another HTTP call to the same server you used in M00, at a different path, with a different body and response shape.
        Embedding models are separate, small models (e.g. `nomic-embed-text`): your chat model doesn't produce embeddings.
        """,
        """
        - Same recipe as M00: `json.dumps(body).encode()`, `urllib.request.Request(url, data=..., headers={"Content-Type": "application/json"})`, `urlopen`.
        - The response looks like `{"data": [{"embedding": [0.01, -0.2, ...], "index": 0}], "model": ...}`.
        """,
        """
        ```
        embed(text):
            request ← POST to base_url + "/embeddings", JSON body {model: self.model, input: text}
            response ← JSON decoded from sending request
            return response.data[0].embedding
        ```
        """,
    ),
    md("#### Hints for 5.2 `cosine`"),
    hints(
        """
        Cosine similarity measures the **angle** between two vectors and ignores their length, which is what you want for meaning:
        a long document and a short one about the same topic should still match. Work through worked example 1 by hand once.
        """,
        """
        - Dot product: `sum(x * y for x, y in zip(a, b))`.
        - Length: `math.sqrt(sum(x * x for x in a))`. You'll need `import math` at the top of the cell.
        - Guard the division: return `0.0` when a length is zero.
        """,
        """
        ```
        cosine(a, b):
            dot   ← sum of a[i] * b[i]
            len_a ← square root of the sum of a[i]²;   len_b ← the same for b
            if len_a or len_b is 0: return 0.0
            return dot / (len_a * len_b)
        ```
        """,
    ),
    md("#### Hints for 5.3 `chunk_text`"),
    hints(
        """
        Overlap means each chunk starts `size - overlap` characters after the previous one, so consecutive chunks share a strip of text.
        The subtle part is when to stop: once a chunk reaches the end, any later chunk would lie entirely inside it (see worked example 2).
        """,
        """
        - Validate first: `if overlap >= size: raise ValueError("...")`.
        - `for start in range(0, len(text), step):` gives the starts; `text[start:start + size]` is the chunk (slicing past the end is safe).
        - `if start + size >= len(text): break` after appending.
        """,
        """
        ```
        chunk_text(text, size, overlap):
            if overlap ≥ size: raise ValueError
            step ← size − overlap;  chunks ← []
            for start = 0, step, 2·step, … while start < length of text:
                append text[start : start + size] to chunks
                if start + size ≥ length of text: stop
            return chunks
        ```
        """,
    ),
    md("#### Hints for 5.4 `VectorStore.add` / `search`"),
    hints(
        """
        A vector store is two parallel lists: position *i* in `texts` matches position *i* in `vectors`. Embedding happens once, at `add` time
        (the slow, costly part); `search` only embeds the query and compares. Real vector databases add indexing so they don't compare against every vector.
        """,
        """
        - `add`: loop over the texts, appending to both lists.
        - `search`: `q = self.embedder.embed(query)`, then `[(t, cosine(q, v)) for t, v in zip(self.texts, self.vectors)]`.
        - `sorted(scored, key=lambda p: p[1], reverse=True)[:k]`.
        """,
        """
        ```
        add(texts):
            for each text t: append t to self.texts and embed(t) to self.vectors

        search(query, k):
            q ← embed(query)
            scored ← (text, cosine(q, vector)) for each stored pair
            return the k pairs with the highest score, best first
        ```
        """,
    ),
    md("#### Hints for 5.5 `RAGMemory.add`"),
    hints(
        """
        RAG as a memory strategy means retrieval happens **automatically** on every user message: the agent doesn't decide to look things up.
        (M06+ shows the alternative: retrieval as a tool the agent chooses to call.) Since it's a `Memory`, the M04 agent uses it with no changes.
        """,
        """
        - `self.store.search(content, k=self.k)` returns `(text, score)` pairs; the TODO comment shows how to build the context lines.
        - `content = self.TEMPLATE.format(context=context, question=content)`.
        - Call `super().add(role, content, **kwargs)` **after** the `if`, so every role is stored.
        """,
        """
        ```
        RAGMemory.add(role, content, kwargs):
            if role is "user":
                results ← store.search(content, k = self.k)
                context ← one line "- <text>" per result, joined with newlines
                content ← TEMPLATE filled with context and question = content
            store (role, content) using the parent's add
        ```
        """,
    ),
    code('''
    from _support import FakeEmbedder
    from tiny.rag import cosine, chunk_text, VectorStore, RAGMemory

    def _close(actual, target, what):
        return expect(abs(actual - target) < 1e-9, True, f"{what} ≈ {target} (got {actual!r})")

    check("cosine identical = 1", lambda: _close(cosine([1, 2, 3], [1, 2, 3]), 1, "cosine([1, 2, 3], [1, 2, 3])"))
    check("cosine orthogonal = 0", lambda: _close(abs(cosine([1, 0], [0, 1])), 0, "abs(cosine([1, 0], [0, 1]))"),
          hint="Divide the dot product by the product of the two lengths (square roots of the sums of squares).")
    check("chunk_text overlaps", lambda: expect(chunk_text("abcdefghij", size=4, overlap=2), ["abcd", "cdef", "efgh", "ghij"],
                                                "chunk_text('abcdefghij', size=4, overlap=2)"),
          hint="Step = size - overlap; stop after the first chunk that reaches the end (no trailing 'ij').")

    def _bad_overlap():
        for overlap in (2, 3):            # equal AND larger: a negative step would silently return []
            try:
                chunk_text("abc", size=2, overlap=overlap)
                return False
            except ValueError:
                pass
        return True
    check("chunk_text rejects overlap >= size", _bad_overlap,
          hint="Raise ValueError before chunking when overlap >= size: the step (size - overlap) would be zero or negative.")

    def _store():
        s = VectorStore(FakeEmbedder()); s.add(["zzzz zzz", "apple banana", "aaa bbb"])
        res = s.search("banana apple", k=2)
        return (expect(res[0][0], "apple banana", "best match")
                and expect(len(res), 2, "number of results with k=2")
                and expect(res[0][1] >= res[1][1], True, f"sorted best first (scores {[round(r[1], 3) for r in res]})"))
    check("VectorStore ranks by similarity", _store,
          hint="Sort by score with reverse=True, then take the first k.")

    def _rag():
        s = VectorStore(FakeEmbedder()); s.add(["The office wifi password is in the red binder."])
        m = RAGMemory(s, k=1); m.add("user", "where is the wifi password?"); m.add("assistant", "x")
        return (expect("red binder" in m.get_messages()[0]["content"], True, "the user message contains the retrieved context")
                and expect(m.get_messages()[1]["content"], "x", "the assistant message (unchanged)"))
    check("RAGMemory augments only user messages", _rag,
          hint="Augment only when role == 'user', but call super().add for every role.")
    '''),
    md("""
    ## 🆕 Diverse retrieval: Maximal Marginal Relevance (MMR)

    ### Why
    Top-k by similarity often returns **near-duplicates** (the same paragraph from three versions of a doc). That wastes the context window and
    hides the second-best *different* piece of information. **MMR** picks each next result by trading *relevance to the query* against
    *similarity to what's already picked*:

    `score(d) = λ · sim(q, d) − (1 − λ) · max_{s ∈ selected} sim(d, s)`

    λ = 1 is plain top-k; a lower λ gives more diversity. Most vector stores offer it as a search option. Source: [docs/research/retrieval-mmr.md](../docs/research/retrieval-mmr.md)
    (Carbonell & Goldstein, SIGIR 1998, verified 2026-12-17).

    ### Worked example (the same data as the check)
    Query `q = [1, 0]`; docs `d0 = [1, 0]`, `d1 = [0.99, 0.14]` (a near-duplicate of d0), `d2 = [0.7, 0.7]`. λ = 0.3.

    | Round | Candidate | sim(q, d) | max sim to selected | 0.3·sim − 0.7·max | |
    |---|---|---|---|---|---|
    | 1 | d0 | 1.000 | 0 (nothing selected) | **0.300** | ← pick d0 |
    | 1 | d1 | 0.990 | 0 | 0.297 | |
    | 1 | d2 | 0.707 | 0 | 0.212 | |
    | 2 | d1 | 0.990 | sim(d1, d0) = 0.990 | −0.396 | |
    | 2 | d2 | 0.707 | sim(d2, d0) = 0.707 | **−0.283** | ← pick d2 |

    Result `[0, 2]`: d1 was skipped because it adds almost nothing new. With λ = 1 the redundancy term vanishes and you get plain top-k: `[0, 1]`.

    ### `search_mmr`: two stages
    ```
    all texts ──cosine top fetch_k──► candidates (relevant) ──mmr(k, λ)──► k results (relevant AND diverse)
    ```
    Fetching a shortlist first keeps MMR cheap (it compares candidates with each other) and keeps irrelevant texts out.

    ### Common misconceptions
    - **"Diversity always helps."** If the answer genuinely needs several similar passages (e.g. all the steps of one procedure), a low λ can push some out.
    - **"MMR replaces relevance."** No: with a sensible λ, relevance still dominates; diversity only breaks near-ties.
    """),
    md("""
    ### 🧪 Try it first: `max(..., default=...)` and tie-breaking keys
    Run this. Two tools for `mmr`: `max` over an empty sequence needs a `default`, and a **tuple key** like `(score, -index)` breaks ties in favour of the lowest index.
    """),
    code('''
    print(max([], default=0.0))                    # 0.0 instead of a ValueError
    print(max((x * 2 for x in [1, 5, 3]), default=0.0))

    scores = {0: 0.5, 1: 0.9, 2: 0.9}
    print(max(scores, key=lambda i: scores[i]))            # 1: max keeps the first of equal scores in iteration order
    print(max(scores, key=lambda i: (scores[i], -i)))      # 1: explicit tie-break, the lowest index wins

    remaining = [0, 1, 2]; remaining.remove(1); print(remaining)   # [0, 2]
    '''),
    task_card(
        "5.6", "🆕 `mmr` and `VectorStore.search_mmr`",
        "Pick results that are relevant **and** different from each other.",
        [("mmr(Q, DOCS_V, k=2, lambda_=1.0)", "[0, 1]"),
         ("mmr(Q, DOCS_V, k=2, lambda_=0.3)", "[0, 2]"),
         ("mmr(Q, DOCS_V, k=10)", "all 3 indices, each once"),
         ("search_mmr('apple banana', k=2, fetch_k=3, lambda_=0.3)", "['apple banana', 'cherry apple']")],
        [
            "`mmr`: start with nothing selected and every index remaining.",
            "While fewer than `k` are selected and some remain: score each remaining doc with the formula (the redundancy term is 0 when nothing is selected).",
            "Move the best-scoring index (lowest index on ties) from remaining to selected.",
            "Return the selected indices in the order picked.",
            "`search_mmr`: embed the query, take the `fetch_k` most similar stored texts, run `mmr` on their vectors, and map the picked positions back to texts.",
        ],
        [
            "never pick the same index twice, and stop when the documents run out (even if `k` is larger)",
            "`mmr` returns positions in the list it was **given**: in `search_mmr` that's the shortlist, not the whole store",
        ],
        ["mmr with lambda=1 is plain top-k", "mmr prefers diversity at low lambda", "mmr never repeats and stops at len(docs)", "search_mmr skips the near-duplicate"],
        concepts="greedy selection loops, `max(..., key=..., default=...)`, index bookkeeping",
    ),
    md("#### Hints for 5.6 `mmr` / `search_mmr`"),
    hints(
        """
        MMR is **greedy**: it never reconsiders a pick, it only asks "given what I already have, which document adds the most?"
        That's why the score of a candidate changes from round to round (the redundancy term grows as more is selected). Follow the worked-example table.
        """,
        """
        - Keep two lists, `selected` and `remaining`; loop `while remaining and len(selected) < k`.
        - Redundancy: `max((cosine(doc_vecs[i], doc_vecs[s]) for s in selected), default=0.0)`.
        - Pick with `max(remaining, key=lambda i: (score(i), -i))`, then move it across.
        - In `search_mmr`, keep the shortlist as a list of **store indices**, so `mmr`'s picks (positions in the shortlist) can be mapped back: `self.texts[shortlist[j]]`.
        """,
        """
        ```
        mmr(q, docs, k, λ):
            selected ← [];  remaining ← all indices of docs
            while remaining is not empty and size of selected < k:
                for each i in remaining:
                    redundancy(i) ← highest cosine(docs[i], docs[s]) over s in selected, or 0 if none
                    score(i) ← λ · cosine(q, docs[i]) − (1 − λ) · redundancy(i)
                best ← the i with the highest score (lowest i on ties)
                move best from remaining to selected
            return selected

        search_mmr(query, k, fetch_k, λ):
            q ← embed(query)
            shortlist ← indices of the fetch_k stored vectors most similar to q
            picks ← mmr(q, [vectors of shortlist], k, λ)
            return [ text of shortlist[j] for j in picks ]
        ```
        """,
    ),
    code('''
    from tiny.rag import mmr

    Q = [1.0, 0.0]
    DOCS_V = [[1.0, 0.0], [0.99, 0.14], [0.7, 0.7]]     # doc 1 is a near-duplicate of doc 0
    check("mmr with lambda=1 is plain top-k", lambda: expect(mmr(Q, DOCS_V, k=2, lambda_=1.0), [0, 1], "mmr(Q, DOCS_V, k=2, lambda_=1.0)"))
    check("mmr prefers diversity at low lambda", lambda: expect(mmr(Q, DOCS_V, k=2, lambda_=0.3), [0, 2], "mmr(Q, DOCS_V, k=2, lambda_=0.3)"),
          hint="The redundancy term is the MAX similarity to the already selected docs, weighted by (1 - lambda_). Recheck the worked example.")
    check("mmr never repeats and stops at len(docs)", lambda: expect(sorted(mmr(Q, DOCS_V, k=10)), [0, 1, 2], "sorted(mmr(Q, DOCS_V, k=10))"),
          hint="Remove each pick from the remaining candidates, and stop the loop when none remain.")

    def _search_mmr():
        s = VectorStore(FakeEmbedder()); s.add(["apple banana", "apple banana!", "cherry apple", "zzzz"])
        top, div = [t for t, _ in s.search("apple banana", k=2)], s.search_mmr("apple banana", k=2, fetch_k=3, lambda_=0.3)
        return (expect(top, ["apple banana", "apple banana!"], "plain search top-2")
                and expect(div, ["apple banana", "cherry apple"], "search_mmr top-2"))
    check("search_mmr skips the near-duplicate", _search_mmr,
          hint="mmr returns positions in the shortlist you passed it; map them back to texts through the shortlist.")
    '''),
    md("""
    ### 🔬 Live: real embeddings and a RAG agent
    Needs your chat model **and** an embedding model (`EMBED_MODEL` in `.env`, default `nomic-embed-text`). *What to look for:*
    - Does `store.search("when can I deploy?")` put the deploy-freeze sentence first? Now try "is there a code freeze over the holidays?", which shares almost no words with it. If it still ranks first, that's semantic search.
    - Are the similarity scores close together or far apart? Real embeddings rarely give exactly 0 or 1.
    - Does the agent's answer mention the freeze? Try a question none of the docs answer: does the model say so, or make something up?
    - Try `store.search_mmr(...)` on the same query and compare.
    """),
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
    takeaways(
        [
            "Long-term memory lives **outside** the model; retrieval brings the relevant pieces into the prompt when needed.",
            "Embeddings map text to vectors; cosine similarity compares their direction, ignoring length.",
            "Chunk with overlap, and treat chunk size as a tuning knob.",
            "RAG = retrieve top-k, then augment the prompt. It reduces hallucination only when retrieval finds the right chunk.",
            "🆕 MMR trades relevance against redundancy, so the context isn't filled with near-duplicates.",
            "Semantic memory stores facts; episodic memory stores experiences. Both can use the same vector machinery.",
        ],
        {
            "Embedding": "a vector of numbers representing a text's meaning",
            "Cosine similarity": "the dot product divided by the product of the lengths; 1 = same direction, 0 = unrelated",
            "Chunk": "a piece of a document small enough to embed and retrieve on its own",
            "Vector store": "a collection of (text, vector) pairs searchable by similarity",
            "RAG": "Retrieval-Augmented Generation: retrieve relevant text, put it in the prompt, then generate",
            "MMR": "Maximal Marginal Relevance: greedy re-ranking that balances relevance and diversity",
            "Semantic vs episodic memory": "facts and knowledge vs records of past experiences",
        },
        [
            "Compute cosine similarity and explain what it measures",
            "Chunk a document and justify the size and overlap",
            "Build and search a small vector store",
            "Add retrieval to an agent as a memory strategy",
            "Re-rank results for diversity with MMR",
        ],
    ),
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
