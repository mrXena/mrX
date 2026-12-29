"""Stage external tests only inside a private Windows build snapshot."""

import os
from pathlib import Path
import shutil
import subprocess
import sys

from ci.dependencies import REPOSITORIES, install_command, installed_files
from ci.integration.sources import checkout


def prepare_tests(root: Path, preset: str) -> str:
    tests = root / ".ci-tests"
    tests.mkdir()
    component = os.environ.get("MRX_CI_COMPONENT_TEST")
    if not component:
        simulation = checkout("platform-windows") / "tests/sim_test.c"
        if not simulation.is_file():
            raise SystemExit("[ci] ERROR: platform-windows requires tests/sim_test.c")
        shutil.copyfile(simulation, tests / "sim_test.c")
        return preset
    repo = f"component-{component}"
    source = checkout(repo) / "tests"
    cases = sorted(source.glob("*.c"))
    if not cases:
        raise SystemExit(f"[ci] ERROR: {repo} requires C tests in tests/")
    for name in REPOSITORIES[repo]["packages"]:
        subprocess.run(install_command(name), cwd=root, check=True, timeout=420)
        if not any(path.suffix == ".c" and path.is_file()
                   for path in installed_files(root, name)):
            raise SystemExit(f"[ci] ERROR: no C sources installed for {name}")
    for path in cases:
        shutil.copyfile(path, tests / path.name)
    if component == "drivers":
        board = source / "drivers.hts"
        subprocess.run([sys.executable, "scripts", "htc", "--no-cpp",
                        "--require-binding", "--strict-bindings", "-i", board,
                        "-o", tests / "checked.h"], cwd=root, check=True, timeout=60)
        with (root / "test/drivers/fixtures/driver.hts").open("a", encoding="utf-8") as fixture:
            fixture.write("\n" + board.read_text(encoding="utf-8").removeprefix("/dts-v1/;"))
        return preset
    if component == "xvm":
        config = tests / "xvm.config"
        features = ["XVM", "XVM_MMIO", "XVM_DEBUG", "XVM_GDB",
                    "XVM_RISCV32", "XVM_RISCV32_C", "XVM_RISCV32_LOOP_ACCEL"]
    else:
        config = tests / "crypto.config"
        features = ["CRYPTO", "CRYPTO_HMAC_SHA256", "CRYPTO_ECDSA_P256"]
        if os.environ.get("MRX_CI_CRYPTO_MINIMAL"):
            features = ["CRYPTO", "CRYPTO_SHA256"]
    config.write_text((root / preset).read_text(encoding="utf-8") + "\n" +
                      "".join(f"CONFIG_MR_USE_COMPONENT_{name}=y\n" for name in features),
                      encoding="utf-8")
    return str(config)
