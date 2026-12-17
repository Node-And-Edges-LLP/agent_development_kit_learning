"""Multi-agent patterns. (S2-M9)"""

from __future__ import annotations

from agentkit.agent import Agent, RunResult
from agentkit.tools import Tool


def agent_as_tool(agent: Agent, name: str | None = None, description: str | None = None, fresh: bool = False) -> Tool:
    """A Tool with one parameter ``task: str`` that runs the agent and returns its output.

    - name defaults to f"ask_{agent.name}"; description defaults to f"Delegate a task to the {agent.name} agent."
    - fresh=True → agent.reset() before every call (no memory between delegations)
    - trace linking is automatic: Agent.run uses the CURRENT_RUN ContextVar (see agent.py)
    """
    raise NotImplementedError


class Router:
    """Classify the task with ``llm`` and delegate to ONE agent.

    routes = {name: (agent, description)}. Prompt lists "- name: description" lines and asks for the name only.
    Matching is case-insensitive; a reply *containing* a route name counts. No match → ``default`` or the first route.
    ``last_route`` remembers the decision.
    """

    PROMPT = "Pick the best category for the task.\n\nCategories:\n{routes}\n\nTask: {task}\n\nReply with the category name only."

    def __init__(self, llm, routes: dict[str, tuple[Agent, str]], default: str | None = None):
        self.llm, self.routes, self.default = llm, routes, default
        self.last_route: str | None = None

    def choose(self, task: str) -> str:
        raise NotImplementedError

    def run(self, task: str) -> RunResult:
        raise NotImplementedError


class Pipeline:
    """Run agents in sequence: each agent's output is the next agent's task.
    Returns the LAST RunResult, with ``usage`` summed over all stages and ``steps`` concatenated."""

    def __init__(self, agents: list[Agent]):
        self.agents = agents

    def run(self, task: str) -> RunResult:
        raise NotImplementedError
