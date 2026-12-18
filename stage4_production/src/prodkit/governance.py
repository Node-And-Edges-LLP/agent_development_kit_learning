"""Governance: tamper-evident audit log, kill switches, autonomy levels, retention. (S4-P07)

Governance is what lets you answer "what did the agent do, who allowed it, and can we stop it?"
after the fact and in the moment. Google SRE ("AI engineering for reliable operations") asks for
audit trails, graduated autonomy (L0 manual … L4 full) and "Red Button" controls; NIST AI RMF 1.0
(GOVERN / MAP / MEASURE / MANAGE) frames the lifecycle around them.
"""

from __future__ import annotations

import copy
import hashlib
import json
import time
from collections.abc import Callable
from enum import IntEnum
from typing import Any

GENESIS_HASH = "0" * 64
DAY = 86_400.0



class AuditLog:
    """Append-only, hash-chained audit log (tamper-*evident*, not tamper-*proof*).

    ``append(actor, action, details=None)`` adds and returns (a copy of) the entry::

        {"seq": 0, 1, 2 …, "at": clock(), "actor": str, "action": str, "details": dict,
         "prev_hash": hash of the previous entry (GENESIS_HASH for the first), "hash": ...}

    ``hash`` = SHA-256 hex of the canonical JSON (``sort_keys=True, separators=(",", ":"),
    ensure_ascii=False``, UTF-8) of the entry *without* its ``"hash"`` key. ``details`` is
    deep-copied (later mutation by the caller must not change the log); ``None`` becomes ``{}``.

    ``verify(anchor=None) -> bool`` walks the chain and returns False if any entry's ``seq`` is not
    its position, its ``prev_hash`` is not the previous entry's ``hash`` (GENESIS for the first)
    or its ``hash`` does not match its content. That catches edited, deleted (except at the end) and
    reordered entries. Dropping entries *from the end* leaves a valid shorter chain: to catch it,
    pass the ``anchor`` you stored somewhere else (the ``head()`` you saw earlier); then the
    current head must equal it. An empty log verifies True (with no anchor, or with
    ``anchor == GENESIS_HASH``).

    ``head()`` → hash of the last entry, GENESIS_HASH when empty. ``entries()`` → deep copies.
    ``to_jsonl()`` → one ``json.dumps(entry, sort_keys=True)`` line per entry, each ending in
    ``"\\n"`` (``""`` when empty). ``from_entries`` loads stored entries *without* checking
    them (as when you read a log back from disk); call ``verify`` to check.
    """

    def __init__(self, clock: Callable[[], float] = time.time):
        self.clock = clock
        self._entries: list[dict] = []

    @classmethod
    def from_entries(cls, entries: list[dict], clock: Callable[[], float] = time.time) -> AuditLog:
        log = cls(clock)
        log._entries = copy.deepcopy(list(entries))
        return log

    def append(self, actor: str, action: str, details: dict | None = None) -> dict:
        raise NotImplementedError

    def head(self) -> str:
        raise NotImplementedError

    def verify(self, anchor: str | None = None) -> bool:
        raise NotImplementedError

    def entries(self) -> list[dict]:
        raise NotImplementedError

    def to_jsonl(self) -> str:
        raise NotImplementedError


class Halted(Exception):
    """Raised by ``KillSwitch.check``: the agent must stop now. Carries ``scope`` and ``reason``."""

    def __init__(self, scope: str, reason: str):
        super().__init__(f"halted by kill switch {scope!r}: {reason}")
        self.scope = scope
        self.reason = reason


class KillSwitch:
    """"Red Button" controls, checked before every model and tool call.

    Scopes: ``"global"``, ``"tenant:<tenant>"``, ``"agent:<agent_id>"`` (non-empty suffix).
    Any other scope string → ValueError (in ``trip`` and ``reset``).

    * ``trip(scope, reason)`` activates (or re-activates with a new reason) a scope.
    * ``reset(scope)`` clears it; resetting an inactive scope is a no-op.
    * ``check(identity)`` (anything with ``.agent_id`` and ``.tenant``) raises
      ``Halted(scope, reason)`` for the first tripped scope that applies, checking in the order
      global → tenant → agent; returns None if none applies.
    * ``tripped()`` → copy of ``{scope: reason}``.
    """

    def __init__(self) -> None:
        self._tripped: dict[str, str] = {}

    def trip(self, scope: str, reason: str) -> None:
        raise NotImplementedError

    def reset(self, scope: str) -> None:
        raise NotImplementedError

    def check(self, identity: Any) -> None:
        raise NotImplementedError

    def tripped(self) -> dict[str, str]:
        raise NotImplementedError


class AutonomyLevel(IntEnum):
    """Graduated autonomy (Google SRE uses L0 = manual … L4 = full autonomy; the names of the middle
    levels are this repo's)."""

    L0_MANUAL = 0  # agent suggests, a human does everything
    L1_ASSISTED = 1  # agent prepares each action, a human approves every one
    L2_SUPERVISED = 2  # agent acts on low-risk actions alone
    L3_CONDITIONAL = 3  # agent acts alone except on high-risk actions
    L4_FULL = 4  # agent acts alone, except high-risk *irreversible* actions


RISKS = ("low", "medium", "high")


def requires_human(level: AutonomyLevel | int, risk: str, irreversible: bool = False) -> bool:
    """Does this action need a human in the loop? The matrix (True = ask a human):

    ============  =====  ======  ====
    level         low    medium  high
    ============  =====  ======  ====
    L0, L1        yes    yes     yes
    L2            no     yes     yes
    L3            no     no      yes
    L4            no     no      only if ``irreversible``
    ============  =====  ======  ====

    ``irreversible`` matters only at L4 (below L4 a high-risk action already needs a human).
    ``risk`` not in ``RISKS`` → ValueError; ``level`` not a valid ``AutonomyLevel`` → ValueError.
    """
    raise NotImplementedError


class RetentionPolicy:
    """Data retention: ``days`` maps a record category → days to keep.

    A record is a dict with ``"category"`` and ``"at"`` (epoch seconds). It is expired when
    ``clock() - at > days[category] * 86400`` (strictly greater: on the boundary it is kept).
    Categories not in ``days`` use ``default_days``; if that is None they never expire
    (deleting data you have no policy for is a governance failure too).

    * ``expired(records)`` → the expired records (same objects, input order).
    * ``purge(records)``   → the records to keep (same objects, input order).
    """

    def __init__(self, days: dict[str, int], clock: Callable[[], float] = time.time,
                 default_days: int | None = None):
        self.days = dict(days)
        self.clock = clock
        self.default_days = default_days

    def expired(self, records: list[dict]) -> list[dict]:
        raise NotImplementedError

    def purge(self, records: list[dict]) -> list[dict]:
        raise NotImplementedError


_ = (hashlib, json)  # used by your implementation
