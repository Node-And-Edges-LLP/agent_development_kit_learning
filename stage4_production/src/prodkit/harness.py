"""Production agent harness: run lifecycle + onion middleware. (S4-P01)

The model is the engine; the *harness* is everything around it: the run lifecycle, the hooks where policy,
budgets, approvals, tracing and context management plug in, and the rules for what happens when something
fails. This mirrors LangChain v1 middleware (``before_agent`` / ``wrap_model_call`` / ``wrap_tool_call`` /
``after_agent``) and Claude Agent SDK hooks (``PreToolUse`` → allow / deny / ask, ``updatedInput``).

Sources (verified 2026-12-18):
- https://docs.langchain.com/oss/python/langchain/middleware/custom
- https://code.claude.com/docs/en/agent-sdk/hooks

Onion order: ``middleware=[A, B]`` means A is the OUTERMOST layer::

    A.wrap_model( B.wrap_model( model ) )      before_run: A, B      after_run: B, A
    A.wrap_tool ( B.wrap_tool ( tool  ) )

so a request passes A then B on the way in, and the reply passes B then A on the way out.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

ModelFn = Callable[..., dict]
ModelNext = Callable[[dict], dict]   # call_next(request) -> reply
ToolNext = Callable[[dict], str]     # call_next(call) -> observation

STATUSES = ("done", "max_steps", "halted", "error")
EVENT_TYPES = ("run_start", "model_request", "model_reply", "tool_start", "tool_end", "run_end")


class HaltRun(Exception):
    """Raised by a middleware or a tool to stop the run cleanly (kill switch, budget, policy).
    The run ends with status ``"halted"`` and ``RunOutcome.error == reason``."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass
class RunContext:
    """Mutable per-run state shared by the harness and every middleware.

    - ``messages``: the conversation so far (system?, user task, assistant / tool messages).
    - ``step``: number of model calls started so far (1 during the first model call).
    - ``usage``: cumulative ``{"input_tokens", "output_tokens"}`` of REAL model calls (see ``Harness``).
    - ``state``: scratchpad for middleware (e.g. ``StepTimer`` writes ``state["model_latency"]``).
    - ``events``: every event emitted so far, in order.
    """

    run_id: str
    task: str
    messages: list[dict] = field(default_factory=list)
    step: int = 0
    usage: dict[str, int] = field(default_factory=lambda: {"input_tokens": 0, "output_tokens": 0})
    state: dict[str, Any] = field(default_factory=dict)
    events: list[dict] = field(default_factory=list)


@dataclass
class RunOutcome:
    """Result of ``Harness.run``.

    - ``status``: ``"done"`` (model gave a final answer) · ``"max_steps"`` · ``"halted"`` (HaltRun) ·
      ``"error"`` (an unexpected exception from the model or a middleware).
    - ``output``: the final assistant text when ``"done"``, otherwise ``None``.
    - ``steps``: ``ctx.step`` at the end. ``usage``: ``ctx.usage``. ``events``: ``ctx.events``.
    - ``error``: ``None`` when done / max_steps; the HaltRun reason when halted;
      ``"<ExcType>: <message>"`` when error.
    """

    output: str | None
    status: str
    steps: int
    usage: dict[str, int]
    events: list[dict]
    error: str | None = None


class Middleware:
    """Base class: every hook is a no-op / pass-through. Override only what you need.

    - ``before_run(ctx)``: once, after ``run_start`` and before the first model call.
    - ``wrap_model(ctx, request, call_next) -> reply``: ``request = {"messages": list, "tools": list|None}``.
      Call ``call_next(request)`` (possibly with a modified copy) to continue inward, or return a reply
      dict yourself to short-circuit (e.g. a cache). Raise ``HaltRun`` to stop the run.
    - ``wrap_tool(ctx, call, call_next) -> str``: ``call = {"id", "name", "arguments": dict}``.
      Return a string WITHOUT calling ``call_next`` to deny (convention: start it with ``"error:"``);
      pass a modified copy of ``call`` to ``call_next`` to rewrite arguments.
    - ``after_run(ctx, outcome)``: once at the end for done / max_steps / halted / error, NOT on a crash.
    - ``on_event(ctx, event)``: called for every event the harness emits.
    """

    def before_run(self, ctx: RunContext) -> None:
        pass

    def wrap_model(self, ctx: RunContext, request: dict, call_next: ModelNext) -> dict:
        return call_next(request)

    def wrap_tool(self, ctx: RunContext, call: dict, call_next: ToolNext) -> str:
        return call_next(call)

    def after_run(self, ctx: RunContext, outcome: RunOutcome) -> None:
        pass

    def on_event(self, ctx: RunContext, event: dict) -> None:
        pass


