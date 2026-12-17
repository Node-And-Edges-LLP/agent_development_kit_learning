"""The ``agentkit`` command-line app. (S2-M11)

    agentkit --version
    agentkit chat [--model M] [--base-url URL] [--workspace DIR] [--trace FILE]
"""

from __future__ import annotations

import argparse


def build_parser() -> argparse.ArgumentParser:
    raise NotImplementedError


def main(argv: list[str] | None = None) -> int:
    """Return an exit code. ``--version`` prints "agentkit <version>" and returns 0."""
    raise NotImplementedError


if __name__ == "__main__":
    raise SystemExit(main())
