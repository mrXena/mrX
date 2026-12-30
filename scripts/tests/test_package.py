"""Exercise the package CLI against isolated local projects and Git repositories."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from plugins.package.source import _git


class PackageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.output = self.root / "project"
        self.source = self.root / "repo" / "demo"
        self.source.mkdir(parents=True)
        (self.source / "src/test").mkdir(parents=True)
        (self.source / "src/test/skip.c").write_text("test")
        (self.source / "src/main.c").write_text("new")
        (self.source / "port.h").write_text("header")
        self.package("st,stm32")

    def package(self, name, destination="src", extra="", files=None):
        if files is None:
            files = (
                f'src = {{ to = "{destination}", exclude = ["test/**"] }}\n'
                f'"port.h" = "{destination}/include/port.h"\n'
            )
        (self.source / "package.toml").write_text(
            f'[package]\nname = "{name}"\nversion = "1.0"\n{extra}\n[files]\n{files}',
            encoding="utf-8",
        )

    def cli(self, *args, success=True, command="package"):
        result = subprocess.run(
            [sys.executable, SCRIPTS, command, *args, "-o", self.output],
            cwd=self.root, capture_output=True, text=True,
        )
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode == 0, success, output)
        return output

    def test_script_ownership_and_conflicts(self):
        (self.source / "src/tool.py").write_text("raise SystemExit(0)")
        for name, path in (("package", "src/tool.py"), ("ls", "src/tool.py"),
                           ("shell", "src/tool.py"), ("demo", "../tool.py"),
                           ("demo", "other/tool.py"), ("demo", "src")):
            with self.subTest(name=name, path=path):
                self.package("demo", extra=f'[scripts]\n{name} = "{path}"')
                self.cli("install", self.source, success=False)
                self.assertFalse(self.output.exists())
        self.package("demo", extra='[scripts]\ntool = "src/tool.py"')
        self.cli("install", self.source)
        self.package("second", "lib", '[scripts]\ntool = "lib/tool.py"')
        self.assertIn("Script conflict", self.cli("install", self.source, success=False))
        self.assertFalse((self.output / "lib").exists())

    def test_standalone_scripts(self):
        (self.source / "src/tool.py").write_text(
            "import sys\nprint(repr(sys.argv[1:]))\nraise SystemExit(7)\n")
        (self.source / "src/__main__.py").write_text("print('directory script')")
        self.package("demo", extra='[scripts]\ntool = "src/tool.py"\ndemo = "src"')
        self.cli("install", self.source)
        scripts = self.output / "scripts"
        shutil.copytree(SCRIPTS, scripts, ignore=shutil.ignore_patterns("__pycache__", "tests"))
        args = ["--help", "two words", "--", "-x"]
        result = subprocess.run([sys.executable, scripts, "tool", *args], cwd=self.root,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 7, result.stderr)
        self.assertEqual(result.stdout.strip(), repr(args))
        self.assertIn(b"directory script", subprocess.check_output([sys.executable, scripts, "demo"]))

    def test_shell_plugin_lifecycle(self):
        from framework.application import create_application

        entry = self.source / "src/__init__.py"
        entry.write_text("raise RuntimeError('broken plugin')")
        self.package("demo", extra='[scripts]\nhello = { plugin = "src" }')
        with patch("framework.application.detect_project_root", return_value=self.output):
            app = create_application()
        self.assertEqual(app.execute(["package", "install", str(self.source)], interactive=True), 0)
        self.assertIsNotNone(app.registry.lookup_root("hello"))
        self.assertEqual(app.execute(["hello"]), 1)
        entry.write_text("""
from framework.command import Command, CommandResult, CommandSpec
from framework.plugin import Plugin
class Hello(Command):
    spec = CommandSpec("hello", "Say hello")
    def configure(self, parser):
        parser.add_argument("--value", type=int, required=True)
    def execute(self, context, arguments):
        return CommandResult(exit_code=arguments.value)
def create_plugin(services):
    return Plugin("hello", "1", "Example", (Hello(),))
