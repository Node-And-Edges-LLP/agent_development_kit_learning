"""M16 · Agentic Loop Patterns. Research: docs/research/agentic-loops.md (verified 2026-12-17).

Run:  uv run python scripts/curriculum/modules/m16_agentic_loops.py [--force]
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nbtools import code, footer, header, md, write_notebook  # noqa: E402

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
    """),
    md("## Part A · Production loops"),
    md("""
    ### 16.1 Plan-and-Execute with replanning

    A **planner** writes a numbered plan once. An **executor** runs the steps one by one. If a step fails, a **replanner**
    rewrites *only the remaining steps* given the error. A **solver** writes the final answer from the step results.
    Compared with ReAct, the model doesn't re-decide strategy at every step, so there's less drift, and independent steps could run in parallel.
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
    code('''
    from tiny.loops import parse_plan, PlanExecute

    check("parse_plan", lambda: parse_plan("Plan:\\n1. search\\n2) summarise\\nthanks") == ["search", "summarise"])

    def _pe():
        llm = ScriptedLLM(["1. fetch data\\n2. parse data", "1. parse data with fallback", "All done: 42"])
        calls = []
        def execute(step, results):
            calls.append(step)
            if step == "parse data": raise ValueError("bad format")
            return f"ok:{step}"
        out = PlanExecute(llm, execute).run("get the number")
        return (out["plan"] == ["fetch data", "parse data"] and out["replans"] == 1 and out["answer"] == "All done: 42"
                and [s for s, _ in out["results"]] == ["fetch data", "parse data with fallback"]
                and "bad format" in llm.calls[1]["messages"][-1]["content"])
    check("PlanExecute replans only after a failure", _pe)

    def _pe_gives_up():
        def boom(step, results): raise RuntimeError("down")
        try: PlanExecute(ScriptedLLM(["1. a", "1. b"]), boom, max_replans=1).run("t")
        except RuntimeError: return True
    check("PlanExecute re-raises after max_replans", _pe_gives_up)
    '''),
    md("""
    ### 16.2 Evaluator-Optimizer (generator-critic)

    Generate → evaluate → revise. The evaluator is ideally **deterministic** (run tests, validate SQL, check a schema). An LLM rubric is the fallback.
    Claude Code's `/goal` is a cousin of this loop: after each turn a small model checks a completion condition.
    """),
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
        return out["rounds"] == 2 and out["score"] == 1.0 and "a+b" in out["best"] and out["history"][0][2] == "add(2,3) should be 5"
    check("evaluator_optimizer stops at threshold", _eo)

    def _eo_best():
        scores = iter([0.4, 0.9, 0.6])
        out = evaluator_optimizer(lambda fb: "c", lambda c: (next(scores), "more"), threshold=1.0, max_rounds=3)
        return out["rounds"] == 3 and out["score"] == 0.9
    check("evaluator_optimizer keeps the best candidate", _eo_best)
    '''),
    md("""
    ### 16.3 State-machine / graph loops

    Here **your code** decides the control flow. LLM calls live *inside* nodes. You get:
    - deterministic edges and conditional retries (cycles),
    - **checkpoints** after every node (resume after a crash or an approval),
    - **interrupts** (human-in-the-loop gates) before irreversible nodes.

    LangGraph popularised this. You're building its core in about 30 lines.
    """),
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
        return (out["status"] == "done" and out["trace"] == ["draft", "validate", "draft", "validate", "publish"]
                and out["state"]["published"] and len(out["checkpoints"]) == 5)
    check("graph loop with conditional retry", _graph)

    def _interrupt_and_resume():
        out = build(approve=lambda n, s: False).run({"tries": 0})
        cp = out["checkpoints"][-1]
        resumed = build().run(cp["state"], start=cp["node"])
        return (out["status"] == "interrupted" and "published" not in out["state"] and cp["node"] == "publish"
                and resumed["status"] == "done" and resumed["trace"] == ["publish"])
    check("human approval gate + resume from checkpoint", _interrupt_and_resume)

    def _cap():
        g = Graph("a", max_steps=5).add_node("a", lambda s: s).add_edge("a", "a")
        return g.run({})["status"] == "max_steps"
    check("graph max_steps", _cap)
    '''),
    md("""
    ### 16.4 Event-driven / background loops

    Long-running loops wake on a **schedule**, a **webhook** or a **CI status change**, check a condition, and act or sleep.
    Claude Code's `/loop` re-runs a prompt on an interval. The hard parts are idempotency, back-off, timeouts and not polling forever.
    """),
    code('''
    from tiny.loops import poll_until

    def _poll():
        t = [0.0]
        statuses = iter(["pending", "pending", "success"])
        out = poll_until(lambda: next(statuses) == "success", interval=30, timeout=600,
                         sleep=lambda s: t.__setitem__(0, t[0] + s), clock=lambda: t[0])
        return out == {"met": True, "checks": 3, "elapsed": 60}
    check("poll_until meets condition", _poll)

    def _poll_timeout():
        t = [0.0]
        out = poll_until(lambda: False, interval=30, timeout=100, sleep=lambda s: t.__setitem__(0, t[0] + s), clock=lambda: t[0])
        return out["met"] is False and out["elapsed"] >= 100 and out["checks"] <= 5
    check("poll_until times out", _poll_timeout)
    '''),
    md("## Part B · Research loops"),
    md("""
    ### 16.5 Reflexion (cross-trial, Shinn et al. 2023)

    M09's Reflector critiques *within* a run. The paper's loop works *across trials*: attempt → evaluate → if it failed, write a
    **verbal lesson** into episodic memory → retry with those lessons in context. It learns without any weight updates.
    """),
    code('''
    from tiny.loops import reflexion_trials

    def _rx():
        def attempt(lessons): return "use 0-based index" if lessons else "use 1-based index"
        def chk(ans): return (ans == "use 0-based index", "off by one")
        out = reflexion_trials(attempt, chk, reflect=lambda a, fb: f"'{a}' failed: {fb}")
        return out["success"] and out["trials"] == 2 and out["reflections"] == ["'use 1-based index' failed: off by one"]
    check("reflexion learns from a failed trial", _rx)
    '''),
    md("""
    ### 16.6 CodeAct (Wang et al., ICML 2024)

    Instead of one JSON tool call per step, the model writes **Python** that can call several functions, loop and branch.
    The loop runs it in a sandbox and feeds back stdout/stderr. The paper reports up to 20% higher success with fewer steps.
    ⚠️ It's only as safe as your sandbox (remember M14).
    """),
    code('''
    import subprocess, sys
    from tiny.loops import extract_code, codeact_loop

    def run_python(src: str, timeout: int = 10) -> str:
        """Provided: isolated subprocess runner (see M14 for the safety discussion)."""
        try:
            r = subprocess.run([sys.executable, "-I", "-c", src], capture_output=True, text=True, timeout=timeout)
            return (r.stdout + r.stderr).strip()
        except subprocess.TimeoutExpired:
            return f"Error: timed out after {timeout}s"

    check("extract_code", lambda: extract_code("Let me try:\\n```python\\nprint(1)\\n```\\nand ```python\\nx\\n```") == "print(1)"
          and extract_code("no code") is None)

    def _ca():
        llm = ScriptedLLM(["```python\\nprint(sum(range(10)))\\n```", "```python\\nprint(1/0)\\n```", "The sum is 45."])
        out = codeact_loop(llm, "sum 0..9", run_python)
        return (out["answer"] == "The sum is 45." and out["steps"] == 3 and len(out["actions"]) == 2
                and llm.calls[1]["messages"][-1]["content"] == "Output:\\n45"
                and "ZeroDivisionError" in llm.calls[2]["messages"][-1]["content"])
    check("codeact loop executes code and feeds back output", _ca)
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
    """),
    code('''
    from tiny.loops import parse_rewoo_plan, run_rewoo

    check("parse_rewoo_plan", lambda: parse_rewoo_plan("Plan:\\n#E1 = Search[x y]\\n#E2 = Calc[#E1 * 2]") ==
          [("#E1", "Search", "x y"), ("#E2", "Calc", "#E1 * 2")])

    def _rewoo():
        llm = ScriptedLLM(["#E1 = Lookup[chennai]\\n#E2 = Double[#E1]", "Twice the population is 22 million."])
        tools = {"Lookup": lambda q: "11", "Double": lambda x: str(int(x) * 2)}
        out = run_rewoo(llm, tools, "What is twice Chennai's population (millions)?")
        return (out["evidence"] == {"#E1": "11", "#E2": "22"} and len(llm.calls) == 2
                and "22" in llm.calls[1]["messages"][-1]["content"] and "Lookup" in llm.calls[0]["messages"][-1]["content"])
    check("ReWOO: plan once, substitute evidence, solve once", _rewoo)
    '''),
    md("""
    ### 16.8 Tree of Thoughts / LATS (simplified)

    **ToT** (Yao et al. 2023) branches over candidate thoughts and searches with BFS/DFS. **LATS** (Zhou et al. 2023) runs
    **Monte Carlo Tree Search** over agent actions, using the LLM as policy, value function and reflector.
    You'll build the simplest search-based version: **beam search**. `expand` = "propose next thoughts" (an LLM call in real life),
    `value` = "how promising is this state" (an LLM judge or a test).
    """),
    code('''
    from tiny.loops import beam_search

    def _beam():
        # reach the string "abc"; value = number of matching prefix chars
        target = "abc"
        expand = lambda s: [s + ch for ch in "abc"] if len(s) < 3 else []
        value = lambda s: sum(1 for x, y in zip(s, target) if x == y) - (0 if target.startswith(s) else 5)
        path, score = beam_search("", expand, value, beam_width=2, depth=3)
        return path[-1] == "abc" and score == 3 and path[0] == ""
    check("beam search finds the best path", _beam)
    '''),
    md("""
    ### 16.9 Voyager skill library (Wang et al. 2023)

    The curriculum loop: **propose a task → write code → execute and verify → save working code as a reusable skill**.
    Over time the agent builds up a library of *procedural memory*. Compare this with M10's hand-written skills.
    """),
    code('''
    from tiny.loops import SkillLibrary

    def _lib():
        lib = SkillLibrary(verify=lambda src: "error" not in src)
        a = lib.add("mine_wood", "punch(tree)", "collect wood from a tree")
        b = lib.add("broken", "error()", "craft a table")
        lib.add("craft_table", "craft('table')", "craft a crafting table from wood planks")
        return a and not b and lib.search("how do I craft a table")[0] == "craft_table" and "broken" not in lib.skills and lib.search("zzz") == []
    check("skill library verifies before saving and retrieves", _lib)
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

    | Dimension | Production loops | Research loops |
    |---|---|---|
    | Control flow | deterministic, capped iterations | tree search, MCTS, evolution |
    | Cost / latency | caching, parallel calls, small executor models | many rollouts per query |
    | Failure handling | fallback parsers, schema validation, human approval gates | verbal reinforcement, backtracking |
    """),
    md("## 🔬 Explore (live): Evaluator-Optimizer with a real model writing code"),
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
