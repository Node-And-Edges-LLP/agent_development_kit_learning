"""Shared helpers for the Stage 1 notebooks.

You do NOT need to modify this file. It provides:

- ``llm_config()``: reads your LLM settings from the repo-root ``.env``.
- ``ScriptedLLM``: a fake LLM that replays canned replies, so you can test agent logic
  offline, deterministically and without spending tokens. (This is how real SDKs test too.)
- ``check(name, fn)``: runs a check and prints ✅ / ❌.
- ``complete("Mxx")``: if all checks in this notebook passed, ticks the module in PROGRESS.md.
- ``server_up()``: whether your LLM endpoint is reachable (live cells skip when it's not).
"""

from __future__ import annotations

import importlib
import json
import os
import sys
import traceback
import urllib.request
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

_RESULTS: dict[str, bool] = {}


# --------------------------------------------------------------------------- config
def _read_env() -> dict[str, str]:
    env: dict[str, str] = {}
    path = ROOT / ".env"
    if not path.exists():
        path = ROOT / ".env.example"
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            env[key.strip()] = value.strip()
    return env


def llm_config(text_only: bool = False) -> dict[str, str]:
    """Return ``{"model", "base_url", "api_key"}`` from ``.env`` (env vars win).

    text_only=True picks ``LLM_MODEL_TEXT_ONLY``: a model without native tool calling,
    used in the prompt-based tools / ReAct modules.
    """
    env = {**_read_env(), **{k: v for k, v in os.environ.items() if k.startswith(("LLM_", "EMBED_", "JUDGE_"))}}
    model = env.get("LLM_MODEL", "gemma4:e4b")
    if text_only and env.get("LLM_MODEL_TEXT_ONLY"):
        model = env["LLM_MODEL_TEXT_ONLY"]
    return {
        "model": model,
        "base_url": env.get("LLM_BASE_URL", "http://localhost:11434/v1").rstrip("/"),
        "api_key": env.get("LLM_API_KEY", "no_key"),
    }


def embed_config() -> dict[str, str]:
    cfg = llm_config()
    env = _read_env()
    return {"model": env.get("EMBED_MODEL", "nomic-embed-text"), "base_url": cfg["base_url"]}


def server_up(timeout: float = 2.0) -> bool:
    """True if the configured endpoint answers ``GET /models``."""
    cfg = llm_config()
    req = urllib.request.Request(
        f"{cfg['base_url']}/models", headers={"Authorization": f"Bearer {cfg['api_key']}"}
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout):
            return True
    except Exception:
        return False


# --------------------------------------------------------------------------- fake LLM
class ScriptedLLM:
    """A fake LLM that returns pre-written replies in order.

    >>> llm = ScriptedLLM(["Hello!", {"content": "", "tool_call": {...}}])
    >>> llm.generate(messages).content
    'Hello!'

    Each reply is a string (becomes ``content``) or a dict of ``Response`` fields.
    Every call is recorded in ``llm.calls`` (a list of ``{"messages", "tools"}``) so you
    can assert on *what your agent sent* to the model.

    ``response_cls`` defaults to ``tiny.llm.Response`` (which you build in M02).
    """

    def __init__(self, replies: list[str | dict], response_cls: type | None = None):
        self.replies = list(replies)
        self.calls: list[dict[str, Any]] = []
        self._response_cls = response_cls

    @property
    def response_cls(self) -> type:
        if self._response_cls is None:
            self._response_cls = importlib.import_module("tiny.llm").Response
        return self._response_cls

    def generate(self, messages: list[dict], tools: list | None = None, **kwargs) -> Any:
        # Deep-copy so later mutation of memory doesn't rewrite history in our record
        self.calls.append({"messages": json.loads(json.dumps(messages, default=str)), "tools": tools})
        if not self.replies:
            raise RuntimeError("ScriptedLLM ran out of replies: your agent called the LLM more times than expected.")
        reply = self.replies.pop(0)
        if isinstance(reply, str):
            reply = {"content": reply}
        return self.response_cls(**reply)


class FakeEmbedder:
    """Deterministic toy embedding: counts of each letter a–z. Good enough to test retrieval logic."""

    def embed(self, text: str) -> list[float]:
        text = text.lower()
        return [float(text.count(ch)) + 1e-6 for ch in "abcdefghijklmnopqrstuvwxyz"]


# --------------------------------------------------------------------------- checks
class CheckFailed(AssertionError):
    """Raised by ``expect`` with a readable expected-vs-got message."""


def expect(actual: Any, expected: Any, what: str = "result") -> bool:
    """Compare and explain: return True if equal, else raise CheckFailed showing both values.

    Use inside a check:  check("adds", lambda: expect(add(2, 3), 5, "add(2, 3)"))
    """
    if actual == expected:
        return True
    raise CheckFailed(f"{what}\n      expected: {expected!r}\n      got:      {actual!r}")


def check(name: str, fn: Callable[[], Any] | bool, hint: str | None = None) -> bool:
    """Run a check. ``fn`` may be a bool or a zero-arg callable that returns truthy / raises.

    On failure it prints why (not implemented / expected-vs-got / the exception and line) and, if given, ``hint``.
    Rerunning a check with the same name overwrites its previous result.
    """
    try:
        ok = bool(fn() if callable(fn) else fn)
        detail = "" if ok else " (the check's condition was False: compare your output with the docstring)"
    except NotImplementedError:
        ok, detail = False, " (not implemented yet: replace the `raise NotImplementedError` line)"
    except CheckFailed as exc:
        ok, detail = False, f"\n      {exc}"
    except Exception as exc:  # noqa: BLE001 - we want to show any failure to the learner
        ok = False
        tb = traceback.extract_tb(exc.__traceback__)
        where = f" @ line {tb[-1].lineno}" if tb else ""
        detail = f" ({type(exc).__name__}: {exc}{where})"
    _RESULTS[name] = ok
    print(f"{'✅' if ok else '❌'} {name}{detail}")
    if not ok and hint:
        print(f"      💡 {hint}")
    return ok


def live(fn: Callable[[], Any]) -> Any:
    """Run ``fn`` only if your LLM server is reachable; otherwise print a hint."""
    if not server_up():
        cfg = llm_config()
        print(f"⏭️  Skipped live run: no LLM reachable at {cfg['base_url']}. See docs/guides/llm-setup.md")
        return None
    return fn()


def complete(module_id: str) -> None:
    """Tick ``module_id`` in PROGRESS.md if every check run in this kernel passed."""
    if not _RESULTS:
        print("Run the ✅ check cells first.")
        return
    failed = [n for n, ok in _RESULTS.items() if not ok]
    if failed:
        print(f"Not yet: {len(failed)} check(s) failing:")
        for n in failed:
            print(f"   ❌ {n}")
        return
    from progress import set_done  # scripts/progress.py

    if not set_done(module_id, note=f"({len(_RESULTS)} checks green)"):
        print(f"⚠️ All checks green, but '{module_id}' isn't in PROGRESS.md. Add its line (see docs/guides/updating-the-curriculum.md).")
        return
    print(f"🎉 {module_id} complete: {len(_RESULTS)} checks green. PROGRESS.md updated.")
    print("   Don't forget your journal entry in docs/notes/ ✍️")


def reset_checks() -> None:
    _RESULTS.clear()
