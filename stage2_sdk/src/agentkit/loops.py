"""Agentic loop patterns beyond ReAct. (S2-M12)  Research: docs/research/agentic-loops.md

- Graph:               state-machine loop with conditional edges, checkpoints, human approval interrupts, resume
- evaluator_optimizer: generate → evaluate → revise until a threshold is met
- PlanExecute:         plan once, execute steps, replan only on failure, then solve
- ReWOO:               plan all tool calls up front with #E variables (2 LLM calls total)
- CodeActPlanner:      a Planner whose actions are Python code blocks run by a `python` tool
"""

from __future__ import annotations

import copy
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Protocol

from agentkit.tools import Tool, ToolRegistry, ToolResult
from agentkit.types import Message, Response, ToolCall

END = "__end__"


# ============================================================================ Graph
@dataclass
class Checkpoint:
    node: str            # the node to run NEXT
    state: dict
    step: int            # how many nodes have run so far in this thread
    status: str = "running"   # "running" | "interrupted" | "done" | "max_steps"


class CheckpointStore(Protocol):
    def save(self, thread_id: str, checkpoint: Checkpoint) -> None: ...
    def load(self, thread_id: str) -> Checkpoint | None: ...


class InMemoryCheckpointStore:
    """Keeps the full history per thread; load() returns the latest."""

    def __init__(self) -> None:
        self.history: dict[str, list[Checkpoint]] = {}

    def save(self, thread_id: str, checkpoint: Checkpoint) -> None:
        raise NotImplementedError

    def load(self, thread_id: str) -> Checkpoint | None:
        raise NotImplementedError


class JSONFileCheckpointStore:
    """One JSON file per thread (<directory>/<thread_id>.json) holding the latest checkpoint. Survives restarts."""

    def __init__(self, directory: str | Path):
        self.directory = Path(directory)

    def save(self, thread_id: str, checkpoint: Checkpoint) -> None:
        raise NotImplementedError

    def load(self, thread_id: str) -> Checkpoint | None:
        raise NotImplementedError


@dataclass
class GraphResult:
    state: dict
    status: str               # "done" | "interrupted" | "max_steps"
    trace: list[str]          # node names run during THIS call
    thread_id: str


class Graph:
    """Nodes are functions ``state -> state``; edges are a node name, END, or a router ``state -> name``.

    run(state, thread_id):
      - start at ``start``; before a node in ``interrupt_before``, call ``approve(node, state)``; if False → save a
        checkpoint with status "interrupted" (node = that node) and return status "interrupted"
      - run the node (pass a deepcopy so nodes can't mutate the caller's dict), then save a checkpoint
        (node = the next node, status "running"/"done")
      - stop at END ("done") or when the thread's total step count reaches ``max_steps`` ("max_steps")
    resume(thread_id, approved=None): load the latest checkpoint and continue from its node and state.
      approved=True runs an interrupted node without asking again. approved=False keeps it interrupted.
      Resuming a "done" thread returns its final state with an empty trace.
    resume() of a thread with no checkpoint raises KeyError. run() starts the thread over at step 0.
    On hitting max_steps, save a checkpoint with status "max_steps" (resuming it returns "max_steps" again).
    Reaching END takes precedence over max_steps.
    Unknown node names raise KeyError. A node without an outgoing edge raises ValueError (check before running it).
    """

    def __init__(self, start: str, *, max_steps: int = 25, store: CheckpointStore | None = None,
                 interrupt_before: tuple[str, ...] | set[str] = (),
                 approve: Callable[[str, dict], bool] | None = None):
        self.start, self.max_steps = start, max_steps
        self.store = store or InMemoryCheckpointStore()
        self.interrupt_before = set(interrupt_before)
        self.approve = approve or (lambda node, state: False)
        self.nodes: dict[str, Callable[[dict], dict]] = {}
        self.edges: dict[str, Any] = {}

    def add_node(self, name: str, fn: Callable[[dict], dict]) -> Graph:
        self.nodes[name] = fn
        return self

    def node(self, name: str | None = None):
        """Decorator: @graph.node() registers the function under its own name (or ``name``)."""
        raise NotImplementedError

    def add_edge(self, src: str, dst: str | Callable[[dict], str]) -> Graph:
        self.edges[src] = dst
        return self

    def run(self, state: dict, thread_id: str = "default") -> GraphResult:
        raise NotImplementedError

    def resume(self, thread_id: str = "default", approved: bool | None = None) -> GraphResult:
        raise NotImplementedError


# ============================================================================ Evaluator-Optimizer
@dataclass
class OptimizeResult:
    best: Any
    score: float
    rounds: int
    history: list[tuple[Any, float, str]] = field(default_factory=list)


