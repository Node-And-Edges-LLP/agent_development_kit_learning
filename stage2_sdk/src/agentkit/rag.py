"""Embeddings, vector search and retrieval. (S2-M2, retrieval_tool in S2-M3)"""

from __future__ import annotations

import json
import urllib.request
import uuid
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable


@runtime_checkable
class Embedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class OpenAICompatEmbedder:
    """POST {base_url}/embeddings {"model", "input": [texts]} → [d["embedding"] for d in data] (sorted by "index")."""

    def __init__(self, model: str, base_url: str = "http://localhost:11434/v1", api_key: str = "no_key"):
        self.model, self.base_url, self.api_key = model, base_url.rstrip("/"), api_key

    def embed(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError


def cosine(a: list[float], b: list[float]) -> float:
    """Cosine similarity; returns 0.0 if either vector has zero norm."""
    raise NotImplementedError


def chunk_text(text: str, size: int = 800, overlap: int = 100) -> list[str]:
    """Character chunks of ``size`` with ``overlap`` (step = size - overlap). Stop after the first chunk that reaches
    the end of the text. ValueError if overlap >= size. Empty text → []."""
    raise NotImplementedError


@dataclass
class Hit:
    id: str
    text: str
    score: float
    metadata: dict = field(default_factory=dict)


class InMemoryVectorStore:
    def __init__(self, embedder: Embedder):
        self.embedder = embedder
        self._rows: list[tuple[str, str, list[float], dict]] = []  # (id, text, vector, metadata)

    def __len__(self) -> int:
        return len(self._rows)

    def add(self, texts: list[str], metadatas: list[dict] | None = None) -> list[str]:
        """Embed in ONE embedder call; store; return generated ids."""
        raise NotImplementedError

    def search(self, query: str, k: int = 4, where: dict | None = None) -> list[Hit]:
        """Top-k by cosine. ``where`` filters on exact metadata matches before ranking."""
        raise NotImplementedError


def retrieval_tool(store: InMemoryVectorStore, k: int = 4, name: str = "search_docs",
                   description: str = "Search the knowledge base. Returns the most relevant passages."):
    """(S2-M3) A Tool(query: str) returning hits formatted as '[1] (source: <metadata.source or id>) <text>' lines.
    RAG-as-a-tool lets the *agent* decide when to retrieve (vs RAG-as-memory, which always retrieves)."""
    raise NotImplementedError


_unused = (json, urllib.request, uuid)
