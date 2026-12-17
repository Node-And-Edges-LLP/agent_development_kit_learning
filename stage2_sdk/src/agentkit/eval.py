"""Evaluation: benchmarks, scorers, evaluator, reports. (S2-M8)"""

from __future__ import annotations

import json
import re
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Callable

Scorer = Callable[[str, "Example"], float]


@dataclass
class Example:
    task: str
    expected: Any = None
    check: Callable[[str], bool] | None = None
    metadata: dict = field(default_factory=dict)


@dataclass
class Benchmark:
    name: str
    examples: list[Example]


def normalize(text: str) -> str:
    """lowercase, collapse whitespace, strip, drop trailing punctuation (.!?)"""
    raise NotImplementedError


def exact_match(prediction: str, example: Example) -> float:
    raise NotImplementedError


def contains(prediction: str, example: Example) -> float:
    raise NotImplementedError


def programmatic(prediction: str, example: Example) -> float:
    raise NotImplementedError


def llm_judge(llm, rubric: str = "Score how well the response answers the task, given the expected answer.") -> Scorer:
    """Scorer asking ``llm`` for a 0–1 score; parses the first number, clamps to [0, 1]; unparseable → 0."""
    raise NotImplementedError


@dataclass
class ExampleResult:
    task: str
    prediction: str
    score: float
    passed: bool
    steps: int = 0
    tokens: int = 0
    latency_s: float = 0.0
    error: str | None = None
    trial: int = 0


@dataclass
class Report:
    name: str
    results: list[ExampleResult]

    @property
    def pass_rate(self) -> float:
        raise NotImplementedError

    @property
    def avg_steps(self) -> float:
        raise NotImplementedError

    @property
    def avg_tokens(self) -> float:
        raise NotImplementedError

    def to_json(self) -> str:
        """{"name", "pass_rate", "avg_steps", "avg_tokens", "results": [...]}"""
        raise NotImplementedError


class Evaluator:
    """Runs ``agent_factory()`` (a NEW agent per example and trial) on every example ``trials`` times.
    steps/tokens come from the RunResult. Exceptions → score 0, error=repr(exc)."""

    def __init__(self, agent_factory: Callable[[], Any], scorer: Scorer, trials: int = 1, threshold: float = 0.5):
        self.agent_factory, self.scorer, self.trials, self.threshold = agent_factory, scorer, trials, threshold

    def run(self, benchmark: Benchmark) -> Report:
        raise NotImplementedError


_unused = (json, re, time, asdict)
