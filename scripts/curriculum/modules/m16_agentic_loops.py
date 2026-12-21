"""M16 · Agentic Loop Patterns. Research: docs/research/agentic-loops.md (verified 2026-12-17; facts re-checked 2026-12-21).

Run:  uv run python scripts/curriculum/modules/m16_agentic_loops.py [--force]
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nbtools import code, footer, header, hints, md, takeaways, task_card, write_notebook  # noqa: E402

cells = header(
    "M16", "Agentic Loop Patterns (Production & Research)", "beyond the book · Ch6/Ch8 extended", 120,
    [
        "Tell the main **production** loops apart and know when to use each: ReAct, Plan-and-Execute with replanning, "
        "Evaluator-Optimizer, Orchestrator-Worker, state-machine/graph loops, event-driven background loops",
        "Build the core of each production loop yourself, offline-tested",
        "Understand the influential **research** loops (Reflexion, CodeAct, ReWOO, ToT/LATS, Voyager, CoALA, "
        "System-2 test-time compute, Darwin Gödel Machine), and implement simplified versions of five of them",
        "Weigh the trade-offs: control, cost, latency, failure handling",
    ],
    [
        "[docs/research/agentic-loops.md](../docs/research/agentic-loops.md): verified summary with links to every paper",
        "Your M09 (ReAct, PlanAndSolve, Reflexion) and M12 (orchestrator) code: this module builds on it",
    ],
    "Agent architectures · Planner-executor · DAG agents · Tree-of-Thought · Human in the loop",
) + [
    md("""
    ## 🧠 The big picture

    Every agent is a loop, but loops differ in **who decides the next step** and **when they stop**:

    | Loop | Who picks the next step | Stops when | Built here |
    |---|---|---|---|
    | ReAct | the LLM, every step | final answer / max steps | M09 |
    | Plan-and-Execute (+replan) | a plan made up front; replan only on failure | plan done | **16.1** |
    | Evaluator-Optimizer | fixed: generate → evaluate → revise | score ≥ threshold / max rounds | **16.2** |
    | Orchestrator-Worker | a supervisor LLM delegates | supervisor answers | M12 |
    | State machine / graph | **your code** (edges), LLMs only inside nodes | END node / interrupt / max steps | **16.3** |
    | Event-driven / background | a clock or event wakes it | condition met / timeout | **16.4** |
    | Reflexion (cross-trial) | retry whole attempts with self-critique memory | success / max trials | **16.5** |
    | CodeAct | the LLM writes *code* as its action | no more code / max steps | **16.6** |
    | ReWOO | one up-front tool plan with variables | plan executed (exactly 2 LLM calls) | **16.7** |
    | ToT / LATS | a search algorithm over candidate thoughts/actions | budget / goal reached | **16.8** |
    | Voyager | curriculum: propose → code → verify → save skill | open-ended | **16.9** |

    **Production rule of thumb:** use the *least* autonomy that solves the task. Deterministic graph > plan-execute > ReAct > open-ended search.

    ### Why it matters
    "Agent" isn't one design. A support-ticket workflow, a coding agent and a research assistant need different loops, and picking the wrong one
    shows up as cost (too many LLM calls), drift (the model wanders off the task) or fragility (no way to resume or ask a human).
    Every loop below answers the same three questions differently:

    ```
                       ┌──────────── who decides the next step?  (LLM · plan · your code · a search algorithm)
                       ▼
    state ──► decide ──► act ──► observe ──► stop? ──no──┐
      ▲                                       │ yes       │
      │                                       ▼           │
      │                                    result         │
      └──────────────── what is remembered between steps? ┘   (messages · plan + results · checkpoints · lessons · skills)
    ```

    **Analogy:** ways of getting across a city. ReAct is walking and deciding at every corner. Plan-and-Execute is planning the route first and
    only re-routing when a road is closed. A graph loop is a tram on fixed rails with a few switches. Tree search is trying several routes on the map before leaving.

    ### Common misconceptions
    - **"More autonomy is more advanced, so it's better."** In production, the most reliable systems use the least autonomy that works. Search loops cost many rollouts per query.
    - **"Frameworks invented these loops."** Each loop here comes from a paper or a simple engineering pattern. You'll build the core of each one in a few dozen lines.
    - **"A loop without a cap is fine because the model will say it's done."** Every loop needs a hard stop (max steps, max rounds, timeout). Models do get stuck.

    ### How this notebook works
    The `tiny/loops.py` cell below holds **13 exercises**. Don't fill them all in at once. Each section explains one loop, gives you 🛠️ task cards,
    then runs the ✅ checks for that section only. Fill in the function in the `tiny/loops.py` cell, re-run that cell, then run the section's checks
    (autoreload picks up the change). The checks use `ScriptedLLM` and your M02 `tiny/llm.py`, so no server is needed.

    > 📚 Sources: every paper is linked in [docs/research/agentic-loops.md](../docs/research/agentic-loops.md) (verified 2026-12-17); Claude Code facts re-checked 2026-12-21.
    """),
    md("## Part A · Production loops"),
    md("""
    ### 16.1 Plan-and-Execute with replanning

    A **planner** writes a numbered plan once. An **executor** runs the steps one by one. If a step fails, a **replanner**
    rewrites *only the remaining steps* given the error. A **solver** writes the final answer from the step results.
    Compared with ReAct, the model doesn't re-decide strategy at every step, so there's less drift, and independent steps could run in parallel.

    **Why it matters:** long tasks (a 10-step data migration, a report built from several sources) drift under ReAct because the model re-thinks
    the whole strategy after every observation. A plan also makes the agent's intent visible *before* it acts, which is easy to review or log.

    **Analogy:** a recipe. You read it once and cook step by step. Only when you discover you're out of eggs do you rethink the *rest* of the recipe;
    you don't start again from scratch.

    ```
    task ─► PLANNER (1 LLM call) ─► [step 1, step 2, step 3]
                                        │
                    ┌───────────────────┘
                    ▼
               execute step ──ok──► record (step, result) ──► next step ──► … ──► SOLVER (1 LLM call) ─► answer
                    │
                  error ──► REPLANNER (1 LLM call: task + done so far + error) ─► NEW remaining steps
                            (after max_replans errors: re-raise)
    ```

    #### Worked trace (this is the scenario the check runs)
    | # | What happens | LLM calls so far |
    |---|---|---|
    | 1 | planner replies `1. fetch data` / `2. parse data` → plan = `["fetch data", "parse data"]` | 1 |
    | 2 | execute `fetch data` → `"ok:fetch data"`, recorded | 1 |
    | 3 | execute `parse data` → raises `ValueError("bad format")`; replans 0 < 2, so ask the replanner (its prompt contains `bad format`) | 2 |
    | 4 | replanner replies `1. parse data with fallback` → this **replaces** the remaining steps | 2 |
    | 5 | execute `parse data with fallback` → recorded | 2 |
    | 6 | solver prompt lists both results → `"All done: 42"` | 3 |

    Result: `plan` is still the **first** plan, `results` has two entries (the failed step isn't recorded), `replans` is 1.

    #### Common misconceptions
    - **"Replanning means starting over."** Only the *remaining* work is replanned; finished results are kept and shown to the replanner.
    - **"Plan-and-Execute is the same as M03's Plan-and-Solve."** Plan-and-Solve is a zero-shot *prompting* method with no tools. Plan-and-Execute is an agent loop with an executor and replanning.
    """),
    code('''
    %%writefile tiny/loops.py
    """Agentic loop patterns (M16)."""
    import copy
    import re
    import time
    from typing import Any, Callable

    # ----------------------------------------------------------------- 16.1 Plan-and-Execute
    PLAN_PROMPT = "Make a short numbered plan (one step per line, '1. ...') for this task:\\n{task}"
    REPLAN_PROMPT = ("Task: {task}\\nDone so far:\\n{done}\\nStep '{step}' failed with: {error}\\n"
                     "Write a new numbered plan for the REMAINING work only.")
    SOLVE_PROMPT = "Task: {task}\\nStep results:\\n{done}\\nWrite the final answer."


    def parse_plan(text: str) -> list[str]:
        """Lines like '1. do x' or '2) do y' → ["do x", "do y"]. Ignore other lines."""
        # TODO (hint: re.match(r"\\s*\\d+[.)]\\s+(.*)", line))
        raise NotImplementedError


    class PlanExecute:
        def __init__(self, llm, execute_step: Callable[[str, list], str], max_replans: int = 2):
            """execute_step(step, results_so_far) -> result string (may raise)."""
            self.llm, self.execute_step, self.max_replans = llm, execute_step, max_replans

        def run(self, task: str) -> dict:
            """Send each prompt as one user message. 1 LLM call to plan; execute steps in order collecting (step, result) pairs.
            On an exception: if replans < max_replans, ask REPLAN_PROMPT (done = "- step: result" lines) and
            continue with the NEW remaining plan; otherwise re-raise.
            Finally 1 LLM call with SOLVE_PROMPT.
            Return {"plan": first plan, "results": [(step, result)], "replans": n, "answer": str}."""
            # TODO
            raise NotImplementedError


    # ----------------------------------------------------------------- 16.2 Evaluator-Optimizer
    def evaluator_optimizer(generate: Callable[[str | None], str], evaluate: Callable[[str], tuple[float, str]],
                            threshold: float = 1.0, max_rounds: int = 3) -> dict:
        """generate(feedback_or_None) -> candidate; evaluate(candidate) -> (score, feedback).
        Loop until score >= threshold or max_rounds. Keep the BEST candidate seen.
        Return {"best", "score" (of the best candidate), "rounds", "history": [(candidate, score, feedback), ...]}."""
        # TODO
        raise NotImplementedError


    # ----------------------------------------------------------------- 16.3 State machine / graph
    END = "__end__"


    class Graph:
        """nodes: {name: fn(state) -> state}; edges: {name: next_name | fn(state) -> next_name}."""

        def __init__(self, start: str, max_steps: int = 25, interrupt_before: set[str] | None = None,
                     approve: Callable[[str, dict], bool] | None = None):
            self.start, self.max_steps = start, max_steps
            self.nodes: dict[str, Callable] = {}
            self.edges: dict[str, Any] = {}
            self.interrupt_before = interrupt_before or set()
            self.approve = approve or (lambda node, state: False)

        def add_node(self, name: str, fn: Callable[[dict], dict]) -> "Graph":
            self.nodes[name] = fn
            return self

        def add_edge(self, src: str, dst) -> "Graph":
            """dst is a node name, END, or a router fn(state) -> name (conditional edge)."""
            self.edges[src] = dst
            return self

        def run(self, state: dict, start: str | None = None) -> dict:
            """Walk the graph from `start` (default self.start).
            Before running a node in interrupt_before: if not approve(node, state) → stop with status "interrupted".
            After each node: append a checkpoint {"node": <next node>, "state": deepcopy(state)}.
            Stop at END ("done") or after max_steps nodes ("max_steps").
            Return {"state", "status", "trace": [node names run], "checkpoints": [...]}.
            Resuming = run(checkpoint["state"], start=checkpoint["node"])."""
            # TODO
            raise NotImplementedError


    # ----------------------------------------------------------------- 16.4 Background / event loop
    def poll_until(check: Callable[[], bool], interval: float, timeout: float,
                   sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic) -> dict:
        """Call check() now and then every `interval` seconds until it returns True or `timeout` passed.
        Return {"met": bool, "checks": number of check() calls, "elapsed": seconds}. (Inject sleep/clock to test.)"""
        # TODO
        raise NotImplementedError


    # ----------------------------------------------------------------- 16.5 Reflexion (cross-trial)
    def reflexion_trials(attempt: Callable[[list[str]], str], check: Callable[[str], tuple[bool, str]],
                         reflect: Callable[[str, str], str], max_trials: int = 3) -> dict:
        """attempt(reflections) -> answer; check(answer) -> (ok, feedback); reflect(answer, feedback) -> lesson.
        After each failed trial, append the lesson to an episodic memory list passed to the next attempt.
        Return {"success", "answer", "trials", "reflections"}."""
        # TODO
        raise NotImplementedError


    # ----------------------------------------------------------------- 16.6 CodeAct
    CODE_RE = re.compile(r"```(?:python)?\\s*\\n(.*?)```", re.DOTALL)


    def extract_code(text: str) -> str | None:
        """Return the FIRST fenced code block's content (stripped), or None."""
        # TODO
        raise NotImplementedError


    def codeact_loop(llm, task: str, run_code: Callable[[str], str], max_steps: int = 6,
                     system: str = "Solve the task by writing Python in ```python blocks. "
                                   "You will see the output. When done, reply with the answer and no code.") -> dict:
        """messages = [system, user task]. Each step: reply = llm.generate(messages); append assistant content.
        If it has code: output = run_code(code); append user "Output:\\n<output>" and continue.
        No code → done. Return {"answer": last reply content, "steps": number of LLM calls, "actions": [code, ...], "status": "done" | "max_steps"}."""
        # TODO
        raise NotImplementedError


    # ----------------------------------------------------------------- 16.7 ReWOO
    REWOO_LINE = re.compile(r"(#E\\d+)\\s*=\\s*(\\w+)\\[(.*)\\]")


    def parse_rewoo_plan(text: str) -> list[tuple[str, str, str]]:
        """'#E1 = Search[capital of France]' lines → [("#E1", "Search", "capital of France"), ...]."""
        # TODO
        raise NotImplementedError


    def run_rewoo(llm, tools: dict[str, Callable[[str], str]], task: str) -> dict:
        """Planner: 1 LLM call (list the tool names in the prompt, ask for '#En = Tool[input]' lines).
        Worker: run each step; before calling, replace any '#Ek' in the input with that evidence (use re.sub(r"#E[0-9]+", ...) so #E10 isn't read as #E1; no LLM).
        Solver: 1 LLM call with the task + all evidence.  Exactly 2 LLM calls total.
        Return {"plan", "evidence": {"#E1": ...}, "answer"}."""
        # TODO
        raise NotImplementedError


    # ----------------------------------------------------------------- 16.8 Tree search (ToT/LATS, simplified)
    def beam_search(root: str, expand: Callable[[str], list[str]], value: Callable[[str], float],
                    beam_width: int = 2, depth: int = 3) -> tuple[list[str], float]:
        """Keep the `beam_width` best PATHS per level (path = list of states, score = value(last state)).
        Expand every kept path's last state; after `depth` levels (or when nothing expands) return the best
        (path, score) ever seen, root path included."""
        # TODO
        raise NotImplementedError


    # ----------------------------------------------------------------- 16.9 Voyager skill library
    class SkillLibrary:
        def __init__(self, verify: Callable[[str], bool]):
            self.verify = verify
            self.skills: dict[str, dict] = {}

        def add(self, name: str, code: str, description: str) -> bool:
            """Store only if verify(code) is True. Return whether stored."""
            # TODO
            raise NotImplementedError

        def search(self, query: str, k: int = 3) -> list[str]:
            """Names ranked by word overlap between query and description (lowercase words); drop zero-overlap."""
            # TODO
            raise NotImplementedError
    '''),
    md("""
    ### 🧪 Try it first: matching numbered lines with a regex
    `re.match` anchors at the start of a string and returns a match object (or `None`). Groups capture parts of it.
    This demo parses a checklist, not a plan, so it doesn't solve the exercise.
    """),
    code('''
    import re

    text = "My list:\\n- [x] buy milk\\n  - [ ] call Ana\\nthat's all"
    for line in text.splitlines():
        m = re.match(r"\\s*- \\[( |x)\\]\\s+(.*)", line)
        print(repr(line), "→", (m.group(1), m.group(2)) if m else None)
    '''),
    task_card(
        "16.1a", "parse a numbered plan (`parse_plan`)",
        "Turn the planner's free text into a clean list of steps.",
        [("'Plan:\\n1. search\\n2) summarise\\nthanks'", "['search', 'summarise']")],
        [
            "Split the text into lines.",
            "For each line, try to match: optional spaces, a number, a `.` or `)`, at least one space, then the step text.",
            "Keep the captured step text of each matching line; skip the others.",
        ],
        [
            "both `1.` and `2)` styles count",
            "chatter lines like `Plan:` and `thanks` are ignored",
        ],
        ["parse_plan"],
        concepts="`str.splitlines`, `re.match`, `match.group(1)` (the stub's comment has the pattern)",
    ),
    hints(
        """
        LLMs wrap plans in chatter ("Sure! Here's a plan:"). A tolerant parser that keeps only the lines that *look like* steps is more robust than
        asking the model to be perfectly formatted.
        """,
        """
        The pattern is already in the stub's comment. Loop over `text.splitlines()`, call `re.match(pattern, line)`, and append `m.group(1)` when it matched.
        """,
        """
        ```
        function parse_plan(text):
            steps ← empty list
            for each line in text's lines:
                m ← match "spaces, digits, '.' or ')', spaces, (rest)" at the start of line
                if m: append the captured rest to steps
            return steps
        ```
        """,
    ),
    code('''
    from tiny.loops import parse_plan

    check("parse_plan", lambda: expect(parse_plan("Plan:\\n1. search\\n2) summarise\\nthanks"), ["search", "summarise"], "parse_plan(...)"),
          hint="Use re.match (anchored at the start of each line), not re.search over the whole text.")
    '''),
    md("""
    ### 🧪 Try it first: a scripted LLM records what you sent
    `ScriptedLLM` plays back canned replies and stores every request in `llm.calls`, so a check can look at the exact prompts your loop sent.
    """),
    code('''
    demo = ScriptedLLM(["first reply", "second reply"])
    r = demo.generate([{"role": "user", "content": "hello"}])
    print(r.content)                              # "first reply"
    print(demo.calls[0]["messages"])              # what was sent
    print(demo.calls[-1]["messages"][-1]["content"])
    print("Format a prompt:", "Task: {task}\\nError: {error}".format(task="t", error=ValueError("boom")))
    '''),
    task_card(
        "16.1b", "the Plan-and-Execute loop (`PlanExecute.run`)",
        "Plan once, execute step by step, replan the remaining steps on failure, and solve at the end.",
        [("the worked trace above", "{'plan': ['fetch data', 'parse data'], 'results': [two (step, result) pairs], 'replans': 1, 'answer': 'All done: 42'}")],
        [
            "Ask the LLM with `PLAN_PROMPT` (one user message) and parse the reply into the first plan. Keep a copy to return.",
            "Keep a list of remaining steps. Take the next one and call `execute_step(step, results)`.",
            "On success, append `(step, result)` to the results.",
            "On an exception: if you still have replans left, count one, build the `done` text from the results (`- step: result` lines), ask with `REPLAN_PROMPT`, and make the parsed reply the new remaining steps. Otherwise re-raise.",
            "When no steps remain, ask once with `SOLVE_PROMPT` and return the dict.",
        ],
        [
            "the replanner's prompt must contain the error text (`bad format`)",
            "`plan` in the result is the **first** plan, not the replanned one",
            "after `max_replans` replans, the next failure is re-raised (not swallowed)",
            "exactly 3 LLM calls in the trace above: plan, replan, solve",
        ],
        ["PlanExecute replans only after a failure", "PlanExecute re-raises after max_replans"],
        concepts="`try`/`except Exception as exc`/bare `raise`, `str.format`, a `while remaining:` loop, your `parse_plan`",
    ),
    hints(
        """
        The state of this loop is three things: the **remaining steps**, the **results so far** and the **replan count**.
        A failure doesn't add a result; it swaps the remaining steps for new ones.
        """,
        """
        - A small helper `ask(prompt)` that sends `[{"role": "user", "content": prompt}]` and returns `.content` keeps `run` short.
        - `while remaining:` plus `step = remaining.pop(0)` works well, because replanning just reassigns `remaining`.
        - A bare `raise` inside `except` re-raises the original exception with its traceback.
        """,
        """
        ```
        function run(task):
            plan ← parse_plan(ask(PLAN_PROMPT with task));  remaining ← copy of plan
            results ← [];  replans ← 0
            while remaining is not empty:
                step ← take the first of remaining
                try:   result ← execute_step(step, results)
                except error:
                    if replans ≥ max_replans: re-raise
                    replans ← replans + 1
                    done ← "- step: result" lines from results
                    remaining ← parse_plan(ask(REPLAN_PROMPT with task, done, step, error))
                    continue
                append (step, result) to results
            answer ← ask(SOLVE_PROMPT with task and done lines)
            return { plan, results, replans, answer }
        ```
        """,
    ),
    code('''
    from tiny.loops import PlanExecute

    def _pe():
        llm = ScriptedLLM(["1. fetch data\\n2. parse data", "1. parse data with fallback", "All done: 42"])
        calls = []
        def execute(step, results):
            calls.append(step)
            if step == "parse data": raise ValueError("bad format")
            return f"ok:{step}"
        out = PlanExecute(llm, execute).run("get the number")
        return (expect(out["plan"], ["fetch data", "parse data"], "out['plan'] (the FIRST plan)") and expect(out["replans"], 1, "out['replans']")
                and expect(out["answer"], "All done: 42", "out['answer']")
                and expect([s for s, _ in out["results"]], ["fetch data", "parse data with fallback"], "steps in out['results']")
                and "bad format" in llm.calls[1]["messages"][-1]["content"])
    check("PlanExecute replans only after a failure", _pe,
          hint="ScriptedLLM ran out of replies? You're making more than 3 LLM calls. The failed step must not be recorded in results.")

    def _pe_gives_up():
        def boom(step, results): raise RuntimeError("down")
        try: PlanExecute(ScriptedLLM(["1. a", "1. b"]), boom, max_replans=1).run("t")
        except NotImplementedError: raise                    # the stub isn't an answer
        except RuntimeError as e: return str(e) == "down"    # the executor's own error must propagate unchanged
    check("PlanExecute re-raises after max_replans", _pe_gives_up,
          hint="Once replans == max_replans, the next exception must propagate (use a bare `raise`).")
    '''),
    md("""
    ### 16.2 Evaluator-Optimizer (generator-critic)

    Generate → evaluate → revise. The evaluator is ideally **deterministic** (run tests, validate SQL, check a schema). An LLM rubric is the fallback.
    Claude Code's `/goal` is a cousin of this loop: you set a completion condition, and after each turn a small fast model checks whether it holds;
    if not, Claude keeps working.

    **Why it matters:** whenever quality is *checkable* (code that must pass tests, JSON that must match a schema), a generator plus a strict checker
    beats a single "please be careful" prompt.

    **Analogy:** a writer and an editor. The writer drafts, the editor returns notes, the writer revises. They stop when the editor approves or the deadline hits,
    and the publisher prints the best draft so far, not necessarily the last one.

    ```
    feedback = None
    ┌──► generate(feedback) ─► candidate ─► evaluate ─► (score, feedback)
    │                                                       │
    │                       remember the best candidate ◄───┤
    └────────── no ◄── score ≥ threshold or rounds used up? ┘ yes ─► return best
    ```

    #### Worked trace (scores that go up and down)
    | Round | Candidate's score | Best so far | Stop? |
    |---|---|---|---|
    | 1 | 0.4 | 0.4 | no (< 1.0) |
    | 2 | 0.9 | **0.9** | no |
    | 3 | 0.6 | 0.9 (round 3 was worse) | yes: max_rounds = 3 |

    Return `score = 0.9` (the best), `rounds = 3`, and all three entries in `history`.

    #### Common misconceptions
    - **"Return the last candidate."** Revisions can make things worse. Keep the best one you've seen.
    - **"An LLM judge is as good as a test."** It's a fallback: it can be fooled and isn't repeatable. Prefer a deterministic check wherever one exists.

    > 📚 Sources: [Claude Code `/goal` docs](https://code.claude.com/docs/en/goal), checked 2026-12-21.
    """),
    task_card(
        "16.2", "the Evaluator-Optimizer loop (`evaluator_optimizer`)",
        "Generate, evaluate and revise until good enough or out of rounds; return the best candidate.",
        [("scores 0.4, 0.9, 0.6 with threshold 1.0", "rounds=3, score=0.9"),
         ("a wrong add() then a right one", "rounds=2, score=1.0, best contains 'a+b'")],
        [
            "Start with no feedback, no best candidate and an empty history.",
            "Each round: generate a candidate from the current feedback, evaluate it, and record `(candidate, score, feedback)` in the history.",
            "If this score beats the best so far, remember this candidate and score.",
            "Stop when the score reaches the threshold or you've used `max_rounds`.",
            "Return the best candidate, its score, the number of rounds and the history.",
        ],
        [
            "the first call to `generate` receives `None`",
            "`history[0][2]` is the feedback from round 1",
            "`score` in the result belongs to the **best** candidate, not the last",
        ],
        ["evaluator_optimizer stops at threshold", "evaluator_optimizer keeps the best candidate"],
        concepts="a `for` loop with `break`, tuple unpacking, `float('-inf')` as a starting best score",
    ),
    hints(
        """
        Two separate questions each round: "is this the best so far?" (always update) and "is it good enough to stop?" (maybe break).
        Answer them in that order, or you'll stop before recording the winner.
        """,
        """
        Start `best_score` at `float("-inf")` so the first candidate always wins. The feedback returned by `evaluate` becomes the argument of the next `generate`.
        """,
        """
        ```
        function evaluator_optimizer(generate, evaluate, threshold, max_rounds):
            feedback ← None;  best ← None;  best_score ← −∞;  history ← [];  rounds ← 0
            repeat up to max_rounds times:
                rounds ← rounds + 1
                candidate ← generate(feedback)
                score, feedback ← evaluate(candidate)
                append (candidate, score, feedback) to history
                if score > best_score: best, best_score ← candidate, score
                if score ≥ threshold: stop
            return { best, score: best_score, rounds, history }
        ```
        """,
    ),
    code('''
    from tiny.loops import evaluator_optimizer

    def _eo():
        drafts = iter(["def add(a,b): return a-b", "def add(a,b): return a+b"])
        def generate(feedback): return next(drafts)
        def evaluate(src):
            ns = {}; exec(src, ns)
            ok = ns["add"](2, 3) == 5
            return (1.0 if ok else 0.0, "" if ok else "add(2,3) should be 5")
        out = evaluator_optimizer(generate, evaluate)
        return (expect(out["rounds"], 2, "out['rounds']") and expect(out["score"], 1.0, "out['score']") and "a+b" in out["best"]
                and expect(out["history"][0][2], "add(2,3) should be 5", "feedback recorded in history[0]"))
    check("evaluator_optimizer stops at threshold", _eo, hint="StopIteration means you called generate() again after the score reached the threshold.")

    def _eo_best():
        scores = iter([0.4, 0.9, 0.6])
        out = evaluator_optimizer(lambda fb: "c", lambda c: (next(scores), "more"), threshold=1.0, max_rounds=3)
        return expect(out["rounds"], 3, "out['rounds']") and expect(out["score"], 0.9, "out['score'] (the best, not the last)")
    check("evaluator_optimizer keeps the best candidate", _eo_best)
    '''),
    md("""
    ### 16.3 State-machine / graph loops

    Here **your code** decides the control flow. LLM calls live *inside* nodes. You get:
    - deterministic edges and conditional retries (cycles),
    - **checkpoints** after every node (resume after a crash or an approval),
    - **interrupts** (human-in-the-loop gates) before irreversible nodes.

    LangGraph popularised this. You're building its core in about 30 lines.

    **Why it matters:** business workflows need to be auditable, resumable and safe. "Refund the customer" must not run because a model felt like it,
    and a crash halfway through must not mean starting over.

    **Analogy:** a tram network. The rails (edges) are fixed; a few switches (routers) pick a branch based on the state; some stations
    (interrupts) require the driver to get a signal from control before continuing; and the depot logs where every tram was after each stop (checkpoints).

    ```
          ┌──────── valid? no ────────┐
          ▼                            │
    ──► draft ──► validate ──router──┤
                                   valid? yes ──► ⛔ approve? ──► publish ──► END
                                                    │ no
                                                    ▼
                                          status "interrupted" (resume later from the last checkpoint)
    ```

    #### Worked trace (`build()` in the check, starting with `{"tries": 0}`)
    | Step | Node run | State after | Next node (router) | Checkpoint appended |
    |---|---|---|---|---|
    | 1 | draft | tries 1, text "bad" | validate | `{"node": "validate", …}` |
    | 2 | validate | valid False | draft (retry) | `{"node": "draft", …}` |
    | 3 | draft | tries 2, text "ok" | validate | `{"node": "validate", …}` |
    | 4 | validate | valid True | publish | `{"node": "publish", …}` |
    | 5 | publish (approved) | published True | END | `{"node": "__end__", …}` |

    Five nodes, five checkpoints, status `"done"`. If `approve` says no, the walk stops **before** step 5 with status `"interrupted"`,
    and the last checkpoint says `node = "publish"`: resuming from it runs just `["publish"]`.

    #### Common misconceptions
    - **"A checkpoint is just a reference to the state dict."** If you store the same dict object, later nodes change your "saved" copy. Store a **deep copy**.
    - **"Graph loops can't have cycles."** They can (retry edges). That's why they need a `max_steps` cap too.
    - **"The interrupt runs the node and then asks."** The gate is checked **before** the node, so nothing irreversible has happened yet.

    > 📚 Sources: LangGraph [interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) and
    > [human-in-the-loop](https://docs.langchain.com/oss/python/langgraph/human-in-the-loop) docs (interrupts rely on checkpoints), checked 2026-12-21.
    """),
    md("""
    ### 🧪 Try it first: why checkpoints need `deepcopy`
    Run this: a "saved" list that is really the same object changes when the original changes.
    """),
    code('''
    import copy

    state = {"items": ["a"]}
    saved_ref = state                          # same object
    saved_shallow = dict(state)                # new dict, same inner list
    saved_deep = copy.deepcopy(state)          # fully independent
    state["items"].append("b")
    print("ref:    ", saved_ref)
    print("shallow:", saved_shallow)
    print("deep:   ", saved_deep)

    route = lambda s: "big" if len(s["items"]) > 1 else "small"     # an edge can be a function of the state
    for edge in ("fixed_next", route):
        print(edge(state) if callable(edge) else edge)
    '''),
    task_card(
        "16.3", "walk a graph with checkpoints and interrupts (`Graph.run`)",
        "Run nodes along the edges until END, an interrupt or the step cap, recording a trace and checkpoints.",
        [("build().run({'tries': 0})", "status 'done', trace [draft, validate, draft, validate, publish], 5 checkpoints"),
         ("build(approve=never).run({'tries': 0})", "status 'interrupted', last checkpoint node 'publish'")],
        [
            "Start at `start` if given, otherwise `self.start`.",
            "Loop: if the current node is END, stop with `\"done\"`. If you've already run `max_steps` nodes, stop with `\"max_steps\"`.",
            "If the node is in `interrupt_before` and `approve(node, state)` is false, stop with `\"interrupted\"` (before running it).",
            "Run the node function on the state, and add the node name to the trace.",
            "Find the next node: the edge is either a name or a router function of the new state.",
            "Append a checkpoint `{\"node\": next node, \"state\": deep copy of state}` and continue.",
        ],
        [
            "the conditional edge sends `validate` back to `draft` once (a cycle)",
            "an interrupted run must not contain `published` in its state",
            "resuming from the last checkpoint runs only `publish`",
            "a self-loop `a → a` stops with `\"max_steps\"`",
        ],
        ["graph loop with conditional retry", "human approval gate + resume from checkpoint", "graph max_steps"],
        concepts="`while True` with `break`, `callable(x)`, `copy.deepcopy`, dict lookups",
    ),
    hints(
        """
        Order matters inside each iteration: **check stop conditions → check the gate → run the node → pick the edge → checkpoint**.
        A checkpoint stores the node you're *about to* run next, so resuming means "start there with that state".
        """,
        """
        - `edge = self.edges.get(node, END)` treats a node with no outgoing edge as the end.
        - `next_node = edge(state) if callable(edge) else edge` handles both edge kinds.
        - Count steps with `len(trace)`; compare it with `max_steps` *before* running a node.
        """,
        """
        ```
        function run(state, start):
            node ← start or self.start;  trace ← [];  checkpoints ← []
            loop:
                if node == END:                    status ← "done";        stop
                if length(trace) ≥ max_steps:      status ← "max_steps";   stop
                if node in interrupt_before and not approve(node, state):
                                                   status ← "interrupted"; stop
                state ← nodes[node](state);  append node to trace
                edge ← edges[node] (END if missing)
                node ← edge(state) if edge is a function else edge
                append { node: node, state: deep copy of state } to checkpoints
            return { state, status, trace, checkpoints }
        ```
        """,
    ),
    code('''
    from tiny.loops import Graph, END

    def build(approve=lambda n, s: True):
        g = Graph("draft", interrupt_before={"publish"}, approve=approve)
        g.add_node("draft", lambda s: {**s, "tries": s["tries"] + 1, "text": "ok" if s["tries"] >= 1 else "bad"})
        g.add_node("validate", lambda s: {**s, "valid": s["text"] == "ok"})
        g.add_node("publish", lambda s: {**s, "published": True})
        g.add_edge("draft", "validate")
        g.add_edge("validate", lambda s: "publish" if s["valid"] else "draft")   # conditional retry
        g.add_edge("publish", END)
        return g

    def _graph():
        out = build().run({"tries": 0})
        return (expect(out["status"], "done", "out['status']")
                and expect(out["trace"], ["draft", "validate", "draft", "validate", "publish"], "out['trace']")
                and out["state"]["published"] and expect(len(out["checkpoints"]), 5, "number of checkpoints"))
    check("graph loop with conditional retry", _graph, hint="Append one checkpoint after every node you run, including the last one before END.")

    def _interrupt_and_resume():
        out = build(approve=lambda n, s: False).run({"tries": 0})
        cp = out["checkpoints"][-1]
        resumed = build().run(cp["state"], start=cp["node"])
        return (expect(out["status"], "interrupted", "status when approval is refused") and "published" not in out["state"]
                and expect(cp["node"], "publish", "node stored in the last checkpoint")
                and expect(resumed["status"], "done", "status after resuming") and expect(resumed["trace"], ["publish"], "trace after resuming"))
    check("human approval gate + resume from checkpoint", _interrupt_and_resume,
          hint="The checkpoint stores the NEXT node to run, and the gate is checked BEFORE running a node.")

    def _cap():
        g = Graph("a", max_steps=5).add_node("a", lambda s: s).add_edge("a", "a")
        return expect(g.run({})["status"], "max_steps", "status of an endless self-loop")
    check("graph max_steps", _cap)
    '''),
    md("""
    ### 16.4 Event-driven / background loops

    Long-running loops wake on a **schedule**, a **webhook** or a **CI status change**, check a condition, and act or sleep.
    Claude Code's `/loop` re-runs a prompt on a time interval (`/goal`, from 16.2, instead keeps going until a condition holds).
    The hard parts are idempotency, back-off, timeouts and not polling forever.

    **Why it matters:** "tell me when the deploy finishes" or "keep fixing until CI is green" are background loops. Without a timeout they run
    (and bill) forever; without injectable time they're impossible to test quickly.

    **Analogy:** checking the oven. You look now, and if the cake isn't done you set a 5-minute timer and look again, but after an hour you
    stop and admit something is wrong.

    ```
    t0 ← clock()
    ┌──► check() ──True──► {"met": True, …}
    │        │ False
    │   elapsed ≥ timeout? ──yes──► {"met": False, …}
    │        │ no
    └── sleep(interval)
    ```

    #### Worked trace (fake clock: `sleep` just adds to `t`)
    | t (s) | check() call # | result | action |
    |---|---|---|---|
    | 0 | 1 | pending | not timed out → sleep 30 |
    | 30 | 2 | pending | sleep 30 |
    | 60 | 3 | success | return `{"met": True, "checks": 3, "elapsed": 60}` |

    The tests never really sleep: they pass in a fake `sleep` and `clock`. That trick (**dependency injection**) is how you test anything time-based.

    #### Common misconceptions
    - **"Polling is always wasteful; use webhooks."** Webhooks are better when available, but many systems (CI, queues, third-party APIs) only offer polling. Bound it with a timeout and back off.
    - **"`time.time()` is fine for measuring elapsed time."** It can jump when the system clock changes. `time.monotonic()` only moves forward.

    > 📚 Sources: Claude Code [`/loop` and scheduled tasks](https://code.claude.com/docs/en/scheduled-tasks) and [`/goal`](https://code.claude.com/docs/en/goal) docs;
    > Python [`time.monotonic`](https://docs.python.org/3/library/time.html#time.monotonic). Checked 2026-12-21.
    """),
    md("""
    ### 🧪 Try it first: a fake clock
    Functions that accept `sleep` and `clock` arguments can be tested instantly. Run this: "sleeping" just moves a counter forward.
    """),
    code('''
    t = [0.0]                                   # a list so the lambdas can change it
    fake_sleep = lambda s: t.__setitem__(0, t[0] + s)
    fake_clock = lambda: t[0]

    start = fake_clock()
    fake_sleep(30); fake_sleep(30)
    print("elapsed:", fake_clock() - start)     # 60.0, and no real waiting happened
    '''),
    task_card(
        "16.4", "poll until a condition holds (`poll_until`)",
        "Call `check()` now and then every `interval` seconds until it's true or the timeout has passed.",
        [("statuses pending, pending, success; interval 30, timeout 600", "{'met': True, 'checks': 3, 'elapsed': 60}"),
         ("check() always False; interval 30, timeout 100", "met False, elapsed ≥ 100, at most 5 checks")],
        [
            "Read the clock once at the start.",
            "Loop: call `check()` and count the call. If it returned True, return met=True with the count and the elapsed time.",
            "Otherwise, if the elapsed time has reached the timeout, return met=False.",
            "Otherwise sleep for `interval` (using the injected `sleep`) and go round again.",
        ],
        [
            "the first check happens immediately (no sleep before it)",
            "use only the injected `sleep` and `clock`, never `time.sleep` directly",
            "the timeout case must stop (no infinite loop)",
        ],
        ["poll_until meets condition", "poll_until times out"],
        concepts="`while True`, the injected `sleep(seconds)` and `clock()` functions",
    ),
    hints(
        """
        Elapsed time is always `clock() - t0`. Decide the order of "check", "timed out?" and "sleep" carefully: checking first means a condition
        that is already true costs zero waiting.
        """,
        """
        Use the parameters `sleep` and `clock`, which default to `time.sleep` and `time.monotonic`. If the check cell seems to hang, you're calling the real `time.sleep`.
        """,
        """
        ```
        function poll_until(check, interval, timeout, sleep, clock):
            t0 ← clock();  checks ← 0
            loop:
                checks ← checks + 1
                if check(): return { met: True, checks, elapsed: clock() − t0 }
                if clock() − t0 ≥ timeout: return { met: False, checks, elapsed: clock() − t0 }
                sleep(interval)
        ```
        """,
    ),
    code('''
    from tiny.loops import poll_until

    def _poll():
        t = [0.0]
        statuses = iter(["pending", "pending", "success"])
        out = poll_until(lambda: next(statuses) == "success", interval=30, timeout=600,
                         sleep=lambda s: t.__setitem__(0, t[0] + s), clock=lambda: t[0])
        return expect(out, {"met": True, "checks": 3, "elapsed": 60}, "poll_until(...) result")
    check("poll_until meets condition", _poll, hint="Check first, then sleep: three checks need only two sleeps (elapsed 60, not 90).")

    def _poll_timeout():
        t = [0.0]
        out = poll_until(lambda: False, interval=30, timeout=100, sleep=lambda s: t.__setitem__(0, t[0] + s), clock=lambda: t[0])
        return out["met"] is False and out["elapsed"] >= 100 and out["checks"] <= 5
    check("poll_until times out", _poll_timeout, hint="Compare the elapsed time from the injected clock with the timeout on every iteration.")
    '''),
    md("## Part B · Research loops"),
    md("""
    ### 16.5 Reflexion (cross-trial, Shinn et al. 2023)

    M09's Reflector critiques *within* a run. The paper's loop works *across trials*: attempt → evaluate → if it failed, write a
    **verbal lesson** into episodic memory → retry with those lessons in context. It learns without any weight updates.

    **Why it matters:** it's the cheapest form of "learning from mistakes": a few sentences of memory instead of fine-tuning.
    The same idea powers agents that keep a "lessons learned" file between sessions.

    **Analogy:** a student who keeps an error notebook. After each failed practice test she writes one line ("I forgot to convert units"),
    and reads the notebook before the next attempt.

    ```
    lessons = []
    attempt(lessons) ─► answer ─► check ─► ok? ──yes──► done (success)
          ▲                                  │ no
          └──── append reflect(answer, feedback) to lessons ◄┘   (up to max_trials)
    ```

    #### Worked trace (the check's scenario)
    | Trial | Lessons passed in | Answer | Check | New lesson |
    |---|---|---|---|---|
    | 1 | `[]` | "use 1-based index" | ✘ "off by one" | `"'use 1-based index' failed: off by one"` |
    | 2 | `[that lesson]` | "use 0-based index" | ✔ | none (stop) |

    #### Common misconceptions
    - **"Reflexion updates the model."** No weights change. The "learning" is text in the prompt (episodic memory).
    - **"Reflect after every trial."** Only failed trials produce a lesson; a success ends the loop.

    > 📚 Sources: Shinn et al. 2023, *Reflexion*, [arXiv:2303.11366](https://arxiv.org/abs/2303.11366), checked 2026-12-21.
    """),
    task_card(
        "16.5", "Reflexion across trials (`reflexion_trials`)",
        "Retry whole attempts, feeding each failure's lesson into the next attempt.",
        [("the trace above", "{'success': True, 'answer': 'use 0-based index', 'trials': 2, 'reflections': [one lesson]}")],
        [
            "Start with an empty list of reflections.",
            "Each trial: call `attempt` with the reflections so far, then `check` the answer.",
            "If it's ok, stop. Otherwise call `reflect(answer, feedback)` and append the lesson.",
            "Stop after `max_trials` at most. Return success, the last answer, the number of trials and the reflections.",
        ],
        [
            "a successful trial adds no reflection",
            "`trials` counts attempts made, not failures",
        ],
        ["reflexion learns from a failed trial"],
        concepts="a `for` loop with `break`, tuple unpacking",
    ),
    hints(
        """
        The only memory that survives between trials is the list of lessons. Everything else (the answer, the feedback) is per-trial.
        """,
        """
        Pass `list(reflections)` (a copy) to `attempt` if you want to be safe from callers that mutate it.
        """,
        """
        ```
        function reflexion_trials(attempt, check, reflect, max_trials):
            reflections ← [];  ok ← False;  answer ← None;  trials ← 0
            repeat up to max_trials times:
                trials ← trials + 1
                answer ← attempt(reflections)
                ok, feedback ← check(answer)
                if ok: stop
                append reflect(answer, feedback) to reflections
            return { success: ok, answer, trials, reflections }
        ```
        """,
    ),
    code('''
    from tiny.loops import reflexion_trials

    def _rx():
        def attempt(lessons): return "use 0-based index" if lessons else "use 1-based index"
        def chk(ans): return (ans == "use 0-based index", "off by one")
        out = reflexion_trials(attempt, chk, reflect=lambda a, fb: f"'{a}' failed: {fb}")
        return (out["success"] and expect(out["trials"], 2, "out['trials']")
                and expect(out["reflections"], ["'use 1-based index' failed: off by one"], "out['reflections']"))
    check("reflexion learns from a failed trial", _rx, hint="Only failed trials add a reflection; stop as soon as check() says ok.")
    '''),
    md("""
    ### 16.6 CodeAct (Wang et al., ICML 2024)

    Instead of one JSON tool call per step, the model writes **Python** that can call several functions, loop and branch.
    The loop runs it in a sandbox and feeds back stdout/stderr. The paper reports up to 20% higher success with fewer steps.
    ⚠️ It's only as safe as your sandbox (remember M14).

    **Why it matters:** "sum the sizes of all CSV files over 1 MB" is one short program but a dozen JSON tool calls. Code is also a language
    models have seen a lot of. smolagents is built around this idea.

    **Analogy:** instead of phoning an assistant with one instruction at a time ("open the folder", "now the next file"…), you hand them a short script
    and they report back what it printed.

    ```
    messages = [system, user task]
    ┌──► llm.generate(messages) ─► reply ─► append as assistant
    │                                 │
    │                   has a python code block?
    │                          │ yes                         │ no
    │              output ← run_code(code)                 done: answer = reply
    └── append user "Output:" + newline + output
    ```

    #### Worked trace (the check's scenario)
    | LLM call | Reply | Code? | What goes back to the model |
    |---|---|---|---|
    | 1 | a block that prints `sum(range(10))` | yes | `Output:` + newline + `45` |
    | 2 | a block that prints `1/0` | yes | `Output:` + newline + a `ZeroDivisionError` traceback |
    | 3 | "The sum is 45." | no | (done) |

    `steps = 3` LLM calls, `actions` holds the 2 code blocks. Errors are **fed back, not raised**: the model reads the traceback and fixes its code.

    #### Common misconceptions
    - **"`exec()` in my own process is a sandbox."** It isn't: the code can read your files and environment. The provided `run_python` at least uses a separate, isolated (`-I`) interpreter with a timeout; real systems use containers or VMs.
    - **"CodeAct replaces tool calling everywhere."** It's a trade-off: more expressive, harder to secure and to audit.

    > 📚 Sources: Wang et al. 2024, *Executable Code Actions Elicit Better LLM Agents*, [arXiv:2402.01030](https://arxiv.org/abs/2402.01030), checked 2026-12-21.
    """),
    md("**Provided:** a subprocess runner used by the checks and the live demo (read it, don't change it)."),
    code('''
    import subprocess, sys

    def run_python(src: str, timeout: int = 10) -> str:
        """Provided: isolated subprocess runner (see M14 for the safety discussion)."""
        try:
            r = subprocess.run([sys.executable, "-I", "-c", src], capture_output=True, text=True, timeout=timeout)
            return (r.stdout + r.stderr).strip()
        except subprocess.TimeoutExpired:
            return f"Error: timed out after {timeout}s"

    print(run_python("print(6 * 7)"))
    '''),
    md("""
    ### 🧪 Try it first: `re.search` across lines
    By default `.` doesn't match a newline. `re.DOTALL` changes that, and a lazy `.*?` stops at the *first* closing marker.
    This demo extracts text between `<b>` tags, not code fences.
    """),
    code('''
    import re

    html = "intro <b>first\\nline</b> middle <b>second</b>"
    print(re.search(r"<b>(.*?)</b>", html))                         # '.' won't cross the newline, so it skips to '<b>second</b>'
    m = re.search(r"<b>(.*?)</b>", html, re.DOTALL)
    print(repr(m.group(1)))                                         # lazy: stops at the first </b>
    print(re.search(r"<i>(.*?)</i>", html, re.DOTALL))              # no match → None
    '''),
    task_card(
        "16.6a", "pull the code out of a reply (`extract_code`)",
        "Return the content of the first fenced code block, or `None` if there isn't one.",
        [("a reply with two python code blocks, the first containing print(1)", "'print(1)'"),
         ("'no code'", "None")],
        [
            "Search the text with the provided `CODE_RE` pattern.",
            "If it matched, return the captured group, stripped of surrounding whitespace.",
            "Otherwise return `None`.",
        ],
        ["only the **first** block is returned", "no block → `None` (not an empty string)"],
        ["extract_code"],
        concepts="`CODE_RE.search(text)`, `match.group(1)`, `str.strip`",
    ),
    hints(
        """
        The regex is already written and compiled for you (`CODE_RE`). Your job is only to use it and handle the no-match case.
        """,
        """
        A compiled pattern has the same methods as the `re` module: `CODE_RE.search(text)` returns the first match or `None`.
        """,
        """
        ```
        function extract_code(text):
            m ← first match of CODE_RE in text
            return (m's group 1, stripped) if m else None
        ```
        """,
    ),
    code('''
    from tiny.loops import extract_code

    check("extract_code", lambda: expect(extract_code("Let me try:\\n```python\\nprint(1)\\n```\\nand ```python\\nx\\n```"), "print(1)", "extract_code(two blocks)")
          and extract_code("no code") is None, hint="Use search (first match), not findall; return None when there's no match.")
    '''),
    task_card(
        "16.6b", "the CodeAct loop (`codeact_loop`)",
        "Let the model act by writing code: run each block, feed the output back, stop when a reply has no code.",
        [("the trace above", "{'answer': 'The sum is 45.', 'steps': 3, 'actions': [2 code strings], 'status': 'done'}")],
        [
            "Start the messages with the system prompt and the user's task.",
            "Each step: call the LLM with the messages, count the step, and append its reply as an assistant message.",
            "Extract code from the reply. If there's none, return the reply as the answer with status `\"done\"`.",
            "Otherwise record the code in `actions`, run it with `run_code`, and append a user message `Output:` + newline + output.",
            "If you run out of steps, return with status `\"max_steps\"`.",
        ],
        [
            "the output message is exactly `\"Output:\\n45\"` (a newline after the colon)",
            "a crashing program's error text goes back to the model; the loop doesn't raise",
            "`steps` counts LLM calls (3), `actions` counts code blocks (2)",
        ],
        ["codeact loop executes code and feeds back output"],
        concepts="message dicts, your `extract_code`, f-strings with a newline",
    ),
    hints(
        """
        This is the M01 agent loop with one change: the "tool call" is a code block and the "tool" is `run_code`.
        The stopping rule is the absence of an action.
        """,
        """
        `reply = llm.generate(messages).content`. Append `{"role": "assistant", "content": reply}` **before** you run the code, so the history reads
        assistant → user(output) → assistant…
        """,
        """
        ```
        function codeact_loop(llm, task, run_code, max_steps, system):
            messages ← [ system message, user message with task ];  actions ← [];  steps ← 0
            repeat up to max_steps times:
                steps ← steps + 1
                reply ← content of llm.generate(messages)
                append assistant reply to messages
                code ← extract_code(reply)
                if code is None: return { answer: reply, steps, actions, status: "done" }
                append code to actions
                append user message "Output:" + newline + run_code(code)
            return { answer: last reply, steps, actions, status: "max_steps" }
        ```
        """,
    ),
    code('''
    from tiny.loops import codeact_loop

    def _ca():
        llm = ScriptedLLM(["```python\\nprint(sum(range(10)))\\n```", "```python\\nprint(1/0)\\n```", "The sum is 45."])
        out = codeact_loop(llm, "sum 0..9", run_python)
        return (expect(out["answer"], "The sum is 45.", "out['answer']") and expect(out["steps"], 3, "out['steps'] (LLM calls)")
                and expect(len(out["actions"]), 2, "number of code actions")
                and expect(llm.calls[1]["messages"][-1]["content"], "Output:\\n45", "message sent after the first code block")
                and "ZeroDivisionError" in llm.calls[2]["messages"][-1]["content"])
    check("codeact loop executes code and feeds back output", _ca,
          hint="After running code, append a USER message 'Output:' + newline + output, then call the LLM again.")
    '''),
    md("""
    ### 16.7 ReWOO: reasoning without observation (Xu et al. 2023)

    The planner writes the **whole tool plan up front**, using evidence variables:
    ```
    #E1 = Search[population of Chennai]
    #E2 = Calculator[#E1 * 2]
    ```
    Workers fill in the evidence with no LLM calls in between, then a solver answers. The paper reports about 5× fewer tokens on HotpotQA than ReAct.
    The cost is that the plan can't adapt to surprising observations.

    **Why it matters:** ReAct resends the whole growing history on every step, so tokens grow quadratically with the number of steps.
    ReWOO pays for exactly two LLM calls, however many tools run.

    **Analogy:** a cooking-show prep list. The chef writes "E1 = chop onions; E2 = fry E1" in advance, the kitchen assistants do every step
    without asking the chef again, and the chef only comes back to plate the dish.

    ```
    PLANNER (LLM call 1) ─► "#E1 = Lookup[chennai]" / "#E2 = Double[#E1]"
                                  │
    WORKER (no LLM)  #E1 ← Lookup("chennai") = "11"
                     #E2 ← Double("11")      = "22"      (#E1 replaced by its evidence first)
                                  │
    SOLVER (LLM call 2) ─► task + all evidence ─► answer
    ```

    #### Common misconceptions
    - **"Replace `#E1` with `str.replace`."** With ten steps, replacing `#E1` inside `#E10` gives `"11"+"0"`. Match the *whole* variable with a regex.
    - **"ReWOO is always cheaper and as good."** If step 2 depends on *reading* step 1's result in a way the plan didn't foresee, the plan can't adapt. ReAct can.

    > 📚 Sources: Xu et al. 2023, *ReWOO*, [arXiv:2305.18323](https://arxiv.org/abs/2305.18323), checked 2026-12-21.
    """),
    task_card(
        "16.7a", "parse a ReWOO plan (`parse_rewoo_plan`)",
        "Turn `#En = Tool[input]` lines into `(variable, tool, input)` tuples.",
        [("'Plan:\\n#E1 = Search[x y]\\n#E2 = Calc[#E1 * 2]'", "[('#E1', 'Search', 'x y'), ('#E2', 'Calc', '#E1 * 2')]")],
        [
            "Go through the lines of the text.",
            "Search each line with the provided `REWOO_LINE` pattern.",
            "For each match, collect its three groups as a tuple; skip lines that don't match.",
        ],
        ["the input may contain spaces and other variables (`#E1 * 2`)", "a header line like `Plan:` is ignored"],
        ["parse_rewoo_plan"],
        concepts="`REWOO_LINE.search(line)`, `match.group(1..3)` or `match.groups()`",
    ),
    hints(
        """
        Same idea as `parse_plan`: be tolerant, keep only lines that look like plan steps. The pattern is provided.
        """,
        """
        `m.groups()` returns all captured groups as a tuple, which is exactly the shape you need.
        """,
        """
        ```
        function parse_rewoo_plan(text):
            steps ← []
            for each line in text's lines:
                m ← search REWOO_LINE in line
                if m: append (group 1, group 2, group 3) to steps
            return steps
        ```
        """,
    ),
    code('''
    from tiny.loops import parse_rewoo_plan, run_rewoo

    check("parse_rewoo_plan", lambda: expect(parse_rewoo_plan("Plan:\\n#E1 = Search[x y]\\n#E2 = Calc[#E1 * 2]"),
          [("#E1", "Search", "x y"), ("#E2", "Calc", "#E1 * 2")], "parse_rewoo_plan(...)"))
    '''),
    md("""
    ### 🧪 Try it first: `re.sub` with a function
    `re.sub` can call a function for every match and use its return value as the replacement. This demo fills `$name` placeholders, not `#E` variables.
    """),
    code('''
    import re

    values = {"$a": "apple", "$ab": "avocado"}
    template = "I like $a and $ab and $zz"
    print(template.replace("$a", "apple"))                                            # wrong: breaks $ab
    print(re.sub(r"\\$[a-z]+", lambda m: values.get(m.group(0), m.group(0)), template))  # whole tokens only; unknown ones kept
    '''),
    task_card(
        "16.7b", "plan → work → solve (`run_rewoo`)",
        "Run a ReWOO agent with exactly two LLM calls: one to plan, one to answer.",
        [("plan '#E1 = Lookup[chennai]' / '#E2 = Double[#E1]'", "evidence {'#E1': '11', '#E2': '22'}, 2 LLM calls")],
        [
            "Build a planner prompt with the task, the available tool names, and the `#En = Tool[input]` format. Send it as one user message.",
            "Parse the reply with your `parse_rewoo_plan`.",
            "For each step: replace every `#Ek` in the input with the evidence collected so far, call the tool, and store the result (as a string) under the step's variable.",
            "Build a solver prompt with the task and all the evidence, and send it as one user message.",
            "Return the plan, the evidence dict and the answer.",
        ],
        [
            "the planner prompt must mention the tool names (`Lookup`)",
            "the solver prompt must contain the evidence (`22`)",
            "no LLM call happens between tool calls",
        ],
        ["ReWOO: plan once, substitute evidence, solve once"],
        concepts="`', '.join(tools)`, `re.sub` with a function, your `parse_rewoo_plan`",
    ),
    hints(
        """
        The worker is plain Python: a loop over the plan with a dict of evidence. The only clever bit is substituting variables before each tool call.
        """,
        """
        - `re.sub(pattern, function, text)` with the pattern from the docstring: the function receives each match, looks up `m.group(0)` in the
          evidence dict, and falls back to the original text for unknown variables (like the 🧪 demo above).
        - Tools return any value; store `str(result)` so the evidence can be substituted into later inputs.
        """,
        """
        ```
        function run_rewoo(llm, tools, task):
            plan ← parse_rewoo_plan(ask(planner prompt listing task and tool names))     # LLM call 1
            evidence ← {}
            for (var, tool, arg) in plan:
                arg ← arg with every "#E<number>" replaced by evidence[that variable]
                evidence[var] ← string of tools[tool](arg)
            answer ← ask(solver prompt with task and every "var = value" line)             # LLM call 2
            return { plan, evidence, answer }
        ```
        """,
    ),
    code('''
    def _rewoo():
        llm = ScriptedLLM(["#E1 = Lookup[chennai]\\n#E2 = Double[#E1]", "Twice the population is 22 million."])
        tools = {"Lookup": lambda q: "11", "Double": lambda x: str(int(x) * 2)}
        out = run_rewoo(llm, tools, "What is twice Chennai's population (millions)?")
        return (expect(out["evidence"], {"#E1": "11", "#E2": "22"}, "out['evidence']") and expect(len(llm.calls), 2, "number of LLM calls")
                and "22" in llm.calls[1]["messages"][-1]["content"] and "Lookup" in llm.calls[0]["messages"][-1]["content"])
    check("ReWOO: plan once, substitute evidence, solve once", _rewoo,
          hint="ValueError from int('#E1')? Substitute evidence variables into the input before calling the tool.")
    '''),
    md("""
    ### 16.8 Tree of Thoughts / LATS (simplified)

    **ToT** (Yao et al. 2023) branches over candidate thoughts and searches with BFS/DFS. **LATS** (Zhou et al. 2023) runs
    **Monte Carlo Tree Search** over agent actions, using the LLM as policy, value function and reflector.
    You'll build the simplest search-based version: **beam search**. `expand` = "propose next thoughts" (an LLM call in real life),
    `value` = "how promising is this state" (an LLM judge or a test).

    **Why it matters:** a single chain of thought commits to its first idea. Search keeps a few alternatives alive, which helps on puzzles,
    planning and code where an early choice can be a dead end. The price is many more LLM calls.

    **Analogy:** a chess player who considers the two most promising moves at each turn, a few moves ahead, instead of playing the first move that looks good.

    ```
    level 0                 S (0)
                    ┌─────────┼─────────┐
    level 1       A (3)     B (5)     C (1)          keep the best 2: B, A
               ┌────┴───┐ ┌───┴────┐
    level 2  A1 (4)  A2 (9) B1 (6)  B2 (2)           keep the best 2: A2, B1  → best path S → A → A2 (score 9)
    ```

    #### Worked example: why a beam beats greedy
    With `beam_width=1` (greedy) you keep only B at level 1 and end at B1 (6). With `beam_width=2`, A survives level 1, and its child A2 (9) wins.
    Note that the beam keeps **paths** (`["S", "A", "A2"]`), not just states, so you can return how you got there.

    #### Common misconceptions
    - **"Tree of Thoughts needs a special model."** It's an algorithm around ordinary LLM calls: propose, evaluate, keep the best.
    - **"Return the best path of the last level."** The best state may appear earlier (later levels can all be worse). Track the best path *ever seen*, root included.

    > 📚 Sources: Yao et al. 2023, *Tree of Thoughts*, [arXiv:2305.10601](https://arxiv.org/abs/2305.10601); Zhou et al. 2023, *LATS*,
    > [arXiv:2310.04406](https://arxiv.org/abs/2310.04406). Checked 2026-12-21.
    """),
    md("""
    ### 🧪 Try it first: keeping the top-k of scored items
    Sorting `(item, score)` pairs by score and slicing is all a beam needs. Here the items are lists (paths), and `+` extends a path without changing the original.
    """),
    code('''
    scored = [(["S", "A"], 3), (["S", "B"], 5), (["S", "C"], 1)]
    scored.sort(key=lambda pair: pair[1], reverse=True)
    print(scored[:2])                          # the two best (path, score) pairs
    path = ["S", "A"]
    print(path + ["A2"], path)                 # a new list; the original path is unchanged
    print(max(scored, key=lambda pair: pair[1]))
    '''),
    task_card(
        "16.8", "beam search over paths (`beam_search`)",
        "Search `depth` levels, keeping the `beam_width` best paths per level, and return the best (path, score) ever seen.",
        [("the tree above, beam_width=2, depth=2", "(['S', 'A', 'A2'], 9)"),
         ("the check: build the string 'abc' one letter at a time", "a path ending in 'abc', score 3, starting at ''")],
        [
            "Start with a beam holding one path: just the root, scored with `value(root)`. That's also the best so far.",
            "For each level: expand the last state of every path in the beam; each child makes a new path (old path + child) scored by `value(child)`.",
            "If there are no children at all, stop early.",
            "Sort the new paths by score (best first) and keep the top `beam_width` as the new beam.",
            "If the top new path beats the best so far, remember it.",
            "Return the best `(path, score)`.",
        ],
        [
            "the returned path starts with the root",
            "states that can't be expanded end the search early",
            "the score returned is `value` of the path's last state",
        ],
        ["beam search finds the best path"],
        concepts="lists of `(path, score)` tuples, `list.sort(key=..., reverse=True)`, slicing, `path + [child]`",
    ),
    hints(
        """
        A beam is a list of `(path, score)` pairs. Each level replaces the beam with the best children of everything in it.
        Separately, keep one "best ever" pair that only changes when something better turns up.
        """,
        """
        Build the next level with a nested comprehension: for every `(path, _)` in the beam, for every child in `expand(path[-1])`.
        Then sort and slice.
        """,
        """
        ```
        function beam_search(root, expand, value, beam_width, depth):
            beam ← [ ([root], value(root)) ];  best ← that pair
            repeat depth times:
                candidates ← [ (path + [child], value(child))  for (path, _) in beam  for child in expand(last of path) ]
                if candidates is empty: stop
                beam ← the beam_width candidates with the highest scores
                if the top of beam scores higher than best: best ← top of beam
            return best
        ```
        """,
    ),
    code('''
    from tiny.loops import beam_search

    def _beam():
        # reach the string "abc"; value = number of matching prefix chars
        target = "abc"
        expand = lambda s: [s + ch for ch in "abc"] if len(s) < 3 else []
        value = lambda s: sum(1 for x, y in zip(s, target) if x == y) - (0 if target.startswith(s) else 5)
        path, score = beam_search("", expand, value, beam_width=2, depth=3)
        return expect(path[-1], "abc", "last state of the best path") and expect(score, 3, "best score") and expect(path[0], "", "first state (the root)")
    check("beam search finds the best path", _beam, hint="Keep whole paths (lists of states) in the beam, not just the last state.")
    '''),
    md("""
    ### 16.9 Voyager skill library (Wang et al. 2023)

    The curriculum loop: **propose a task → write code → execute and verify → save working code as a reusable skill**.
    Over time the agent builds up a library of *procedural memory*. Compare this with M10's hand-written skills.

    **Why it matters:** agents that write their own reusable tools get faster at a domain over time. The key safety rule is in the design:
    nothing enters the library unless it was **verified** first.

    **Analogy:** a cook's recipe box. A recipe goes in only after it worked in the kitchen; later, you look one up by matching words in the card's description.

    ```
    propose task ─► write code ─► verify(code)? ──no──► discard (don't store)
                                        │ yes
                                        ▼
                              library[name] = {code, description}
    later:  query ─► rank skills by word overlap with each description ─► top-k names
    ```

    #### Worked example: ranking by word overlap
    Query "how do I craft a table" → words {how, do, i, craft, a, table}.
    - "craft a crafting table from wood planks" shares {craft, a, table} → 3
    - "collect wood from a tree" shares {a} → 1
    So `craft_table` comes first. A query like "zzz" overlaps with nothing, so the result is empty.

    #### Common misconceptions
    - **"Store everything and filter later."** Unverified skills poison the library: the agent will happily reuse broken code. Verify *before* storing.
    - **"Word overlap is good enough for production."** It's a stand-in. Real systems embed descriptions and use vector search (M05).

    > 📚 Sources: Wang et al. 2023, *Voyager*, [arXiv:2305.16291](https://arxiv.org/abs/2305.16291), checked 2026-12-21.
    """),
    task_card(
        "16.9a", "store only verified skills (`SkillLibrary.add`)",
        "Add a skill to the library only if its code passes `verify`.",
        [("add('mine_wood', 'punch(tree)', ...) with verify = no 'error' in code", "True (stored)"),
         ("add('broken', 'error()', ...)", "False (not stored)")],
        [
            "Call `self.verify(code)`. If it fails, return False and store nothing.",
            "Otherwise store the code and description under the name in `self.skills`, and return True.",
        ],
        ["a rejected skill must not appear in `self.skills`"],
        ["skill library verifies before saving and retrieves"],
        concepts="dict assignment, early `return`",
    ),
    hints(
        """
        The library is a gate first and a store second.
        """,
        """
        `search` (next exercise) needs the description, so store a small dict per skill, e.g. with keys `code` and `description`.
        """,
        """
        ```
        function add(name, code, description):
            if not verify(code): return False
            skills[name] ← { code, description }
            return True
        ```
        """,
    ),
    task_card(
        "16.9b", "find skills by word overlap (`SkillLibrary.search`)",
        "Rank stored skills by how many lowercase words their description shares with the query.",
        [("search('how do I craft a table')", "['craft_table', ...]"), ("search('zzz')", "[]")],
        [
            "Split the query into a set of lowercase words.",
            "For each skill, count the words its description shares with the query.",
            "Drop skills with zero overlap.",
            "Sort by overlap (highest first) and return at most `k` names.",
        ],
        ["no overlap at all → an empty list", "case doesn't matter (`I` matches `i`)"],
        ["skill library verifies before saving and retrieves"],
        concepts="`str.lower().split()`, `set` intersection `a & b`, sorting tuples",
    ),
    hints(
        """
        This is keyword retrieval, the ancestor of M05's vector search: score every item, filter, rank, take the top k.
        """,
        """
        `len(set_a & set_b)` counts shared words. Build `(score, name)` pairs, filter out zeros, sort by score descending, slice `[:k]`.
        """,
        """
        ```
        function search(query, k):
            q ← set of lowercase words in query
            scored ← [ (size of (q ∩ words of description), name)  for each stored skill ]
            keep only pairs with score > 0
            sort by score, highest first
            return the names of the first k pairs
        ```
        """,
    ),
    code('''
    from tiny.loops import SkillLibrary

    def _lib():
        lib = SkillLibrary(verify=lambda src: "error" not in src)
        a = lib.add("mine_wood", "punch(tree)", "collect wood from a tree")
        b = lib.add("broken", "error()", "craft a table")
        lib.add("craft_table", "craft('table')", "craft a crafting table from wood planks")
        return (a and not b and expect(lib.search("how do I craft a table")[0], "craft_table", "top search result")
                and "broken" not in lib.skills and expect(lib.search("zzz"), [], 'search("zzz")'))
    check("skill library verifies before saving and retrieves", _lib,
          hint="add() must return True/False; search() must drop skills with zero overlap.")
    '''),
    md("""
    ## 🧠 Concepts to know (no code)

    - **CoALA** (Sumers et al. 2023): a *framework* for describing agents: working memory + long-term **episodic** (experiences),
      **semantic** (facts) and **procedural** (skills/code) memory + a decision cycle (retrieve → reason/plan → act).
      *Exercise:* map every `tiny/` component onto CoALA in your journal.
    - **System-2 / test-time compute** (DeepSeek-R1 2025, OpenAI o-series): the search-and-verify loop moves *inside* the model's
      chain of thought, learned with RL (DeepSeek-R1 documents GRPO; OpenAI hasn't published o1/o3 training details). The agent loop gets
      simpler, and each LLM call gets more expensive.
    - **Darwin Gödel Machine** (Zhang et al. 2025, ICLR 2026): a coding agent edits its **own scaffold**, benchmarks each variant and keeps
      an archive of improvements (open-ended evolution). The experiments used sandboxing and human oversight, because self-modification raises real safety questions.

    ```
    CoALA in one picture
    ┌──────────────── long-term memory ────────────────┐
    │ episodic (16.5 lessons) · semantic (M05 RAG) ·    │
    │ procedural (16.9 skills, M10)                     │
    └───────────────▲──────────────────────┬────────────┘
                    │ retrieve              │ store
    observation ─► working memory ─► reason / plan ─► act ─► environment
    ```

    | Dimension | Production loops | Research loops |
    |---|---|---|
    | Control flow | deterministic, capped iterations | tree search, MCTS, evolution |
    | Cost / latency | caching, parallel calls, small executor models | many rollouts per query |
    | Failure handling | fallback parsers, schema validation, human approval gates | verbal reinforcement, backtracking |

    > 📚 Sources: CoALA [arXiv:2309.02427](https://arxiv.org/abs/2309.02427); DeepSeek-R1 [arXiv:2501.12948](https://arxiv.org/abs/2501.12948);
    > Darwin Gödel Machine [arXiv:2505.22954](https://arxiv.org/abs/2505.22954). Checked 2026-12-21.
    """),
    md("""
    ## 🔬 Explore (live): Evaluator-Optimizer with a real model writing code

    Your `evaluator_optimizer` drives a real model: it writes `is_palindrome`, the provided `run_python` runs three asserts, and failures go back as feedback.
    **What to look for:** how many rounds did it need? If round 1 failed, read the feedback it got (the assert or traceback) and see whether round 2 fixed exactly that.
    Small local models often forget the "ignore non-letters" part at first: a deterministic test catches it, an LLM judge might not.
    """),
    code('''
    def _live():
        from tiny.llm import LLM
        llm = LLM(**llm_config())
        TESTS = "assert is_palindrome('Racecar')\\nassert is_palindrome('A man, a plan, a canal: Panama')\\nassert not is_palindrome('abc')"
        def generate(feedback):
            prompt = "Write a Python function is_palindrome(s) ignoring case and non-letters. Reply with one ```python block."
            if feedback: prompt += f"\\nYour last attempt failed: {feedback}"
            return extract_code(llm.generate([{"role": "user", "content": prompt}]).content) or ""
        def evaluate(src):
            out = run_python(src + "\\n" + TESTS + "\\nprint('PASS')")
            return (1.0, "") if out.endswith("PASS") else (0.0, out[-300:])
        result = evaluator_optimizer(generate, evaluate, max_rounds=3)
        print(f"rounds={result['rounds']} score={result['score']}\\n{result['best']}")
    live(_live)
    '''),
    takeaways(
        [
            "Loops differ in **who picks the next step** (LLM, plan, your code, a search) and **when they stop**. Always add a hard cap.",
            "**Plan-and-Execute** plans once and replans only the remaining steps on failure; **ReWOO** goes further, with exactly two LLM calls.",
            "**Evaluator-Optimizer** needs a checker, ideally deterministic, and returns the best candidate, not the last.",
            "**Graph loops** put control flow in your code: checkpoints (deep copies) make them resumable, interrupts make them safe.",
            "Research loops (Reflexion, CodeAct, ToT/LATS, Voyager) trade extra compute for better results; production prefers the least autonomy that works.",
            "Inject time (`sleep`, `clock`) and LLMs (`ScriptedLLM`) to test loops instantly and offline.",
        ],
        {
            "Plan-and-Execute": "plan up front, execute steps, replan the remaining steps only on failure",
            "Evaluator-Optimizer": "generate → evaluate → revise until a threshold or max rounds",
            "Checkpoint": "a saved copy of the state plus the next node, so a run can resume",
            "Interrupt": "a human-approval gate checked before a node runs",
            "Episodic memory": "remembered experiences, e.g. Reflexion's lessons from failed trials",
            "CodeAct": "actions are executable code; the output is fed back as the observation",
            "Evidence variable": "ReWOO's `#En` placeholder for a tool result used by later steps",
            "Beam search": "keep the best k partial paths per level of a search tree",
            "Procedural memory": "stored skills or code the agent can reuse (Voyager, M10)",
        },
        [
            "Choose a loop pattern for a task and justify it in terms of control, cost and failure handling",
            "Implement plan-execute with replanning, evaluator-optimizer and a checkpointing graph with approval gates",
            "Test time-based and LLM-based loops offline with injected fakes",
            "Explain Reflexion, CodeAct, ReWOO, ToT/LATS and Voyager, and build a simplified version of each",
            "Map an agent's components onto CoALA's memory types",
        ],
    ),
] + footer(
    "M16",
    [
        "For each production loop, name a real task where it's the *best* choice, and one where it's the wrong one.",
        "ReWOO saves tokens by not looking at observations while planning. When does that backfire?",
        "Why do production teams prefer graph loops with checkpoints over free-running ReAct for business workflows?",
        "CodeAct vs JSON tool calls: compare expressiveness, safety and debuggability.",
        "Map your `tiny/` package onto CoALA's memory types. Which memory type is missing?",
        "What new risks appear when an agent can modify its own scaffold (DGM)? Which M15 defences still apply?",
    ],
    "S2-M12 turns these into `agentkit.loops`: a checkpointing `Graph` with interrupts, `evaluator_optimizer`, `PlanExecute`, `ReWOOPlanner`-style planning and a `CodeActPlanner` that plugs into the existing `Agent`. Re-check [docs/research/agentic-loops.md](../docs/research/agentic-loops.md) at every curriculum review: this area changes fast.",
)

if __name__ == "__main__":
    write_notebook("16_agentic_loops", cells)
