"""Compile a platform checkout against an isolated copy of the framework."""

import argparse
from functools import cache
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from ci.common import build, sdk_cache, toolchain, workspace
from ci.common.install import cached_env
from ci.dependencies import install_command
from ci.integration.sources import checkout


REPOS = {"stm32": "platform-st", "ch32": "platform-wch", "zynq7000": "platform-xilinx"}
BOARDS = dict.fromkeys(("f103", "f407", "h563", "h743"), "stm32")
BOARDS.update(dict.fromkeys(("ch32v003", "ch32v203", "ch32v307"), "ch32"))
BOARDS["zed"] = "zynq7000"


@cache
def implementation(package):
    folder = checkout(REPOS[package]) / "ci" / package
    script = folder / "compile.py"
    if not script.is_file():
        raise FileNotFoundError(f"{REPOS[package]} requires ci/{package}/compile.py")
    spec = importlib.util.spec_from_file_location(f"mrx_{package}_ci", script)
    module = importlib.util.module_from_spec(spec)
    # Loading a local backend must not create __pycache__ in its checkout.
    original = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = original
    module.ROOT = ROOT
    module.FIXTURES = folder
    return module


def compile_platform(target, cc, work, upstream, jobs):
    backend = implementation(BOARDS[target])
    return backend.compile_platform(target, cc, work, upstream, jobs)


def parse_args(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    build.add_jobs_argument(parser)
    parser.add_argument("target", choices=BOARDS)
    parser.add_argument("--cc")
    parser.add_argument("--upstream-sdk", action="store_true")
    return parser.parse_args(argv)


def _run_job(argv):
    args = parse_args(argv)
    try:
        print("[ci] Progress: Installing platform", flush=True)
        subprocess.run(install_command(BOARDS[args.target]), cwd=ROOT, check=True, timeout=420)
        with TemporaryDirectory(prefix=f"{args.target}-", dir=os.environ.get("RUNNER_TEMP")) as tmp:
            return 0 if compile_platform(args.target, args.cc, Path(tmp),
                                         args.upstream_sdk, args.jobs) else 1
    except (sdk_cache.SDKError, subprocess.TimeoutExpired) as exc:
        raise SystemExit(f"[ci] ERROR: {args.target}: {exc}") from None


def main(argv):
    args = parse_args(argv)
    profile = "ch32" if BOARDS[args.target] == "ch32" else "arm-none-eabi"
    try:
        compiler = toolchain.discover(profile, args.cc, base=cached_env(ROOT, dict(os.environ)))
    except toolchain.ToolchainError as exc:
        raise SystemExit(f"[ci] ERROR: {exc}") from None
    env = sdk_cache.cache_environment(ROOT, compiler.env)
    with workspace.isolated_workspace(ROOT) as root:
        return workspace.invoke_job(root, "ci.integration.vendor",
                                    [*argv, "--cc", compiler.compiler], env=env)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