def evaluator_optimizer(generate: Callable[[str | None], Any], evaluate: Callable[[Any], tuple[float, str]],
                        threshold: float = 1.0, max_rounds: int = 3) -> OptimizeResult:
    """generate(feedback of the PREVIOUS round, or None in round 1) → candidate; evaluate(candidate) → (score, feedback).
    Stop when score >= threshold or after max_rounds. ``best``/``score`` are the highest-scoring candidate and its
    score (first wins ties); ``rounds`` = rounds run; ``history`` = [(candidate, score, feedback), ...]."""
    raise NotImplementedError


# ============================================================================ Plan-and-Execute
def parse_numbered_list(text: str) -> list[str]:
    """'1. a' / '2) b' lines → ["a", "b"]."""
    raise NotImplementedError


@dataclass
class PlanExecuteResult:
    plan: list[str]
    results: list[tuple[str, str]]
    replans: int
    answer: str


class PlanExecute:
    """planner_llm makes a numbered plan; ``executor`` runs each step; on failure the planner rewrites the REMAINING
    steps (at most ``max_replans`` times, then the error propagates); finally the planner writes the answer.

    ``executor`` is either a callable ``(step, results) -> str`` (failure = exception) or an ``Agent`` (it receives
    "Previous results:\\n...\\n\\nDo this step: <step>"; it is reused as-is, so its memory carries over between
    steps; stopped_reason != "final" → raise RuntimeError). An empty plan goes straight to the solve step.
    Exactly 2 + replans planner calls.
    """

    PLAN = "Make a short numbered plan (one step per line) for this task:\n{task}"
    REPLAN = "Task: {task}\nDone so far:\n{done}\nStep '{step}' failed: {error}\nWrite a numbered plan for the REMAINING work only."
    SOLVE = "Task: {task}\nStep results:\n{done}\nWrite the final answer."

    def __init__(self, planner_llm, executor, max_replans: int = 2):
        self.llm, self.executor, self.max_replans = planner_llm, executor, max_replans

    def run(self, task: str) -> PlanExecuteResult:
        raise NotImplementedError


# ============================================================================ ReWOO
REWOO_LINE = re.compile(r"(#E\d+)\s*=\s*(\w+)\[(.*)\]")


def parse_rewoo_plan(text: str) -> list[tuple[str, str, str]]:
    """Lines matching REWOO_LINE → [(var, tool, input.strip())]; other lines are ignored."""
    raise NotImplementedError


@dataclass
class ReWOOResult:
    plan: list[tuple[str, str, str]]
    evidence: dict[str, str]
    answer: str


class ReWOO:
    """Planner (1 LLM call: lists ``tools.describe()``, asks for '#En = Tool[input]' lines) → Worker (no LLM:
    substitute earlier #E values into each input, call the tool through ``tools.execute`` with the input passed as
    the tool's FIRST parameter, or no arguments for an unknown/parameterless tool; error text becomes the evidence;
    substitute with re.sub so #E10 isn't read as #E1; an unresolved #E reference stays as literal text) → Solver (1 LLM call with task + evidence)."""

    def __init__(self, llm, tools: ToolRegistry, solver_llm=None):
        self.llm, self.tools, self.solver = llm, tools, solver_llm or llm

    def run(self, task: str) -> ReWOOResult:
        raise NotImplementedError


# ============================================================================ CodeAct
def python_tool(timeout: int = 10, workspace: str | Path = ".") -> Tool:
    """A Tool named "python" with one parameter ``code: str``: runs [sys.executable, "-I", "-c", code] in
    ``workspace`` with a timeout and returns stdout+stderr (decoded with errors="replace", stripped) or "Error: timed out after <timeout>s".
    requires_approval=True. Running model-written code is dangerous."""
    raise NotImplementedError


class CodeActPlanner:
    """Actions are fenced ```python blocks (Wang et al., 2024).

    setup: ValueError if the registry has no "python" tool.
    system_prompt: tell the model to act by writing one ```python block per turn and to answer without code when done.
    tool_schemas: None (code replaces JSON tool calls).
    parse: first fenced block → tool_calls = [ToolCall(f"code_{n}", "python", {"code": <code>})]; no block → final.
           Return a NEW Response.
    observation: Message.user("Output:\\n<output>").
    """

    CODE = re.compile(r"```(?:python)?\s*\n(.*?)```", re.DOTALL)

    def __init__(self) -> None:
        self._counter = 0

    def setup(self, tools: ToolRegistry) -> None:
        raise NotImplementedError

    def system_prompt(self, tools: ToolRegistry) -> str:
        raise NotImplementedError

    def tool_schemas(self, tools: ToolRegistry) -> list[dict] | None:
        return None

    def parse(self, response: Response) -> Response:
        raise NotImplementedError

    def is_final(self, response: Response) -> bool:
        return not response.tool_calls

    def observation(self, result: ToolResult) -> Message:
        raise NotImplementedError


_unused = (copy, json, subprocess, sys, ToolCall)
