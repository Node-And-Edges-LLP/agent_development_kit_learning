"""The Agent loop. (S2-M4; guards S2-M10; as_tool S2-M9)"""

from __future__ import annotations

import uuid
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Callable, Iterable

from agentkit.events import Event, EventBus
from agentkit.llm import BaseLLM
from agentkit.memory import BufferMemory, Memory
from agentkit.tools import ApprovalFn, Tool, ToolRegistry, ToolResult
from agentkit.types import Message, Response, Usage


# The run id of the agent currently running in this context (None at top level).
# Agent.run reads it as its parent_run_id and sets it to its own run_id while running, so nested agents
# (agents-as-tools, routers) produce linked traces automatically.
CURRENT_RUN: ContextVar[str | None] = ContextVar("agentkit_current_run", default=None)


@dataclass
class Step:
    index: int
    response: Response                      # the PARSED response
    tool_results: list[ToolResult] = field(default_factory=list)


@dataclass
class RunResult:
    output: str
    steps: list[Step]
    usage: Usage
    stopped_reason: str                     # "final" | "max_steps" | "blocked"
    run_id: str = ""


class Agent:
    """An LLM in a loop with tools, memory and a planner.

    Loop (``run``):
      1. emit ``run_start``; apply input guards (M10); add the user message
      2. up to ``max_steps`` times:
         a. raw = llm.generate(memory.messages(), tools=planner.tool_schemas(tools)); accumulate usage
         b. store raw.to_message() in memory (the RAW response, before parsing); emit ``llm_response``
         c. parsed = planner.parse(raw)
         d. if planner.is_final(parsed): record Step(index, parsed) (the final turn counts as a step);
            output = parsed.content or ""; apply output guards; emit ``run_end``; return
         e. for EVERY tool call: emit ``tool_call``; result = tools.execute(call); apply tool-output guards;
            memory.add(planner.observation(result)); emit ``tool_result``
         f. record the Step; if a reflector is set: reflector.maybe_reflect(memory, step_number)
      (Step.index is 0-based; step_number = index + 1)
      3. out of steps → RunResult(output="", stopped_reason="max_steps"); emit ``run_end``

    Every run gets a fresh ``run_id`` (uuid hex). ``parent_run_id`` = CURRENT_RUN.get() at the start of the run;
    set CURRENT_RUN to this run's id while running and reset it afterwards (use the token API, even on exceptions).
    RunResult.steps / usage cover THIS run only.

    Guards (S2-M10), each ``guard(text) -> GuardResult``, applied in order:
      - input_guards: blocked → emit run_end, return RunResult("Blocked: <reason>", [], Usage(), "blocked")
        WITHOUT calling the LLM; otherwise the (possibly rewritten) text is used as the task
      - tool_output_guards: rewrite result.output; blocked → output "Blocked: <reason>", is_error=True
      - output_guards: rewrite the final output; blocked → output "Blocked: <reason>"
    """

    def __init__(
        self,
        llm: BaseLLM,
        *,
        tools: ToolRegistry | Iterable[Tool | Callable] | None = None,
        memory: Memory | None = None,
        planner=None,
        instructions: str = "You are a helpful assistant.",
        max_steps: int = 10,
        name: str = "agent",
        events: EventBus | None = None,
        approve: ApprovalFn | None = None,
        reflector=None,
        input_guards: Iterable = (),
        output_guards: Iterable = (),
        tool_output_guards: Iterable = (),
    ):
        from agentkit.planning import NativePlanner  # local import avoids a cycle

        self.llm = llm
        self.tools = tools if isinstance(tools, ToolRegistry) else ToolRegistry(tools or (), approve=approve)
        self.memory = memory if memory is not None else BufferMemory()
        self.planner = planner or NativePlanner()
        self.instructions = instructions
        self.max_steps = max_steps
        self.name = name
        self.events = events or EventBus()
        self.reflector = reflector
        self.input_guards = list(input_guards)
        self.output_guards = list(output_guards)
        self.tool_output_guards = list(tool_output_guards)
        self._run_id: str = ""
        self._parent_run_id: str | None = None
        self.planner.setup(self.tools)
        self.reset()

    @property
    def system_prompt(self) -> str:
        """instructions + planner.system_prompt(tools), joined by a blank line when the latter is non-empty."""
        raise NotImplementedError

    def reset(self) -> None:
        """Clear memory and add the system prompt as the first message."""
        raise NotImplementedError

    def _emit(self, kind: str, **data) -> None:
        """Emit an event stamped with this agent's name and the current run ids."""
        self.events.emit(Event(kind, data, agent=self.name, run_id=self._run_id, parent_run_id=self._parent_run_id))

    def run(self, task: str) -> RunResult:
        raise NotImplementedError

    def as_tool(self, name: str | None = None, description: str | None = None, fresh: bool = False) -> Tool:
        """(S2-M9) Expose this agent as a Tool(task: str). See multi_agent.agent_as_tool."""
        from agentkit.multi_agent import agent_as_tool

        return agent_as_tool(self, name=name, description=description, fresh=fresh)


_unused = (uuid, Message)
