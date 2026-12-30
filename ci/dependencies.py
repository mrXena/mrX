"""Shared package sources for CI jobs, integration fixtures and benchmarks."""

import argparse
from functools import cache
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tomllib


with Path(__file__).with_suffix(".toml").open("rb") as stream:
    REPOSITORIES = tomllib.load(stream)


def source_key(repo: str) -> str:
    return "MRX_CI_SOURCE_" + repo.upper().replace("-", "_")


def revision_key(repo: str) -> str:
    return "MRX_CI_REVISION_" + repo.upper().replace("-", "_")


@cache
def _main_head(repo: str) -> str:
    """Resolve once per process, including standalone tests and benchmarks."""
    url = f"https://github.com/mrXena/{repo}.git"
    try:
        output = subprocess.check_output(
            ["git", "ls-remote", "--exit-code", url, "refs/heads/main"],
            text=True, timeout=90)
    except (OSError, subprocess.SubprocessError) as exc:
        raise SystemExit(f"[ci] ERROR: cannot resolve {repo} main: {exc}") from None
    match = re.fullmatch(r"([0-9a-f]{40})\s+refs/heads/main", output.strip())
    if not match:
        raise SystemExit(f"[ci] ERROR: invalid main revision for {repo}")
    print(f"[ci] {repo} main: {match[1]}", flush=True)
    return match[1]


def revision(repo: str) -> str:
    """Use the parent runner's commit for both installation and test sources."""
    value = os.environ.get(revision_key(repo))
    if value is None:
        return _main_head(repo)
    if not re.fullmatch(r"[0-9a-f]{40}", value):
        raise SystemExit(f"[ci] ERROR: invalid inherited revision for {repo}")
    return value


def revision_environment(env: dict[str, str], repos: set[str]) -> dict[str, str]:
    """Pass one revision per remote dependency to all child jobs."""
    return {revision_key(repo): revision(repo) for repo in sorted(repos)
            if not env.get(source_key(repo))}


def add_source_options(parser: argparse.ArgumentParser) -> None:
    for kind in ("platform", "component"):
        parser.add_argument(f"--{kind}", action="append", default=[], metavar="NAME=DIR",
                            help=f"Use a local mrXena/{kind}-NAME checkout (repeatable)")


def source_environment(args: argparse.Namespace) -> dict[str, str]:
    """Resolve before changing directories; pass only absolute paths to children."""
    sources = {}
    for kind in ("platform", "component"):
        for item in getattr(args, kind):
            name, _, directory = item.partition("=")
            repo = f"{kind}-{name}"
            key = source_key(repo)
            if repo not in REPOSITORIES or not directory.strip() or key in sources:
                raise SystemExit(f"[ci] ERROR: invalid or duplicate --{kind} {item}")
            root = Path(directory).expanduser().resolve()
            for package, subdir in REPOSITORIES[repo]["packages"].items():
                manifest = root / subdir / "package.toml"
                try:
                    with manifest.open("rb") as stream:
                        actual = tomllib.load(stream)["package"]["name"]
                except (OSError, ValueError, KeyError, TypeError) as exc:
                    raise SystemExit(f"[ci] ERROR: {manifest}: {exc}") from None
                if actual != package:
                    raise SystemExit(f"[ci] ERROR: expected {package} in {manifest}, got {actual}")
            sources[key] = str(root)
    return sources


def installed_files(root: Path, package: str) -> list[Path]:
    """Return the files recorded for a package installed below root."""
    alias = package.rsplit(",", 1)[-1]
    record = root / ".package" / f"{alias}.json"
    try:
        data = json.loads(record.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [root / key for key in data.get("files", {})]


def install_command(name: str) -> list[str]:
    """Local installs read the working tree, including uncommitted changes."""
    for repo, spec in REPOSITORIES.items():
        for package, subdir in spec["packages"].items():
            if name != package.rsplit(",", 1)[-1]:
                continue
            local = os.environ.get(source_key(repo))
            command = [sys.executable, "scripts", "package", "install",
                       local or f"https://github.com/mrXena/{repo}.git"]
            if not local:
                command.extend(["--ref", revision(repo), "--cache"])
            if subdir != ".":
                command.extend(["--path", subdir])
            return command
    raise KeyError(name)
