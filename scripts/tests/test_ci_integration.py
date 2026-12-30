"""Contract between repository entry points, nightly runs and the host runner."""

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from ci.dependencies import REPOSITORIES, revision_key, source_key
from ci.integration import host, run


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("ci.dependencies.revision", return_value="1" * 40))

    def test_drivers_run_binding_and_runtime_tests(self):
        repo = "component-drivers"
        with (patch.object(run, "snapshot", return_value=Path.cwd()) as checkout,
              patch.object(run.subprocess, "run") as start):
            start.return_value.returncode = 0
            self.assertEqual(run.main([repo, "--job", "win64"]), 0)
            checkout.assert_called_once_with(repo, "1" * 40)
            bindings, runtime = start.call_args_list
            self.assertEqual(runtime.kwargs["env"][revision_key(repo)], "1" * 40)
            self.assertIn("unittest", bindings.args[0])
            self.assertEqual(runtime.args[0][-2:], ["--suite", "external_drivers"])

    def test_repository_matrix(self):
        self.assertEqual(set(run.jobs_for("platform-st")), {"f103", "f407", "h563", "h743"})
        self.assertEqual(set(run.jobs_for("platform-wch")), {"ch32v003", "ch32v203", "ch32v307"})
        self.assertEqual(run.jobs_for("platform-xilinx"), ["zed"])
        self.assertIn("sha256-only", run.jobs_for("component-crypto"))
        self.assertEqual(run.jobs_for("component-xvm"),
                         ["win64", "win32", "win64-sanitizers", "win64-no-marshal"])

    def test_xvm_raw_syscalls_are_isolated_to_one_job(self):
        modes = []

        def record(command, *, env, cwd):
            if "--target" in command:
                self.assertEqual(command[command.index("--target") + 1], "win64")
                modes.append(env["MRX_CI_XVM_NO_MARSHAL"])
            return run.subprocess.CompletedProcess(command, 0)

        with (patch.object(run, "snapshot", return_value=Path.cwd()),
              patch.object(run.subprocess, "run", side_effect=record)):
            self.assertEqual(run.main(["component-xvm", "--job", "win64-no-marshal",
                                       "--job", "win64"]), 0)
        self.assertEqual(modes, ["1", ""])

    def test_xvm_runs_xvm_suite(self):
        repo = "component-xvm"
        with (tempfile.TemporaryDirectory() as directory,
              patch.object(run, "snapshot", return_value=Path(directory)),
              patch.object(run.subprocess, "run") as start):
            start.return_value.returncode = 0
            self.assertEqual(run.main([repo, "--job", "win64"]), 0)
            start.assert_called_once()
            self.assertEqual(start.call_args.args[0][-2:], ["--suite", "xvm"])
            tests = Path(directory) / "tests"
            tests.mkdir()
            (tests / "test_vidlc.py").touch()
            start.reset_mock()
            self.assertEqual(run.main([repo, "--job", "win64"]), 0)
            self.assertIn("unittest", start.call_args_list[0].args[0])
            self.assertEqual(start.call_args.args[0][-2:], ["--suite", "xvm"])

    def test_xvm_uses_installed_plugin_only_for_vidl_checkouts(self):
        with (tempfile.TemporaryDirectory() as directory,
              patch.dict(os.environ, {"MRX_CI_RV32_GUEST": ""}),
              patch.object(host.subprocess, "run") as start):
            root = Path(directory)
            source = root / "component-xvm/tests"
            source.mkdir(parents=True)
            tests = root / ".ci-tests"
            host.prepare_xvm(root, source, tests)
            start.assert_not_called()
            interface = source / "syscall.vidl"
            interface.touch()
            generated = root / "include/mrX/xvmgen"
            generated.mkdir(parents=True)
            host.prepare_xvm(root, source, tests)
            self.assertEqual(start.call_args.args[0][2:],
                             ["scripts", "vidlc", interface, "--src-dir", tests])
            self.assertEqual(start.call_args.kwargs["cwd"], root)
            self.assertTrue((generated / "guest_image.h").is_file())
            self.assertEqual(list(source.iterdir()), [interface])

    def test_default_and_latest_share_revisions_and_propagate_failure(self):
        repo = "platform-windows"
        for flags in ([], ["--latest"]):
            with self.subTest(flags=flags), patch.object(run.subprocess, "run") as start:
                start.return_value.returncode = 7
                self.assertEqual(run.main([repo, *flags, "--job", "win64"]), 1)
                self.assertEqual(start.call_args.kwargs["env"][revision_key(repo)], "1" * 40)
                self.assertIn("win_sim", start.call_args.args[0])

    def test_build_ignores_parent_source_and_component(self):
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
        with (patch.object(run, "revision_environment") as resolve,
              patch.object(run.subprocess, "run") as start):
            for repo in REPOSITORIES:
                self.assertEqual(run.main([repo, "--latest", "--dry-run"]), 0)
                self.assertEqual(run.main([repo, "--dry-run"]), 0)
            resolve.assert_not_called()
            start.assert_not_called()
