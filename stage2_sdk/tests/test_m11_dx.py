from pathlib import Path

import pytest

pytestmark = pytest.mark.m11

PUBLIC = ["Agent", "RunResult", "tool", "Tool", "ToolRegistry", "OpenAICompatLLM", "Message", "Response",
          "ToolCall", "Usage", "BufferMemory", "WindowMemory", "NativePlanner", "ReActPlanner", "EventBus",
          "RetryPolicy", "JSONLTracer"]


def test_public_api():
    import agentkit

    missing = [name for name in PUBLIC if not hasattr(agentkit, name)]
    assert not missing, f"not exported from agentkit: {missing}"
    assert set(PUBLIC) <= set(agentkit.__all__)
    assert isinstance(agentkit.__version__, str)


def _exit_code(fn, *args):
    try:
        return fn(*args)
    except SystemExit as e:
        return e.code


def test_cli_version(capsys):
    from agentkit.cli import main

    assert _exit_code(main, ["--version"]) == 0
    assert "agentkit" in capsys.readouterr().out


def test_cli_help():
    from agentkit.cli import main

    assert _exit_code(main, ["--help"]) == 0


def test_cli_chat_parser():
    from agentkit.cli import build_parser

    args = build_parser().parse_args(["chat", "--model", "m", "--workspace", "ws", "--trace", "t.jsonl"])
    assert (args.command, args.model, args.workspace, args.trace) == ("chat", "m", "ws", "t.jsonl")


def test_examples_exist():
    examples = sorted((Path(__file__).parent.parent / "examples").glob("*.py"))
    assert len(examples) >= 3, "write at least 3 runnable examples in stage2_sdk/examples/"
    for ex in examples:
        assert "from agentkit" in ex.read_text(encoding="utf-8"), f"{ex.name} should use the public API"
