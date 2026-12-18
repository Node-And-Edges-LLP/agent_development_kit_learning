"""Wire protocols between agents: JSON-RPC 2.0, A2A tasks/Agent Cards, MCP auth. (S4-P10)

Agents talk to tools (MCP) and to other agents (A2A) over JSON-RPC 2.0. Production failures live
at these seams: malformed or mismatched responses, illegal task-state changes, tokens sent to the
wrong server, DNS-rebinding through a missing Origin check. This module is the defensive,
spec-checked edge. Keep it small; the specs are the source of truth:
  * JSON-RPC 2.0: https://www.jsonrpc.org/specification
  * A2A 1.0.0: https://a2a-protocol.org/latest/specification/
  * MCP 2026-07-28 authorization/transport:
    https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization
(all checked 2026-12-18)
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

# ------------------------------------------------------------------ JSON-RPC 2.0
PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603


class RpcError(Exception):
    """A JSON-RPC error: either returned by the server or detected while parsing the response."""

    def __init__(self, code: int, message: str, data: Any = None):
        super().__init__(f"[{code}] {message}")
        self.code = code
        self.message = message
        self.data = data

    def to_dict(self) -> dict:
        err: dict[str, Any] = {"code": self.code, "message": self.message}
        if self.data is not None:
            err["data"] = self.data
        return err


def make_request(method: str, params: dict | list | None = None,
                 id: str | int | None = None) -> dict:
    """Build a request object ``{"jsonrpc": "2.0", "method", ["params"], ["id"]}``.
    ``params`` is omitted when None and must otherwise be a dict or list (``TypeError``).
    ``id=None`` makes a *notification*: the "id" member is omitted entirely (spec §4.1)."""
    raise NotImplementedError


def make_result(id: str | int | None, result: Any) -> dict:
    """``{"jsonrpc": "2.0", "result": result, "id": id}``."""
    return {"jsonrpc": "2.0", "result": result, "id": id}


def make_error(id: str | int | None, code: int, message: str, data: Any = None) -> dict:
    """``{"jsonrpc": "2.0", "error": {"code", "message", ["data"]}, "id": id}``; "data" only when
    not None. ``id`` is None when the request id couldn't be read (e.g. a parse error)."""
    raise NotImplementedError


def parse_response(raw: str | bytes | dict, expected_id: str | int) -> Any:
    """Validate a response to the request with ``expected_id`` and return its ``result``.

    Raise :class:`RpcError`, checked in this order:
    1. ``raw`` is text that isn't valid JSON → ``PARSE_ERROR``.
    2. Not a JSON object (a batch list, a string, …), ``jsonrpc != "2.0"``, or not exactly one
       of "result" / "error" → ``INVALID_REQUEST`` (the response is malformed).
    3. An "error" member: if it isn't an object with an int "code" and a str "message" →
       ``INVALID_REQUEST``; else, when its id is ``expected_id`` or null, raise
       ``RpcError(code, message, data)`` with the SERVER's values.
    4. ``id != expected_id`` (a response to some other request) → ``INTERNAL_ERROR`` with a
       message containing "id mismatch". (Documented choice: the spec defines no client-side
       code for this, so we use -32603.)
    """
    raise NotImplementedError


# ------------------------------------------------------------------ A2A 1.0.0
class TaskState:
    """A2A task states. The 1.0 JSON binding may spell them as protobuf enum names
    (``TASK_STATE_INPUT_REQUIRED``); :func:`normalize_state` maps those to these values."""

    SUBMITTED = "submitted"
    WORKING = "working"
    INPUT_REQUIRED = "input-required"
    AUTH_REQUIRED = "auth-required"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELED = "canceled"
    REJECTED = "rejected"


ALL_STATES = frozenset({TaskState.SUBMITTED, TaskState.WORKING, TaskState.INPUT_REQUIRED,
                        TaskState.AUTH_REQUIRED, TaskState.COMPLETED, TaskState.FAILED,
                        TaskState.CANCELED, TaskState.REJECTED})
TERMINAL = frozenset({TaskState.COMPLETED, TaskState.FAILED, TaskState.CANCELED,
                      TaskState.REJECTED})
INTERRUPTED = frozenset({TaskState.INPUT_REQUIRED, TaskState.AUTH_REQUIRED})

# Documented choice (the spec names the states; this map is our stricter reading of it).
ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    TaskState.SUBMITTED: frozenset({TaskState.WORKING, TaskState.COMPLETED, TaskState.FAILED,
                                    TaskState.CANCELED, TaskState.REJECTED}),
    TaskState.WORKING: frozenset({TaskState.COMPLETED, TaskState.FAILED, TaskState.CANCELED,
                                  TaskState.INPUT_REQUIRED, TaskState.AUTH_REQUIRED}),
    TaskState.INPUT_REQUIRED: frozenset({TaskState.WORKING, TaskState.FAILED,
                                         TaskState.CANCELED}),
    TaskState.AUTH_REQUIRED: frozenset({TaskState.WORKING, TaskState.FAILED,
                                        TaskState.CANCELED}),
    **{s: frozenset() for s in TERMINAL},
}


class InvalidTransition(Exception):
    """An A2A task state change that the transition map forbids."""