""")
        self.assertEqual(app.execute(["package", "update", "demo"], interactive=True), 0)
        self.assertEqual(app.execute(["hello", "--value", "9"]), 9)
        self.assertEqual(app.execute(["package", "uninstall", "demo"], interactive=True), 0)
        self.assertIsNone(app.registry.lookup_root("hello"))
        self.assertFalse((self.output / "src").exists())

    def test_preview_no_overwrite_and_modification_guard(self):
        self.cli("install", self.source, "--dry-run")
        self.assertFalse(self.output.exists())
        target = self.output / "src/main.c"
        target.parent.mkdir(parents=True)
        target.write_text("old")
        self.cli("install", self.source, success=False)
        self.assertEqual(target.read_text(), "old")
        target.unlink()
        self.cli("install", self.source / "package.toml")
        self.assertEqual([p.name for p in (self.output / ".package").iterdir()], ["st,stm32.json"])
        self.assertEqual(target.read_text(), "new")
        self.assertFalse((target.parent / "test").exists())
        self.assertEqual((target.parent / "include/port.h").read_text(), "header")
        target.write_text("edit")
        self.assertIn("Changed: 1", self.cli("status", "st,stm32"))
        self.cli("uninstall", "st,stm32", success=False)
        self.cli("uninstall", "st,stm32", "--dry-run", "--force")
        self.assertEqual(target.read_text(), "edit")
        self.cli("uninstall", "st,stm32", "--force")
        self.assertFalse(target.exists())
        self.assertFalse((target.parent / "include/port.h").exists())

    def test_only_full_command_is_registered(self):
        for command in ("platform", "pkg"):
            self.assertIn("COMMAND_NOT_FOUND", self.cli("list", success=False, command=command))

    def test_ownership_and_dependencies(self):
        self.cli("install", self.source)
        self.package("other")
        self.assertIn("conflict", self.cli("install", self.source, success=False))
        self.package("other", "lib", '[dependencies]\n"st,stm32" = "2.0"')
        self.cli("install", self.source, success=False)
        self.package("other", "lib", '[dependencies]\n"st,stm32" = "1.0"')
        self.cli("install", self.source)
        listing = self.cli("list")
        # Rich uses spaces or ASCII pipes depending on the output encoding.
        rows = [line.replace("|", " ").split() for line in listing.splitlines()]
        self.assertIn(["other", "1.0", "-", "2", "OK"], rows)
        self.assertIn(["st,stm32", "1.0", "-", "2", "OK"], rows)
        self.cli("uninstall", "st,stm32", "--force", success=False)
        self.cli("uninstall", "other")
        self.assertTrue((self.output / "src/main.c").is_file())

    def test_exclusive_with_legacy_manifest(self):
        legacy = self.source / "install.toml"
        legacy.write_text('[platform]\nname="win"\n[[platform.add]]\nsrc="port.h"\ndst="win.h"\n')
        group = '[install]\nexclusive = "platform"'
        self.package("one", "one", group)
        self.cli("install", self.source)
        self.package("two", "two", group)
        self.cli("install", self.source, success=False)
        self.cli("install", legacy, success=False)
        self.cli("uninstall", "one")
        self.cli("install", legacy)
        self.cli("install", self.source, success=False)

    def test_invalid_rules(self):
        for files in (
            '"../outside" = "out"', 'src = "../outside"', 'src = ".git/hooks"',
            'src = ".package"', 'src = { to = "lib", exclude = true }',
            '"port.h" = "main.c"\n"src/main.c" = "main.c"',
        ):
            with self.subTest(files=files):
                self.package("bad", files=files)
                self.cli("install", self.source, success=False)
                self.assertFalse(self.output.exists())

    def test_recursive_glob_keeps_relative_paths(self):
        self.package("demo", files='"src/**/*.c" = { to = "lib", exclude = ["main.c"] }')
        self.cli("install", self.source)
        self.assertEqual((self.output / "lib/test/skip.c").read_text(), "test")
        self.assertFalse((self.output / "lib/main.c").exists())

    def test_info_status_and_owned_directories(self):
        self.package("demo", extra='description="Example"\nauthors=["Test"]')
        (self.output / "src").mkdir(parents=True)
        self.assertIn("Description: Example", self.cli("info", self.source))
        self.cli("install", self.source)
        self.assertIn("Authors: Test", self.cli("info", "demo"))
        self.cli("status", "--check")
        (self.output / "src/main.c").unlink()
        (self.output / "src/include/port.h").write_text("changed")
        report = self.cli("status", "--check", success=False)
        self.assertIn("Missing: 1", report)
        self.assertIn("Modified: 1", report)
        self.package("other", "other", '[dependencies]\ndemo="1.0"')
        self.assertIn("Damaged dependency", self.cli("install", self.source, success=False))
        self.cli("uninstall", "demo", "--force")
        self.assertTrue((self.output / "src").is_dir())
        self.assertFalse((self.output / "src/include").exists())

    def test_strict_tables_and_arguments(self):
        for extra in ('[instal]\nexclusive="platform"', 'authors="test"',
                      '[dependencis]\nx="1"', '[dependencies]\nx={git="url", typo="t"}'):
            self.package("bad", extra=extra)
            self.cli("install", self.source, success=False)
        for args in (("list", "--force"), ("recover", "--dry-run"), ("update", "x", "--check")):
            self.cli(*args, success=False)
        self.assertFalse(self.output.exists())

    def test_update_preflight_and_unrelated_files(self):
        self.cli("install", self.source)
        target = self.output / "src/main.c"
        header = self.output / "src/include/port.h"
        extra = self.output / "src/extra.c"
        self.package("st,stm32", files='"src/main.c"="src/main.c"\n"port.h"="src/extra.c"')
        (self.source / "src/main.c").write_text("v2")
        extra.write_text("mine")
        self.cli("update", "st,stm32", success=False)
        self.assertEqual(extra.read_text(), "mine")
        extra.unlink()
        preview = self.cli("update", "st,stm32", "--dry-run")
        for action in ("Delete:", "Update:", "Copy:"):
            self.assertIn(action, preview)
        self.assertTrue(header.exists())
        self.assertEqual(target.read_text(), "new")
        target.write_text("mine")
        self.cli("update", "st,stm32", success=False)
        self.assertEqual(target.read_text(), "mine")
        target.write_text("new")
        self.cli("update", "st,stm32")
        self.assertEqual(target.read_text(), "v2")
        self.assertFalse(header.exists())
        self.assertEqual(extra.read_text(), "header")

    def test_sync_graph_conflicts_and_reverse_dependencies(self):
        other = self.root / "other"
        other.mkdir()
        (other / "file").touch()
        manifest = self.root / "packages.toml"
        manifest.write_text('[packages]\nclient={local="repo/demo"}\nbase={local="other"}')
        self.package("client", extra='[dependencies]\nbase="1"')
        base = other / "package.toml"
        text = '[package]\nname="base"\nversion="1"\n[files]\nfile="src/base.c"\n'
        base.write_text(text + '[dependencies]\nclient="1.0"')
        self.assertIn("cycle", self.cli("sync", manifest, success=False))
        base.write_text(text.replace("base.c", "main.c"))
        self.assertIn("conflict", self.cli("sync", manifest, success=False))
        base.write_text(text)
        self.cli("sync", manifest, "--dry-run")
        self.assertFalse(self.output.exists())
        self.cli("sync", manifest)
        self.cli("sync", manifest)
        self.assertFalse((self.output / "packages.lock").exists())
        base.write_text(text.replace('version="1"', 'version="2"'))
        self.assertIn("conflict", self.cli("update", "base", success=False))
        self.cli("uninstall", "client")
        self.cli("uninstall", "base")
        self.assertFalse((self.output / "src").exists())

    def interrupt_deletion(self, action):
        # Terminate after one actual deletion, bypassing Python finally blocks.
        script = """
