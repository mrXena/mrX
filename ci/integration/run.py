"""Run one dependency's CI against this framework checkout."""

import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from ci.common import scheduler
from ci.dependencies import REPOSITORIES, revision_environment, revision_key
from ci.dependencies import source_environment, source_key
from ci.integration.sources import snapshot
from ci.integration.vendor import BOARDS, REPOS


def jobs_for(repo):
    if repo in REPOS.values():
        return [chip for chip, package in BOARDS.items() if REPOS[package] == repo]
    jobs = ["win64", "win32", "win64-sanitizers"]
    if repo == "component-crypto":
        jobs.append("sha256-only")
    if repo == "component-xvm":
        jobs.append("win64-no-marshal")
    return jobs


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", choices=REPOSITORIES)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--source", type=Path, help="Local dependency root")
    source.add_argument("--latest", action="store_true", help="Follow main (default)")
    parser.add_argument("--job", action="append")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--list", action="store_true")
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--check", action="store_true")
    parser.add_argument("--upstream-sdk", action="store_true")
    parser.add_argument("--rv32-guest", action="store_true",
                        help="Build the optional RV32 guest for component-xvm")
    parser.add_argument("--install-missing", action="store_true")
    parser.add_argument("--jobs", "-j", type=int)
    args = parser.parse_args(argv)
    available = jobs_for(args.repo)
    selected = args.job or available
    if not set(selected) <= set(available):
        parser.error("expected --job " + ", ".join(available))
    if args.list:
        print(*selected, sep="\n")
        return 0
    if args.upstream_sdk and args.repo not in REPOS.values():
        parser.error("--upstream-sdk requires a vendor platform")
    if args.rv32_guest and args.repo != "component-xvm":
        parser.error("--rv32-guest requires component-xvm")
    if args.rv32_guest and set(selected) == {"win64-no-marshal"}:
        parser.error("--rv32-guest requires a job with syscall marshalling")
    if args.install_missing and (args.check or args.dry_run or args.repo not in REPOS.values()):
        parser.error("--install-missing requires a vendor build")
    kind, name = args.repo.split("-", 1)
    env = os.environ.copy()
    for repo in REPOSITORIES:
        env.pop(source_key(repo), None)
    env.pop("MRX_CI_COMPONENT_TEST", None)
    env["MRX_CI_RV32_GUEST"] = "1" if args.rv32_guest else ""
    if args.source:
        overrides = scheduler.parse_args([f"--{kind}", f"{name}={args.source.resolve()}"])
        env.update(source_environment(overrides))
    if kind == "component":
        env["MRX_CI_COMPONENT_TEST"] = name
    if not args.dry_run and not args.check:
        repos = {args.repo}
        if kind == "component":
            repos.add("platform-windows")
        env.update(revision_environment(env, repos))

    def execute(command):
        print(subprocess.list2cmdline(command), flush=True)
        if args.dry_run:
            return 0
        return subprocess.run(command, env=env, cwd=ROOT).returncode

    failed = False
    if name in ("drivers", "xvm") and not args.check:
        source = args.source
        if not source and not args.dry_run:
            source = snapshot(args.repo, env[revision_key(args.repo)])
        tests = source.resolve() / "tests" if source else Path(f"<{args.repo}>/tests")
        # XVM releases before vidlc only contain C tests. Python 3.12+ treats
        # empty discovery as a failure, so skip it for those releases.
        if (name != "xvm" or args.dry_run or (tests / "syscall.vidl").is_file()
                or any(tests.glob("test*.py"))):
            failed = bool(execute([sys.executable, "-B", "-m", "unittest", "discover",
                                   "-s", str(tests), "-v"]))
    for job in selected:
        print(f"=== {args.repo}: {job} ===", flush=True)
        target = "win64" if job in ("sha256-only", "win64-no-marshal") else job
        command = [sys.executable, "-B", "ci/run.py"]
        if job in BOARDS or args.check:
            command += ["--job", target]
            if args.upstream_sdk:
                command.append("--upstream-sdk")
            if args.check:
                command.append("--check")
            elif args.install_missing:
                command.append("--install-missing")
        else:
            command += ["--skip-scripts", "--target", "win32" if target == "win32" else "win64"]
            if target == "win64-sanitizers":
                command.append("--sanitize")
            else:
                command.append("--werror")
            suite = {"windows": "win_sim", "drivers": "external_drivers",
                     "crypto": "crypto", "xvm": "xvm"}
            command += ["--suite", suite[name]]
        if args.jobs:
            command += ["-j", str(args.jobs)]
        env["MRX_CI_CRYPTO_MINIMAL"] = "1" if job == "sha256-only" else ""
        env["MRX_CI_XVM_NO_MARSHAL"] = "1" if job == "win64-no-marshal" else ""
        failed |= execute(command) != 0
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
