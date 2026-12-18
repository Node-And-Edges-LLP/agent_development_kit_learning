"""Progress tracker for the learning journey.

Usage:
    python scripts/progress.py                 # show status per stage
    python scripts/progress.py done M03        # tick an item manually
    python scripts/progress.py undo M03        # untick an item
    python scripts/progress.py verify S2-M1    # run that milestone's tests, tick if green
    python scripts/progress.py verify S4-P01   # same for a Stage 4 module (P01–P11)
    python scripts/progress.py next            # show the next unticked item

Items are lines in PROGRESS.md that look like:
    - [ ] **M03**: Reasoning strategies <!-- id:M03 -->
"""

from __future__ import annotations

import re
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROGRESS = ROOT / "PROGRESS.md"
ITEM_RE = re.compile(r"^- \[(?P<mark>[ xX])\] (?P<text>.*?)<!-- id:(?P<id>[\w-]+) -->\s*$")

STAGES = {
    "Stage 1 · Foundations": lambda i: re.fullmatch(r"M\d+[a-z]?", i, re.IGNORECASE) is not None,
    "Stage 2 · SDK": lambda i: i.startswith("S2-"),
    "Stage 3 · Agents": lambda i: i.startswith("S3-"),
    "Stage 4 · Production": lambda i: i.startswith("S4-"),
}


def read_items() -> list[dict]:
    items = []
    for line in PROGRESS.read_text(encoding="utf-8").splitlines():
        m = ITEM_RE.match(line)
        if m:
            items.append(
                {
                    "id": m["id"],
                    "done": m["mark"].lower() == "x",
                    "text": m["text"].replace("**", "").strip().removeprefix(f"{m['id']}:").strip(),
                }
            )
    return items


def set_done(item_id: str, done: bool = True, note: str | None = None) -> bool:
    """Tick (or untick) an item in PROGRESS.md. Returns True if the item was found."""
    lines = PROGRESS.read_text(encoding="utf-8").splitlines()
    found = False
    for idx, line in enumerate(lines):
        m = ITEM_RE.match(line)
        if m and m["id"].upper() == item_id.upper():
            found = True
            was_done = m["mark"].lower() == "x"
            lines[idx] = line.replace(f"- [{m['mark']}]", "- [x]" if done else "- [ ]", 1)
            if done and not was_done:
                lines.append(f"- {date.today().isoformat()}: {m['id']} completed. {note or ''}".rstrip())
            break
    if found:
        PROGRESS.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return found


def bar(done: int, total: int, width: int = 24) -> str:
    filled = round(width * done / total) if total else 0
    return "█" * filled + "░" * (width - filled)


def status() -> None:
    items = read_items()
    print("\n🗺️  Agent SDK learning journey\n")
    for stage, belongs in STAGES.items():
        group = [i for i in items if belongs(i["id"])]
        done = sum(i["done"] for i in group)
        pct = 100 * done // len(group) if group else 0
        print(f"  {stage:<24} {bar(done, len(group))} {done:>2}/{len(group)} ({pct}%)")
    nxt = next((i for i in items if not i["done"]), None)
    print(f"\n  ▶ Next up: {nxt['id']}  {nxt['text']}\n" if nxt else "\n  🎉 Everything done!\n")


def verify(item_id: str) -> int:
    """Run the spec tests for a Stage 2 milestone (S2-Mn) or Stage 4 module (S4-Pnn) and tick it if they pass."""
    item_id = item_id.upper()
    if m := re.fullmatch(r"S2-M(\d+)", item_id):
        marker, tests = f"m{m[1]}", ROOT / "stage2_sdk" / "tests"
    elif (m := re.fullmatch(r"S4-P(\d+)", item_id)) and int(m[1]) <= 11:
        marker, tests = f"p{int(m[1])}", ROOT / "stage4_production" / "tests"
    else:
        print("verify works for Stage 2 milestones (e.g. S2-M1) and Stage 4 modules S4-P01 … S4-P11.")
        print("Stage 1 is ticked by complete('Mxx') in the notebooks; Stage 3 and S4-P12 with `done`.")
        return 2
    cmd = [sys.executable, "-m", "pytest", "-m", marker, "-q", str(tests)]
    print("$", " ".join(cmd))
    code = subprocess.call(cmd, cwd=ROOT)
    if code == 0:
        set_done(item_id, note="(spec tests green)")
        print(f"✅ {item_id} verified and ticked.")
    else:
        print(f"❌ {item_id} not green yet. Keep going!")
    return code


def main(argv: list[str]) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if not argv:
        status()
        return 0
    cmd, *rest = argv
    if cmd == "next":
        nxt = next((i for i in read_items() if not i["done"]), None)
        print(f"{nxt['id']}: {nxt['text']}" if nxt else "All done 🎉")
        return 0
    if cmd in ("done", "undo") and rest:
        ok = set_done(rest[0], done=(cmd == "done"))
        print(("✅ updated " if ok else "❓ unknown id ") + rest[0])
        return 0 if ok else 1
    if cmd == "verify" and rest:
        return verify(rest[0])
    print(__doc__)
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
