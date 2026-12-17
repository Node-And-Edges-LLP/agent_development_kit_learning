"""LLM clients. (S2-M1)

``OpenAICompatLLM`` talks to any OpenAI-compatible ``/chat/completions`` endpoint using only the stdlib.
The network call goes through an injectable ``transport`` so the client is testable offline.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Callable, Iterator, Protocol, runtime_checkable

from agentkit.errors import LLMError
from agentkit.retry import RetryPolicy
from agentkit.types import Message, Response

# transport(url, headers, body, timeout) -> decoded JSON dict
Transport = Callable[[str, dict, dict, float], dict]


@runtime_checkable
class BaseLLM(Protocol):
    def generate(self, messages: list[Message], tools: list[dict] | None = None, **params) -> Response: ...


def urllib_transport(url: str, headers: dict, body: dict, timeout: float) -> dict:
    """Default transport. Converts HTTPError → LLMError(status=code, body=text) and URLError → LLMError(status=None)."""
    raise NotImplementedError


class OpenAICompatLLM:
    def __init__(
        self,
        model: str,
        base_url: str = "http://localhost:11434/v1",
        api_key: str = "no_key",
        *,
        think: bool | None = None,
        timeout: float = 60.0,
        retry: RetryPolicy | None = None,
        transport: Transport | None = None,
        **defaults,
    ):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.think = think
        self.timeout = timeout
        self.retry = retry
        self.transport = transport or urllib_transport
        self.defaults = defaults

    @classmethod
    def from_env(cls, **overrides) -> OpenAICompatLLM:
        """Build from LLM_MODEL / LLM_BASE_URL / LLM_API_KEY environment variables (overrides win)."""
        raise NotImplementedError

    # ---- pure -------------------------------------------------------------------
    def build_body(self, messages: list[Message], tools: list[dict] | None = None, **params) -> dict:
        """{"model", "messages": [m.to_openai()...], **defaults, **params} + "tools" if non-empty
        + reasoning_effort ("medium" if think, "none" if think is False, omitted if None)."""
        raise NotImplementedError

    def parse_response(self, data: dict) -> Response:
        """Wire JSON → Response (content, reasoning|reasoning_content, ALL tool_calls, usage, finish_reason, model).
        Missing usage → Usage()."""
        raise NotImplementedError

    @staticmethod
    def parse_sse_line(line: str) -> str | None:
        """'data: {...delta...}' → content delta; 'data: [DONE]', blanks, comments → None."""
        raise NotImplementedError

    # ---- I/O --------------------------------------------------------------------
    def generate(self, messages: list[Message], tools: list[dict] | None = None, **params) -> Response:
        """POST via self.transport (wrapped in self.retry.call if a policy is set) and parse."""
        raise NotImplementedError

    def stream(self, messages: list[Message], **params) -> Iterator[str]:
        """Yield content deltas (uses urllib directly; not covered by spec tests)."""
        raise NotImplementedError


_unused = (json, os, urllib.error, urllib.request)  # imports your implementation will likely need
