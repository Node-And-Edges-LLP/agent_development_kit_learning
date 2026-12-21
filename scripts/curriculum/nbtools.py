"""Helpers to author Stage 1 notebooks in the house style.

Usage (from a module script in scripts/curriculum/modules/):

    from nbtools import md, code, header, footer, write_notebook
    cells = header(...) + [md(...), code(...)] + footer(...)
    write_notebook("16_agentic_loops", cells)          # refuses to overwrite unless force=True

See docs/guides/updating-the-curriculum.md.
"""

import json
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STAGE1 = ROOT / "stage1_foundations"
REF = "../docs/refs/illustrated-guide-to-ai-agents"


def _lines(src: str) -> list[str]:
    src = textwrap.dedent(src).strip("\n")
    lines = src.split("\n")
    return [l + "\n" for l in lines[:-1]] + [lines[-1]]


def md(src: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": _lines(src)}


def code(src: str) -> dict:
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": _lines(src)}


def header(mid, title, chapter, minutes, objectives, reads, roadmap):
    obj = "\n".join(f"- {o}" for o in objectives)
    rd = "\n".join(f"- {r}" for r in reads)
    return [
        md(f"""
        # {mid} · {title}

        **Book:** {chapter} &nbsp;|&nbsp; **Time:** ~{minutes} min &nbsp;|&nbsp; **roadmap.sh:** {roadmap}

        ## 🎯 Objectives
        {obj}

        ## 📖 Read first
        {rd}

        > **How to work through this notebook:** read a 🧠 concept, then fill in the `TODO`s in the 🛠️ cells,
        > then run the ✅ check cells. Cells starting with `%%writefile tiny/...` **save your code into the
        > `tiny/` prototype package**, so later notebooks can import it. Edit the cell and re-run it to update the file.
        > Stuck? Compare with the reference implementation in the book repo, but only *after* trying yourself.
        """.replace("\n        ", "\n")),
        code("""
        %load_ext autoreload
        %autoreload 2
        from _support import check, expect, live, complete, llm_config, ScriptedLLM
        """),
    ]


def footer(mid, reflections, stage2):
    rq = "\n".join(f"{i}. {q}" for i, q in enumerate(reflections, 1))
    return [
        md(f"""
        ## 🤔 Reflect

        Answer these in your own words in `docs/notes/{mid}.md`. Explaining it is how you find out whether you understood it.

        {rq}

        ## 🧭 Toward Stage 2
        {stage2}
        """.replace("\n        ", "\n")),
        md("## 🏁 Complete the module\nRuns only if every ✅ check in this notebook passed. Then ticks the module in `PROGRESS.md`."),
        code(f'complete("{mid}")'),
    ]


def _bullets(items) -> str:
    return "\n".join(f"- {i}" for i in items)


def task_card(ex_id: str, title: str, goal: str, examples: list[tuple[str, str]], plan: list[str],
              edge_cases: list[str], checks: list[str], concepts: str = "") -> dict:
    """Markdown 'task card' shown before an exercise: goal, examples, plain-English plan, what the checks test."""
    ex = "\n".join(f"| `{a}` | `{b}` |" for a, b in examples)
    steps = "\n".join(f"{i}. {p}" for i, p in enumerate(plan, 1))
    know = f"\n**You'll use:** {concepts}\n" if concepts else ""
    return md(f"""
## 🛠️ Exercise {ex_id}: {title}

**Goal:** {goal}
{know}
| Input | Expected output |
|---|---|
{ex}

**Plan (in plain English):**
{steps}

**Edge cases the checks test:**
{_bullets(edge_cases)}

**Checks for this exercise:** {", ".join(f"`{c}`" for c in checks)}

> Try it yourself first. Open the hints below one at a time, only when you're stuck.
""".replace("\n        ", "\n"))


HINT_LABELS = ["💡 Hint 1: what to think about", "🧭 Hint 2: which tools to use", "🧩 Hint 3: pseudo-code"]


def hints(*levels: str) -> dict:
    """Collapsible hints, opened one at a time. Convention: concept → approach → pseudo-code (never a full solution)."""
    blocks = []
    for label, text in zip(HINT_LABELS, levels):
        blocks.append(f"<details>\n<summary><b>{label}</b></summary>\n\n{textwrap.dedent(text).strip()}\n\n</details>")
    return md("\n\n".join(blocks) + "\n\nStill stuck? Ask Claude Code for a hint about this exercise, e.g. *\"hint for M00 exercise 0.1\"*.")


def takeaways(points: list[str], glossary: dict[str, str], can_now: list[str]) -> dict:
    """End-of-module recap: key takeaways, mini glossary, 'you can now' checklist."""
    gl = "\n".join(f"| **{k}** | {v} |" for k, v in glossary.items())
    can = "\n".join(f"- [ ] {c}" for c in can_now)
    return md(f"""
## 📌 Key takeaways
{_bullets(points)}

## 📖 Mini glossary
| Term | Meaning |
|---|---|
{gl}

## ✅ You can now…
{can}
""")


def notebook(cells) -> dict:
    return {
        "cells": cells,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }


def dump(path, cells):
    path.write_text(json.dumps(notebook(cells), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def validate(cells) -> None:
    """Every Python code cell must parse (IPython magics stripped; non-.py %%writefile cells skipped)."""
    import ast

    for c in cells:
        if c["cell_type"] != "code":
            continue
        lines = "".join(c["source"]).split("\n")
        if lines[0].startswith("%%writefile"):
            if not lines[0].strip().endswith(".py"):
                continue
            body = "\n".join(lines[1:])
        else:
            body = "\n".join(l for l in lines if not l.startswith("%"))
        ast.parse(body)


def write_notebook(name: str, cells, force: bool = "--force" in sys.argv) -> Path:
    """Write stage1_foundations/<name>.ipynb. Never overwrites a learner's notebook unless force=True."""
    validate(cells)
    path = STAGE1 / f"{name}.ipynb"
    if path.exists() and not force:
        raise SystemExit(f"{path.name} exists (it may contain the learner's work). Use --force to overwrite.")
    dump(path, cells)
    print("wrote", path.relative_to(ROOT))
    return path
