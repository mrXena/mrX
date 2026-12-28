"""Shared build concurrency options and vendor object compilation."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
import subprocess
import sys


def add_jobs_argument(parser: argparse.ArgumentParser) -> None:
    def positive(value: str) -> int:
        jobs = int(value)
        if jobs < 1:
            raise argparse.ArgumentTypeError("must be positive")
        return jobs

    parser.add_argument("--jobs", "-j", type=positive, help="Parallel compiler workers")


def compile_objects(root: Path, work: Path, cc: str, flags: list[str | Path],
                    sources: list[Path], label: str, jobs: int | None) -> bool:
    """Compile repository-relative paths and report diagnostics in source order."""
    def compile_one(source: Path) -> subprocess.CompletedProcess:
        obj = (work / source).with_suffix(".o")
        obj.parent.mkdir(parents=True, exist_ok=True)
        command = [cc, *flags, "-c", source, "-o", obj]
        try:
            return subprocess.run(command, cwd=root, capture_output=True,
                                  text=True, errors="replace", timeout=180)
        except subprocess.TimeoutExpired as exc:
            return subprocess.CompletedProcess(
                command, 1, "", f"Compilation timed out after {exc.timeout}s\n")

    if os.environ.get("MRX_CI_PROGRESS"):
        print(f"[ci] Progress: Compiling {len(sources)} platform objects", flush=True)
    passed = 0
    with ThreadPoolExecutor(max_workers=jobs or min(8, os.cpu_count() or 1)) as pool:
        for source, result in zip(sources, pool.map(compile_one, sources)):
            print(f"{'FAIL' if result.returncode else 'PASS'} {source}")
            print(result.stdout + result.stderr, end="")
            passed += result.returncode == 0
    print(f"{passed}/{len(sources)} {label} platform objects compiled")
    return passed == len(sources)


def compile_board(root, fixtures, target, cc, work, jobs, platform_name, setup):
    """Build a board with the SDK includes, flags and drivers selected by its backend."""
    includes, flags, driver_sources, enabled = setup

    if os.environ.get("MRX_CI_PROGRESS"):
        print("[ci] Progress: Generating configuration", flush=True)
    enabled.extend(
        ("PLATFORM", platform_name, "CLOCK_HIRES", "IRQ", "IRQ_DEFER",
         "DRIVER"))
    enabled.extend(f"DRIVER_{name.upper()}" for name in
                   sorted({source.split("/")[0] for source in driver_sources}))
    config = work / ".config"
    config.write_text("".join(f"CONFIG_MR_USE_{name}=y\n" for name in enabled)
                      + "# CONFIG_MR_USE_TEST is not set\n", encoding="utf-8")
    generated = work / "mrX"
    generated.mkdir()
    fixture = fixtures / f"{target}.hts"
    cli = [sys.executable, "scripts"]
    subprocess.run([*cli, "kconfig", "--no-ui", "-k", "Kconfig", "-c", config,
                    "-o", generated / "mr_config.h"], cwd=root, check=True,
                   timeout=60)
    actual = (generated / "mr_config.h").read_text(encoding="utf-8")
    missing = set(enabled) - set(
        re.findall(r"^#define MR_USE_(\w+)\b", actual, re.M))
    if missing:
        raise RuntimeError(
            f"Kconfig disabled requested options: {', '.join(sorted(missing))}")
    subprocess.run([*cli, "htc", "--no-cpp", "--require-binding",
                    "--strict-bindings", "-i", fixture, "-o",
                    generated / "mr_hardgen.h"],
                   cwd=root, check=True, timeout=60)

    flags.extend(
        ("-std=gnu11", "-Os", "-Wall", "-Wextra", "-ftrack-macro-expansion=0",
         "-I", work, "-I", root / "include"))
    for include in includes:
        flags.extend(("-isystem", include))
    platform = Path("platform")
    sources = [platform / "platform.c"]
    sources.extend(path.relative_to(root) for path in
                   sorted((root / platform / "port").glob("*.c")))
    sources.extend(
        platform / "drivers" / f"{source}.c" for source in driver_sources)

    return compile_objects(root, work, cc, flags, sources, target, jobs)
