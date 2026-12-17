import sys
import textwrap

import pytest

from agentkit.skills import load_skill, load_skills, parse_skill

pytestmark = pytest.mark.m6

SKILL = textwrap.dedent("""\
    ---
    name: release_notes
    description: Write release notes from a list of merged PRs.
    ---
    ## Steps
    1. Group PRs by type.
    """)


def test_parse_skill():
    fm, body = parse_skill(SKILL)
    assert fm == {"name": "release_notes", "description": "Write release notes from a list of merged PRs."}
    assert body.startswith("## Steps")


def test_parse_skill_requires_frontmatter():
    with pytest.raises(ValueError):
        parse_skill("no frontmatter here")


def test_load_skill_progressive_disclosure(tmp_path):
    d = tmp_path / "release_notes"
    d.mkdir()
    (d / "SKILL.md").write_text(SKILL, encoding="utf-8")
    (d / "template.md").write_text("x", encoding="utf-8")
    t = load_skill(d / "SKILL.md")
    assert t.name == "release_notes"
    assert t.description == "Skill: Write release notes from a list of merged PRs."
    assert t.parameters["properties"] == {}
    out = t()
    assert "## Steps" in out and "template.md" in out
    assert "## Steps" not in str(t.schema())


def test_load_skills_sorted(tmp_path):
    for name in ("zeta", "alpha"):
        (tmp_path / name).mkdir()
        (tmp_path / name / "SKILL.md").write_text(f"---\nname: {name}\ndescription: d\n---\nbody", encoding="utf-8")
    assert [t.name for t in load_skills(tmp_path)] == ["alpha", "zeta"]


SERVER = textwrap.dedent('''\
    try:
        from mcp.server.mcpserver import MCPServer as Server   # mcp 2.x
        from mcp.server.mcpserver.exceptions import ToolError
    except ImportError:
        from mcp.server.fastmcp import FastMCP as Server       # mcp 1.x
        from mcp.server.fastmcp.exceptions import ToolError
    mcp = Server("t")

    @mcp.tool()
    def multiply(a: float, b: float) -> float:
        """Multiply two numbers."""
        return a * b

    @mcp.tool()
    def fail() -> str:
        """Always fails."""
        raise ToolError("kaput")   # mcp 2.x hides the text of unexpected exceptions

    if __name__ == "__main__":
        mcp.run()
    ''')


def test_mcp_tool_source(tmp_path):
    pytest.importorskip("mcp")
    from agentkit.mcp import MCPToolSource
    from agentkit.tools import ToolRegistry
    from agentkit.types import ToolCall

    server = tmp_path / "server.py"
    server.write_text(SERVER, encoding="utf-8")
    with MCPToolSource(sys.executable, [str(server)]) as source:
        tools = {t.name: t for t in source.tools()}
        assert tools["multiply"].description == "Multiply two numbers."
        assert tools["multiply"].parameters["properties"]["a"]["type"] == "number"
        assert float(tools["multiply"](a=6, b=7)) == 42
        assert float(tools["multiply"](a=2, b=3)) == 6           # same session reused
        result = ToolRegistry(source.tools()).execute(ToolCall("c", "fail", {}))
        assert result.is_error and "kaput" in result.output