import os, sys
from pathlib import Path
from framework.application import run_cli
original = Path.unlink
def interrupt(path, *args, **kwargs):
    original(path, *args, **kwargs)
    if path.name == 'main.c':
        os._exit(73)
Path.unlink = interrupt
run_cli(sys.argv[1:])
"""
        result = subprocess.run([sys.executable, "-c", script, "package", action,
                                 "st,stm32", "-o", self.output], cwd=SCRIPTS,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 73, result.stderr)

    def test_recover_after_process_exit(self):
        self.cli("install", self.source)
        self.interrupt_deletion("uninstall")
        self.assertIn("recover", self.cli("list", success=False))
        first = self.output / "src/main.c"
        self.assertFalse(first.exists())
        first.write_text("mine")
        self.cli("recover", success=False)
        self.assertEqual(first.read_text(), "mine")
        first.unlink()
        self.cli("recover")
        self.assertFalse((self.output / "src").exists())
        self.assertFalse((self.output / ".package").exists())
        (self.output / ".package").mkdir()
        (self.output / ".package/install.tmp").touch()
        self.cli("install", self.source, "--dry-run", success=False)
        self.cli("recover")
        self.cli("install", self.source)

    def test_recover_staged_update_without_source(self):
        self.cli("install", self.source)
        (self.source / "src/main.c").write_text("v2")
        self.interrupt_deletion("update")
        (self.source / "src/main.c").unlink()
        self.cli("recover")
        self.assertEqual((self.output / "src/main.c").read_text(), "v2")
        self.cli("status", "--check")

    def test_git_timeout_and_transient_retry(self):
        with patch("subprocess.run", side_effect=[
                subprocess.TimeoutExpired("git", 120),
                subprocess.CompletedProcess([], 1, "", "connection reset"),
                subprocess.CompletedProcess([], 0, "ok", "")]) as run:
            self.assertEqual(_git(".", "fetch", network=True), "ok")
            self.assertEqual(run.call_count, 3)
        with patch("subprocess.run", side_effect=subprocess.TimeoutExpired("git", 120)) as run:
            with self.assertRaisesRegex(ValueError, "timed out"):
                _git(".", "fetch", network=True)
            self.assertEqual(run.call_count, 3)

    def test_parallel_cold_cache_install(self):
        repo = self.source.parent
        _git(repo, "init", "-q", "-b", "main")
        _git(repo, "add", "demo")
        _git(repo, "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
             "commit", "-qm", "initial")
        revision = _git(repo, "rev-parse", "HEAD")
        env = dict(os.environ, HOME=str(self.root), USERPROFILE=str(self.root))

        def install(index):
            output = self.root / f"project-{index}"
            result = subprocess.run(
                [sys.executable, SCRIPTS, "package", "install", repo.as_uri(),
                 "--ref", revision, "--path", "demo", "--cache", "-o", output],
                cwd=self.root, env=env, capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual((output / "src/main.c").read_text(), "new")
            return "Downloading" in result.stdout + result.stderr

        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sum(pool.map(install, range(4))), 1)

    def test_recursive_git_dependencies_and_cache(self):
        repo = self.source.parent
        url = repo.as_uri()
        # A version-only dependency may be provided by a later Git dependency.
        middle = f'[dependencies]\nbase={{git="{url}",ref="main",path="base"}}'
        for name, extra in (("base", ""), ("middle", middle)):
            folder = repo / name
            folder.mkdir()
            (folder / "file").write_text(name)
            (folder / "package.toml").write_text(
                f'[package]\nname="{name}"\nversion="1"\n[files]\nfile="lib/{name}"\n{extra}')
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=repo, check=True)
        subprocess.run(["git", "add", "base", "middle"], cwd=repo, check=True)
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                        "-c", "commit.gpgsign=false", "commit", "-qm", "init"], cwd=repo, check=True)
        self.package("client", extra=(
            f'[dependencies]\nbase="1"\nmiddle={{git="{url}",ref="main",path="middle"}}'))
        with patch.dict(os.environ, {"HOME": str(self.root), "USERPROFILE": str(self.root)}):
            self.assertIn("Downloading", self.cli("install", self.source, "--dry-run", "--cache"))
            self.assertFalse(self.output.exists())
            self.assertNotIn("Downloading", self.cli("install", self.source, "--cache"))
        self.assertEqual((self.output / "lib/base").read_text(), "base")
        self.assertEqual((self.output / "lib/middle").read_text(), "middle")
        self.cli("uninstall", "base", "--force", success=False)

    def test_git_tag_branch_commit_and_subdirectory(self):
        repo = self.source.parent

        def git(*args):
            return subprocess.check_output(
                ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                 "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", *args],
                cwd=repo, text=True,
            ).strip()

        git("init", "-q", "-b", "main")
        git("add", "demo")
        git("commit", "-qm", "initial")
        commit = git("rev-parse", "HEAD")
        git("tag", "v1")
        (self.source / "src/main.c").write_text("latest")
        git("commit", "-qam", "change")
        for ref, expected in (("v1", "new"), (commit, "new"), ("main", "latest")):
            with self.subTest(ref=ref):
                self.cli("install", repo.as_uri(), "--path", "demo", "--ref", ref)
                self.assertEqual((self.output / "src/main.c").read_text(), expected)
                if ref == "v1":
                    self.assertIn(commit, self.cli("status", "st,stm32"))
                    self.package("client", "client", (
                        f'[dependencies]\n"st,stm32" = {{ git = "{repo.as_uri()}", tag = "v1" }}'
                    ))
                    self.cli("install", self.source)
                    self.cli("uninstall", "client")
                self.cli("uninstall", "st,stm32")
        self.cli("install", repo.as_uri(), "--ref", "missing", success=False)
