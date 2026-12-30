"""Check the sources actually installed by CI, including local working trees."""

from functools import cache
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from ci import dependencies, run
from ci.common import scheduler
from ci.common.fixtures import package_root
from ci.integration import sources


class DependencyTests(unittest.TestCase):
    def test_configured_packages_install(self):
        seen = set()
        for repo, spec in dependencies.REPOSITORIES.items():
            self.assertNotIn("ref", spec)
            local = os.environ.get(dependencies.source_key(repo))
            for package, subdir in spec["packages"].items():
                with self.subTest(repo=repo, package=package):
                    alias = package.rsplit(",", 1)[-1]
                    self.assertNotIn(alias, seen)
                    seen.add(alias)
                    root = package_root(alias)
                    state = root / ".package" / f"{package}.json"
                    data = json.loads(state.read_text(encoding="utf-8"))
                    self.assertEqual(data["name"], package)
                    self.assertEqual(data["path"], subdir)
                    self.assertTrue(data["files"])
                    files = [Path(name) for name in data["files"]]
                    self.assertTrue(any(path.name == "README.md" for path in files))
                    for path in files:
                        self.assertTrue((root / path).is_file(), path)
                        self.assertFalse({"tests", "ci", ".github", "__pycache__"}
                                         .intersection(path.parts), path)
                    if repo.startswith("platform-"):
                        self.assertIn(Path("platform/README.md"), files)
                        self.assertIn(Path("include/mrX/platform/Kconfig"), files)
                    if local:
                        self.assertEqual(Path(data["source"]), Path(local))
                        self.assertNotIn("commit", data)
                    else:
                        self.assertEqual(data["source"], f"https://github.com/mrXena/{repo}.git")
                        self.assertEqual(data["commit"], dependencies.revision(repo))

    def test_main_is_shared_by_packages_and_test_sources(self):
        repo = "component-xvm"
        commit = "a" * 40
        resolve = cache(dependencies._main_head.__wrapped__)
        with (patch.object(dependencies, "_main_head", resolve),
              patch.dict(os.environ, {}, clear=True),
              patch("subprocess.check_output", return_value=f"{commit}\trefs/heads/main\n") as ls,
              patch.object(sources, "snapshot") as snapshot):
            for package in ("xvm", "xvm-isa-riscv32"):
                command = dependencies.install_command(package)
                self.assertEqual(command[command.index("--ref") + 1], commit)
            child = dependencies.revision_environment(os.environ, {repo})
            resolve.cache_clear()
            with patch.dict(os.environ, child):
                sources.checkout(repo)
            snapshot.assert_called_once_with(repo, commit)
            ls.assert_called_once()
            self.assertEqual(ls.call_args.args[0][-1], "refs/heads/main")

    def test_invalid_main_never_falls_back_to_cache(self):
        with (patch("subprocess.check_output", return_value="bad\trefs/heads/main\n"),
              self.assertRaisesRegex(SystemExit, "invalid main revision")):
            dependencies._main_head.__wrapped__("platform-windows")

    def test_local_override_in_both_runners(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "stm32"
            folder.mkdir()
            (folder / "package.toml").write_text('[package]\nname="st,stm32"\n', encoding="utf-8")
            for parse, flags in ((run.parse_args, ["--only-scripts"]),
                                 (scheduler.parse_args, ["--job", "f407"])):
                args = parse([*flags, "--platform", f"st={tmp}"])
                with patch.dict(os.environ, dependencies.source_environment(args)):
                    revisions = dependencies.revision_environment(os.environ, {"platform-st"})
                    self.assertEqual(revisions, {})
                    command = dependencies.install_command("stm32")
                    self.assertEqual(command[4:], [str(Path(tmp).resolve()), "--path", "stm32"])

    def test_invalid_overrides_do_not_fall_back_to_git(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "package.toml").write_text('[package]\nname="win"\n', encoding="utf-8")
            for flags in (["--component", f"crypto={tmp}"], ["--platform", "st="],
                          ["--platform", f"unknown={tmp}"], ["--platform", f"st={tmp}"],
                          ["--platform", f"windows={tmp}"] * 2):
                with self.subTest(flags=flags), self.assertRaises(SystemExit):
                    dependencies.source_environment(scheduler.parse_args(flags))
