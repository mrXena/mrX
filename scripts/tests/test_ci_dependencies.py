"""Check the sources actually installed by CI, including local working trees."""

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from ci import dependencies, run
from ci.common import scheduler
from ci.common.fixtures import package_root


class DependencyTests(unittest.TestCase):
    def test_configured_packages_install(self):
        seen = set()
        for repo, spec in dependencies.REPOSITORIES.items():
            self.assertRegex(spec["ref"], r"^[0-9a-f]{40}$")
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
                    if local:
                        self.assertEqual(Path(data["source"]), Path(local))
                        self.assertNotIn("commit", data)
                    else:
                        self.assertEqual(data["source"], f"https://github.com/mrXena/{repo}.git")
                        self.assertEqual(data["commit"], spec["ref"])

    def test_local_override_in_both_runners(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "stm32"
            folder.mkdir()
            (folder / "package.toml").write_text('[package]\nname="st,stm32"\n', encoding="utf-8")
            for parse, flags in ((run.parse_args, ["--only-scripts"]),
                                 (scheduler.parse_args, ["--job", "f407"])):
                args = parse([*flags, "--platform", f"st={tmp}"])
                with patch.dict(os.environ, dependencies.source_environment(args)):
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
