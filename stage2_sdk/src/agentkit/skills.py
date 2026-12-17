"""Skills: SKILL.md recipes exposed as tools with progressive disclosure. (S2-M6)"""

from __future__ import annotations

from pathlib import Path

from agentkit.tools import Tool


def parse_skill(text: str) -> tuple[dict, str]:
    """'---\\nkey: value\\n---\\nbody' → (frontmatter dict, body stripped). ValueError if no frontmatter."""
    raise NotImplementedError


def load_skill(path: str | Path) -> Tool:
    """A no-parameter Tool named after frontmatter "name" whose description is the frontmatter "description"
    (prefixed with "Skill: "). Calling it returns the body, plus a list of other files bundled in the skill's
    folder (e.g. "Bundled resources: template.md, check.py") if there are any."""
    raise NotImplementedError


def load_skills(directory: str | Path) -> list[Tool]:
    """Every */SKILL.md under ``directory`` (sorted by skill name)."""
    raise NotImplementedError