def normalize_state(s: str) -> str:
    """``"TASK_STATE_INPUT_REQUIRED"`` → ``"input-required"``; lowercase values pass through.
    ``ValueError`` for anything that isn't a known state."""
    raise NotImplementedError


class TaskStateMachine:
    """Tracks one A2A task's state. ``history`` lists every state, starting with the initial one."""

    def __init__(self, state: str = TaskState.SUBMITTED):
        self.state = normalize_state(state)
        self.history: list[str] = [self.state]

    @property
    def is_terminal(self) -> bool:
        return self.state in TERMINAL

    def transition(self, new: str) -> str:
        """Move to ``new`` (normalised with :func:`normalize_state`) and return it.

        * Same state again while non-terminal (e.g. a repeated "working" status update) → no-op:
          return it, don't append to history.
        * Allowed by :data:`ALLOWED_TRANSITIONS` → update ``state``, append to ``history``.
        * Anything else, including ANY change out of a terminal state or an unknown state →
          :class:`InvalidTransition`, and the state is unchanged.
        """
        raise NotImplementedError


def agent_card_url(base_url: str) -> str:
    """Where an agent publishes its Agent Card: ``<origin>/.well-known/agent-card.json``.
    Well-known URIs live at the ORIGIN root (RFC 8615), so any path, query or fragment in
    ``base_url`` is dropped: ``https://a.example/api/v1`` → ``https://a.example/.well-known/agent-card.json``.
    ``ValueError`` if ``base_url`` has no scheme or host."""
    raise NotImplementedError


class AgentCardError(ValueError):
    """An Agent Card that's missing required fields or has fields of the wrong type."""


@dataclass
class AgentSkill:
    id: str
    name: str
    tags: list[str]
    description: str = ""


@dataclass
class AgentCard:
    """The subset of an A2A Agent Card that routing needs. ``url`` is the preferred endpoint."""

    name: str
    version: str
    url: str
    skills: list[AgentSkill]
    description: str = ""
    capabilities: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: dict) -> AgentCard:
        """Validate and build a card from its JSON dict; raise :class:`AgentCardError` naming the
        problem otherwise. Required: ``name`` (non-empty str), ``version`` (str), ``skills``
        (list; each skill a dict with str ``id``, str ``name`` and ``tags``: list of str), and an
        endpoint: either ``url`` (str) or ``supportedInterfaces`` (non-empty list of dicts with
        a str ``url``; the first one becomes ``url``). Documented choice: A2A 1.0 moved endpoints
        into ``supportedInterfaces``; older cards have a top-level ``url``, so accept both.
        Optional: ``description``, ``capabilities``."""
        raise NotImplementedError


def select_agents(cards: Iterable[AgentCard], tag: str) -> list[AgentCard]:
    """Cards with at least one skill tagged ``tag`` (case-insensitive), in input order."""
    raise NotImplementedError


# ------------------------------------------------------------------ MCP auth & transport
MCP_PROTOCOL_VERSION = "2026-07-28"
MCP_PROTOCOL_VERSION_HEADER = "MCP-Protocol-Version"

_AUTH_PARAM = re.compile(r'\s*([A-Za-z0-9_\-]+)\s*=\s*("(?:[^"\\]|\\.)*"|[^,\s]*)\s*(,|$)')


def parse_www_authenticate(header: str) -> dict[str, str]:
    """Parse ONE ``WWW-Authenticate`` challenge (RFC 9110 §11.6.1) as an MCP server sends it on
    401/403, e.g. ``Bearer resource_metadata="https://mcp.example/.well-known/oauth-protected-
    resource", scope="files:read"``.

    Return ``{"scheme": <as written>, <param>: <value>, ...}``: param names lowercased; values
    unquoted, with backslash escapes inside quotes resolved. A scheme with no params gives just
    ``{"scheme": ...}``. ``ValueError`` for an empty header or unparsable params.
    MCP clients use ``resource_metadata`` (RFC 9728) to discover the authorization server, and
    ``scope`` / ``error="insufficient_scope"`` for step-up authorization."""
    raise NotImplementedError


def canonical_resource_uri(url: str) -> str:
    """The canonical MCP server URI used as the OAuth ``resource`` parameter (RFC 8707) and as
    the token audience: lowercase scheme and host, keep port, path and query as they are, drop
    the fragment and a trailing ``/`` (``https://MCP.Example.com/`` → ``https://mcp.example.com``,
    ``https://mcp.example.com/server/mcp/`` → ``https://mcp.example.com/server/mcp``).
    ``ValueError`` if not absolute (needs scheme and host)."""
    raise NotImplementedError


def check_origin(origin: str | None, allowed: Iterable[str]) -> bool:
    """DNS-rebinding defence for a Streamable HTTP MCP server. The spec says servers MUST
    validate ``Origin`` and answer 403 when it is present and not allowed.

    * ``origin`` None or "" (non-browser clients send none) → True.
    * Otherwise True only if it equals one of ``allowed``, comparing scheme and host
      case-insensitively and ignoring a trailing "/". The literal ``"null"`` origin is only
      allowed if ``"null"`` itself is listed."""
    raise NotImplementedError
