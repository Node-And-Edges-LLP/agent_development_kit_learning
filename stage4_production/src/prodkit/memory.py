"""Advanced memory: scored retrieval, conflict resolution with provenance, decay-based forgetting. (S4-P02)

Stage 1/2 memory appended facts and searched them. Production memory must also decide WHICH memories
matter now (recency × importance × relevance), what to do when a new fact contradicts an old one
(supersede it but keep the old one for audit), where each memory came from (so an untrusted source can be
filtered out: memory poisoning is a real attack), and when to forget.

Sources (verified 2026-12-18):
- Park et al., "Generative Agents", arXiv 2304.03442, §4.1 (retrieval): score = recency + importance +
  relevance, recency = exponential decay 0.995 per hour since last retrieval, each min-max normalised to
  [0, 1], all weights 1.
- Chhikara et al., "Mem0", arXiv 2504.19413: memory operations ADD / UPDATE / DELETE / NOOP.
- Packer et al., "MemGPT", arXiv 2310.08560 (memory tiers).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass

Similarity = Callable[[str, str], float]


@dataclass
class MemoryRecord:
    """One stored fact. ``importance`` is 1–10 (Generative Agents' poignancy scale). Times are clock seconds.
    ``source`` says where it came from (``"user"``, ``"tool:web"``, …). ``superseded_by`` is the id of the
    record that replaced it, or ``None`` while it is active."""

    id: str
    key: str
    text: str
    importance: float
    created_at: float
    last_accessed: float
    source: str
    superseded_by: str | None = None

    @property
    def active(self) -> bool:
        return self.superseded_by is None


class MemoryStore:
    """Keyed long-term memory with Generative-Agents retrieval and Mem0-style updates.

    ``similarity(query, text) -> float`` is injected (embeddings in production; word overlap in tests).
    ``clock()`` returns seconds. ``decay`` is the recency factor PER HOUR.
    Record ids are ``"m1"``, ``"m2"``, … in creation order.
    """

    def __init__(self, similarity: Similarity, clock: Callable[[], float], decay: float = 0.995):
        self.similarity = similarity
        self.clock = clock
        self.decay = decay
        self.records: list[MemoryRecord] = []   # every record ever stored and not pruned, creation order

    def remember(self, key: str, text: str, importance: float = 5,
                 source: str = "user") -> MemoryRecord:
        """Store a fact under ``key`` and return the record that is now active for that key.

        - ``importance`` outside ``[1, 10]`` → ``ValueError``.
        - No active record for ``key`` → ADD a new record (``created_at = last_accessed = clock()``).
        - Active record with the SAME text → NOOP/refresh: no new record; set its ``last_accessed = clock()``
          and ``importance = max(old, new)``; return it.
        - Active record with a DIFFERENT text → UPDATE: add a new record and set the old record's
          ``superseded_by`` to the new id. The old record is kept (provenance), it just stops being active.
        """
        raise NotImplementedError

    def active(self) -> list[MemoryRecord]:
        """Active (not superseded) records, in creation order."""
        raise NotImplementedError

    def history(self, key: str) -> list[MemoryRecord]:
        """Every record ever stored under ``key`` (active or superseded), oldest first. ``[]`` if none."""
        raise NotImplementedError

    def recall(self, query: str, k: int = 3,
               sources: Iterable[str] | None = None) -> list[MemoryRecord]:
        """Top-``k`` ACTIVE records for ``query``, best first (Generative Agents §4.1).

        Candidates: active records, restricted to ``source in sources`` when ``sources`` is given (use this to
        keep untrusted memories out of a sensitive prompt). For each candidate compute

        - recency    = ``decay ** hours_since(last_accessed)``
        - importance = ``record.importance``
        - relevance  = ``similarity(query, record.text)``

        min-max normalise each of the three over the candidates to ``[0, 1]`` (if all candidates have the same
        value, that component is 0 for all) and rank by the plain sum. Ties: the more recently CREATED record
        first. Set ``last_accessed = clock()`` on the returned records only. ``k <= 0`` → ``[]``.
        """
        raise NotImplementedError

    def prune(self, older_than_hours: float, min_importance: float) -> list[MemoryRecord]:
        """Decay-based forgetting. Remove every ACTIVE record that was last accessed MORE than
        ``older_than_hours`` ago AND has ``importance < min_importance``, together with the superseded records
        of the same key (the whole provenance chain is forgotten). Important or recently used memories
        survive. Returns the removed active records, in creation order."""
        raise NotImplementedError
