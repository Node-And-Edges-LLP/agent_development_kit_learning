"""MCP client adapter: expose an MCP server's tools as agentkit Tools. (S2-M6)

Requires the optional dependency:  uv sync --extra mcp   (or `uv add mcp`)
"""

from __future__ import annotations

from agentkit.tools import Tool


class MCPToolSource:
    """Connects to a stdio MCP server.

    >>> with MCPToolSource(command="python", args=["server.py"]) as source:
    ...     agent = Agent(llm, tools=source.tools())

    Design goals beyond Stage 1:
      - ONE long-lived session (started in __enter__, closed in __exit__), not a subprocess per call
        (hint: run an asyncio loop in a background thread and submit coroutines with run_coroutine_threadsafe)
      - Tool.parameters comes straight from the server's input schema
        (``tool.input_schema`` in mcp 2.x, ``tool.inputSchema`` in 1.x)
      - tool errors (``result.is_error``; ``isError`` in mcp 1.x) are raised as exceptions so ToolRegistry turns them into error observations
    """

    def __init__(self, command: str, args: list[str] | None = None, env: dict | None = None):
        self.command, self.args, self.env = command, list(args or []), env

    def __enter__(self) -> MCPToolSource:
        raise NotImplementedError

    def __exit__(self, *exc) -> None:
        raise NotImplementedError

    def tools(self) -> list[Tool]:
        raise NotImplementedError
