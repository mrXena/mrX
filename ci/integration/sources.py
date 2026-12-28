"""Resolve tests from the same repository revision as the package."""

import atexit
from contextlib import ExitStack
from functools import cache
import os
from pathlib import Path
import sys

from ci.dependencies import REPOSITORIES, source_key


_sources = ExitStack()
atexit.register(_sources.close)


@cache
def snapshot(repo: str, revision: str) -> Path:
    """Share the package manager's verified Git object cache across jobs."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
    try:
        from plugins.package.source import package_source
    finally:
        sys.path.pop(0)
    root, _ = _sources.enter_context(package_source(
        Path.cwd(), f"https://github.com/mrXena/{repo}.git", revision, ".",
        Path.home() / ".cache/mrx/package"))
    return root


def checkout(repo: str) -> Path:
    local = os.environ.get(source_key(repo))
    return Path(local) if local else snapshot(repo, REPOSITORIES[repo]["ref"])
