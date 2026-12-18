"""Context engineering: token budgets, assembly, compaction, tool-result clearing. (S4-P02)

The context window is a scarce, degrading resource: models get worse as it fills ("context rot") and
attend least to the middle of long inputs ("Lost in the Middle"). A production harness therefore
*assembles* each request under an explicit token budget, *compacts* old turns into a summary, and *clears*
stale tool outputs, without ever breaking an assistant tool-call ⇄ tool-result pair (providers reject those).

Sources (verified 2026-12-18):
- Anthropic, "Effective context engineering for AI agents" (2025-09-29): compaction, structured notes,
  just-in-time retrieval, tool-result clearing.
  https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents
- Liu et al., "Lost in the Middle", arXiv 2307.03172. Chroma, "Context Rot" (2025-07-14).

Vocabulary used below: a **tool group** is an assistant message with non-empty ``tool_calls`` followed by
the consecutive ``role == "tool"`` messages that answer it. Every other message is a group of one.
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

Estimator = Callable[[dict | str], int]

MEMORY_HEADER = "Relevant memories:"
SUMMARY_HEADER = "Summary of earlier conversation:"


def estimate_tokens(msg_or_text: dict | str) -> int:
    """Rough token estimate (provided, not an exercise). ~4 characters per token.

    - ``str`` → ``ceil(len(text) / 4)``.
    - message dict → ``4 + ceil(len(text) / 4)`` where ``text`` is the content (``None`` → ``""``) plus,
      when present, ``json.dumps(tool_calls, sort_keys=True)``. The 4 covers role / framing overhead.

    Real systems use the provider's token-counting endpoint or tokenizer; the algorithms below only need
    *some* monotone estimate, so everything takes ``estimator=`` and tests inject their own.
    """
    if isinstance(msg_or_text, str):
        return math.ceil(len(msg_or_text) / 4)
    text = msg_or_text.get("content") or ""
    if not isinstance(text, str):
        text = json.dumps(text, sort_keys=True)
    if msg_or_text.get("tool_calls"):
        text += json.dumps(msg_or_text["tool_calls"], sort_keys=True)
    return 4 + math.ceil(len(text) / 4)


class ContextOverflow(Exception):
    """The mandatory parts of the context (system prompt + task) don't fit in the budget."""


@dataclass
class Assembled:
    """Result of ``ContextAssembler.assemble``.

    ``messages``: ready to send. ``tokens``: ``sum(estimator(m) for m in messages)``.
    ``dropped``: ``{"memories": int, "history": int}``: how many memories / history MESSAGES were left out.
    """

    messages: list[dict]
    tokens: int
    dropped: dict[str, int] = field(default_factory=lambda: {"memories": 0, "history": 0})


class ContextAssembler:
    """Builds one model request under a token budget: ``budget = max_tokens - reserve_output``.

    ``assemble(system, task, history=(), memories=())`` returns messages in this order::

        {"role": "system", "content": system}
        {"role": "system", "content": "Relevant memories:\\n- <text>\\n- <text>"}   (only if ≥1 memory fits)
        ...history (kept part, chronological order preserved)...
        {"role": "user", "content": task}

    Filling rules, in priority order (every "fits" means the total estimate of ALL messages chosen so far,
    including the one being considered, is ``<= budget``):

    1. system + task are mandatory. If they alone don't fit → raise ``ContextOverflow``.
    2. memories are ``(text, score)`` pairs. Consider them by score, highest first (ties keep input order).
       Add each to the single memory message while the whole memory message still fits; STOP at the first one
       that doesn't (a lower-scored memory never gets in ahead of a higher-scored one). The memory message is
       re-estimated as a whole each time (``estimator`` of the message dict).
    3. history is filled NEWEST-first, one tool group at a time (see module docstring). A group is kept or
       dropped as a whole; STOP at the first group that doesn't fit (no gaps in the recent history).
       A ``tool`` message with no matching assistant ``tool_calls`` before it in ``history`` (an orphan, e.g.
       left over from an earlier truncation) is always dropped: providers reject orphaned tool results.

    ``dropped["memories"]`` counts memories not included; ``dropped["history"]`` counts history messages not
    included (orphans included). The input lists are never mutated.
    """

    def __init__(self, max_tokens: int, reserve_output: int = 0, estimator: Estimator = estimate_tokens):
        self.max_tokens = max_tokens
        self.reserve_output = reserve_output
        self.estimator = estimator

    @property
    def budget(self) -> int:
        return self.max_tokens - self.reserve_output

    def assemble(self, system: str, task: str, history: Iterable[dict] = (),
                 memories: Iterable[tuple[str, float]] = ()) -> Assembled:
        raise NotImplementedError


def tool_groups(history: list[dict]) -> list[list[int]]:
    """Split ``history`` into groups of indices, in order (see module docstring).

    An assistant message with non-empty ``tool_calls`` starts a group; the consecutive ``tool`` messages
    after it whose ``tool_call_id`` is one of its call ids join that group. Any other message (including an
    orphan ``tool`` message) is its own group. Example: roles ``[user, assistant+calls, tool, tool, assistant]``
    → ``[[0], [1, 2, 3], [4]]``.
    """
    raise NotImplementedError


def compact(history: list[dict], keep_last: int,
            summarize: Callable[[list[dict]], str]) -> list[dict]:
    """Replace older messages with ONE summary message; keep (about) the last ``keep_last`` verbatim.

    - ``len(history) <= keep_last`` → return a new list with the same messages (``summarize`` not called).
    - Otherwise the cut point is ``len(history) - keep_last``. If that index falls INSIDE a tool group, move
      it back to the start of that group so the whole group is kept verbatim. If the cut point ends up at 0,
      nothing is summarised: return a copy as above.
    - ``summarize(older_messages)`` is called once with the messages before the cut point, and the result is
      ``[{"role": "system", "content": SUMMARY_HEADER + "\\n" + summary}] + history[cut:]``.

    Never mutates ``history``.
    """
    raise NotImplementedError


def clear_tool_results(history: list[dict], keep_last: int = 2,
                       placeholder: str = "[tool result cleared]") -> list[dict]:
    """Tool-result clearing (Anthropic "context editing"): replace the ``content`` of every ``tool``
    message except the LAST ``keep_last`` tool messages with ``placeholder``.

    The messages themselves stay (same roles, ``tool_call_id``, order), so every tool call keeps its result
    and the conversation stays valid. Returns a new list; changed messages are new dicts; the input list and
    its dicts are never mutated. ``keep_last=0`` clears every tool result.
    """
    raise NotImplementedError
