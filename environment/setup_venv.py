"""Verify or initialize an isolated offline-capable Python environment for MiniLayoutEngine."""

from __future__ import annotations

import importlib.util
import sys

REQUIRED = ["pytest", "ruff"]


def main() -> int:
    missing = [pkg for pkg in REQUIRED if importlib.util.find_spec(pkg) is None]
    if missing:
        print(f"Missing packages: {missing}. Install via: pip install -r environment/requirements-lock.txt")
        return 1
    import pytest

    print(f"ENV OK | Python {sys.version.split()[0]} | pytest {pytest.__version__} | runtime=stdlib-only")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
