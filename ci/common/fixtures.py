"""Shared package and HardTree fixtures for framework and driver tests."""

import atexit
from functools import cache
from pathlib import Path
import subprocess
import sys
import tempfile

from ci.dependencies import install_command


ROOT = Path(__file__).resolve().parents[2]


@cache
def package_root(name: str) -> Path:
    """Install each package once in a separate, disposable project."""
    directory = tempfile.TemporaryDirectory(prefix=f"mrx-{name}-")
    atexit.register(directory.cleanup)
    root = Path(directory.name)
    subprocess.run([*install_command(name), "-o", str(root)],
                   cwd=ROOT, check=True, timeout=420)
    return root


class BindingFixture:
    @staticmethod
    def _compile(hts_source: str, bindings: dict[str, str], *,
                 require_binding: bool = False, strict_bindings: bool = False):
        sys.path.insert(0, str(ROOT / "scripts"))
        try:
            from plugins.htc.compiler import CompileOptions, HTCCompiler
        finally:
            sys.path.pop(0)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bdir = root / "bindings"
            bdir.mkdir()
            for rel_name, content in bindings.items():
                path = bdir / rel_name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")
            hts = root / "board.hts"
            hts.write_text(hts_source, encoding="utf-8")
            return HTCCompiler().compile(CompileOptions(
                input_path=hts, output_path=root / "mr_hardgen.h", use_cpp=False,
                binding_dirs=(bdir,), require_binding=require_binding,
                strict_bindings=strict_bindings,
            ))

    @staticmethod
    def _load_repo_bindings(paths: tuple[str, ...]) -> dict[str, str]:
        bindings = {}
        for path in paths:
            if path.startswith("platform/"):
                base = package_root("win")
            elif path.startswith("components/"):
                base = package_root(Path(path).parts[1])
            else:
                base = ROOT
            bindings[path] = (base / path).read_text(encoding="utf-8")
        return bindings
