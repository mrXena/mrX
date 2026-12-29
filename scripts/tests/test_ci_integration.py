"""Contract between repository entry points, nightly runs and the host runner."""

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from ci.dependencies import REPOSITORIES, source_key
from ci.integration import run


class IntegrationTests(unittest.TestCase):
    def test_pinned_drivers_run_binding_and_runtime_tests(self):
        repo = "component-drivers"
        with (patch.object(run, "snapshot", return_value=Path.cwd()) as checkout,
              patch.object(run.subprocess, "run") as start):
            start.return_value.returncode = 0
            self.assertEqual(run.main([repo, "--job", "win64"]), 0)
            checkout.assert_called_once_with(repo, REPOSITORIES[repo]["ref"])
            bindings, runtime = start.call_args_list
            self.assertIn("unittest", bindings.args[0])
            self.assertEqual(runtime.args[0][-2:], ["--suite", "external_drivers"])

    def test_repository_matrix(self):
        self.assertEqual(set(run.jobs_for("platform-st")), {"f103", "f407", "h563", "h743"})
        self.assertEqual(set(run.jobs_for("platform-wch")), {"ch32v003", "ch32v203", "ch32v307"})
        self.assertEqual(run.jobs_for("platform-xilinx"), ["zed"])
        self.assertIn("sha256-only", run.jobs_for("component-crypto"))
        self.assertEqual(run.jobs_for("component-xvm"),
                         ["win64", "win32", "win64-sanitizers"])

    def test_pinned_xvm_runs_xvm_suite(self):
        repo = "component-xvm"
        with patch.object(run.subprocess, "run") as start:
            start.return_value.returncode = 0
            self.assertEqual(run.main([repo, "--job", "win64"]), 0)
            self.assertEqual(start.call_args.args[0][-2:], ["--suite", "xvm"])

    def test_latest_uses_resolved_checkout_and_propagates_failure(self):
        repo = "platform-windows"
        revision = "1" * 40
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            (root / "package.toml").write_text('[package]\nname="win"\n', encoding="utf-8")
            with (patch.object(run.subprocess, "check_output", return_value=f"{revision}\trefs/heads/main"),
                  patch.object(run, "snapshot", return_value=root) as checkout,
                  patch.object(run.subprocess, "run") as start):
                start.return_value.returncode = 7
                self.assertEqual(run.main([repo, "--latest", "--job", "win64"]), 1)
            checkout.assert_called_once_with(repo, revision)
            self.assertEqual(start.call_args.kwargs["env"][source_key(repo)], str(root))
            self.assertIn("win_sim", start.call_args.args[0])

    def test_pinned_build_ignores_parent_source_and_component(self):
        repo = "platform-st"
        with (patch.dict(os.environ, {source_key(repo): "wrong", "MRX_CI_COMPONENT_TEST": "crypto"}),
              patch.object(run.subprocess, "run") as start):
            start.return_value.returncode = 0
            self.assertEqual(run.main([repo, "--job", "f407", "--upstream-sdk"]), 0)
            env = start.call_args.kwargs["env"]
            self.assertNotIn(source_key(repo), env)
            self.assertNotIn("MRX_CI_COMPONENT_TEST", env)
            self.assertIn("--upstream-sdk", start.call_args.args[0])

    def test_preview_never_downloads_or_builds(self):
        with (patch.object(run.subprocess, "check_output") as resolve,
              patch.object(run.subprocess, "run") as start):
            for repo in REPOSITORIES:
                self.assertEqual(run.main([repo, "--latest", "--dry-run"]), 0)
            resolve.assert_not_called()
            start.assert_not_called()