class Harness:
    """Runs one task: ``model ⇄ tools`` until a final answer, wrapped in the middleware onion.

    ``model(messages, tools) -> {"content", "tool_calls", "usage"}`` (the ``prodkit.testing`` wire contract;
    missing keys default to ``None`` / ``[]`` / zero usage). ``tools`` maps a name to a plain function called
    as ``fn(**arguments)``. ``tool_schemas`` is sent as ``request["tools"]``; when ``None`` the harness sends
    ``[{"name": name, "description": (fn.__doc__ or "").strip()} for each tool]``.

    ``run(task)`` lifecycle:

    1. ``ctx = RunContext(run_id=<new unique id>, task=task)``; ``ctx.messages`` starts as
       ``[{"role": "system", "content": system}]`` (only if ``system``) + ``[{"role": "user", "content": task}]``.
       Emit ``run_start``. Call every ``before_run`` (list order).
    2. Loop while ``ctx.step < max_steps``:
       a. ``ctx.step += 1``; emit ``model_request``; send ``{"messages": <copy of ctx.messages>, "tools": ...}``
          through the ``wrap_model`` onion. The innermost layer calls the real model and immediately adds
          its ``usage`` to ``ctx.usage`` (so a short-circuited / cached reply costs nothing, and a middleware
          sees the new totals as soon as ``call_next`` returns). Emit ``model_reply``.
       b. Append ``{"role": "assistant", "content": ..., "tool_calls": [...]}`` to ``ctx.messages``.
       c. No tool calls → status ``"done"``, ``output = content``.
       d. Otherwise, for each call in order: emit ``tool_start``; send the call through the ``wrap_tool`` onion;
          the innermost layer runs the tool. Emit ``tool_end``; append
          ``{"role": "tool", "tool_call_id": id, "name": name, "content": observation}``.
          * the tool's return value is converted with ``str()``;
          * unknown tool → ``"error: unknown tool '<name>'"``;
          * the tool raises an ``Exception`` → ``"error: <ExcType>: <message>"`` and the run CONTINUES.
    3. Loop exhausted → status ``"max_steps"``.
    4. Emit ``run_end``, then call every ``after_run(ctx, outcome)`` in REVERSE list order. Return the outcome.

    Failure semantics:
    - ``HaltRun`` raised anywhere (before_run, any wrap_*, a tool) → status ``"halted"``, ``error = reason``.
    - Any other ``Exception`` escaping the model onion or a middleware → status ``"error"``,
      ``error = "<ExcType>: <message>"`` (the harness does not retry; retries belong in P05).
    - A ``BaseException`` that is not an ``Exception`` (``SimulatedCrash``, ``KeyboardInterrupt``) propagates
      untouched; no ``run_end`` and no ``after_run`` (the process is dead; recovery is P04's job).

    Events are dicts, appended to ``ctx.events`` and passed to every middleware's ``on_event`` (list order):

    ========== =====================================================================
    run_start  ``{"type", "run_id", "task"}``
    model_request ``{"type", "step"}``
    model_reply   ``{"type", "step", "content", "tool_calls", "usage"}``
    tool_start ``{"type", "step", "call_id", "name", "arguments"}`` (arguments as the model sent them)
    tool_end   ``{"type", "step", "call_id", "name", "output", "is_error"}`` (``is_error``: output starts
               with ``"error:"``)
    run_end    ``{"type", "status", "steps"}``
    ========== =====================================================================
    """

    def __init__(self, model: ModelFn, tools: dict[str, Callable[..., Any]] | None = None,
                 middleware: list[Middleware] | tuple[Middleware, ...] = (), max_steps: int = 10,
                 system: str | None = None, tool_schemas: list[dict] | None = None):
        self.model = model
        self.tools = dict(tools or {})
        self.middleware = list(middleware)
        self.max_steps = max_steps
        self.system = system
        self.tool_schemas = tool_schemas

    def emit(self, ctx: RunContext, event: dict) -> None:
        """Append ``event`` to ``ctx.events`` and pass it to every middleware's ``on_event`` (list order)."""
        raise NotImplementedError

    def run(self, task: str) -> RunOutcome:
        """Run ``task`` to completion following the lifecycle in the class docstring."""
        raise NotImplementedError


_ = uuid  # used by your run() to make run ids


# ============================================================================ built-in middleware
class ToolPolicy(Middleware):
    """Deterministic tool permissions (like Claude Agent SDK ``PreToolUse`` allow / deny / ask).

    Checked in this order for every tool call; a denied call returns ``"error: denied by policy"`` and the
    tool is NOT run:

    1. ``name in deny`` → denied (deny always wins).
    2. ``allow is not None and name not in allow`` → denied (allow-list mode).
    3. ``name in ask`` → ``approver(call)`` decides: truthy → run it, falsy → denied.
       No ``approver`` configured → denied (fail closed).
    4. otherwise → run it.
    """

    def __init__(self, allow: set[str] | list[str] | tuple[str, ...] | None = None,
                 deny: set[str] | list[str] | tuple[str, ...] = (),
                 ask: set[str] | list[str] | tuple[str, ...] = (),
                 approver: Callable[[dict], bool] | None = None):
        self.allow = None if allow is None else set(allow)
        self.deny = set(deny)
        self.ask = set(ask)
        self.approver = approver

    def wrap_tool(self, ctx: RunContext, call: dict, call_next: ToolNext) -> str:
        raise NotImplementedError


class TokenBudget(Middleware):
    """Halts the run once the cumulative ``input_tokens + output_tokens`` in ``ctx.usage`` is strictly
    greater than ``max_total_tokens``. Check after ``call_next`` returns (the reply that crossed the line is
    still counted in ``ctx.usage``); raise ``HaltRun("token budget exceeded: <used> > <max>")``."""

    def __init__(self, max_total_tokens: int):
        self.max_total_tokens = max_total_tokens

    def wrap_model(self, ctx: RunContext, request: dict, call_next: ModelNext) -> dict:
        raise NotImplementedError


class StepTimer(Middleware):
    """Measures model latency with an injected ``clock()`` (seconds). Appends one float per model call that
    returns successfully to ``ctx.state["model_latency"]`` (create the list if missing), in call order."""

    def __init__(self, clock: Callable[[], float]):
        self.clock = clock

    def wrap_model(self, ctx: RunContext, request: dict, call_next: ModelNext) -> dict:
        raise NotImplementedError
