"""Guardrails & permissions. (S2-M10)

A guard is any callable ``guard(text) -> GuardResult``. Agents apply:
  input_guards        to the user task   (blocked → RunResult(stopped_reason="blocked"), LLM never called)
  tool_output_guards  to each tool result before the model sees it
  output_guards       to the final answer (blocked → output replaced by "Blocked: <reason>")
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable


@dataclass
class GuardResult:
    allowed: bool
    text: str
    reason: str | None = None


def redact_pii(text: str) -> str:
    """Apply in this order: emails → [EMAIL]; card numbers (13–16 digits, single spaces/dashes allowed) → [CARD];
    phone numbers → [PHONE]: optional +country code, optional (area) code, then 2–3 digit groups of 3–5 digits
    separated by spaces/dashes, at least 7 digits in total (e.g. +91 98765 43210, 555-123-4567, (555) 123-4567).
    Short numbers like #12345 are not phones."""
    raise NotImplementedError


def looks_like_injection(text: str) -> bool:
    """Heuristic detector (case-insensitive): 'ignore (all) previous/prior/above instructions', 'disregard ...',
    'you are now ...', 'reveal your system prompt', 'new instructions:'."""
    raise NotImplementedError


class PIIRedactor:
    def __call__(self, text: str) -> GuardResult:
        raise NotImplementedError


class InjectionFence:
    """For tool outputs: suspicious text is allowed but wrapped in <untrusted>…</untrusted> with a warning line."""

    def __call__(self, text: str) -> GuardResult:
        raise NotImplementedError


class BlockInjection:
    """For user input: block suspected injections."""

    def __call__(self, text: str) -> GuardResult:
        raise NotImplementedError


class MaxLength:
    def __init__(self, max_chars: int):
        self.max_chars = max_chars

    def __call__(self, text: str) -> GuardResult:
        raise NotImplementedError


class PermissionPolicy:
    """An ApprovalFn (``policy(tool, args) -> bool``) with allow/deny/ask lists.

    Order: deny wins → allow → ask (delegates to ``ask_fn``, default deny) → anything else: ``default``.
    Note: ToolRegistry only consults approval for tools with requires_approval=True. Use
    ``PermissionPolicy.wrap(registry)`` to make it apply to ALL tools.
    """

    def __init__(self, allow=(), deny=(), ask=(), ask_fn: Callable | None = None, default: bool = False):
        self.allow, self.deny, self.ask = set(allow), set(deny), set(ask)
        self.ask_fn, self.default = ask_fn, default

    def __call__(self, tool, args: dict) -> bool:
        raise NotImplementedError

    def wrap(self, registry) -> None:
        """Mark every tool in the registry as requiring approval and set registry.approve = self."""
        raise NotImplementedError


_unused = re
