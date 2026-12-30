"""Manage local and Git source packages."""

from argparse import ArgumentParser, Namespace
from pathlib import Path

from framework.command import Command, CommandResult, CommandSpec
from framework.completion import DIRECTORY_COMPLETION, attach_path_completion
from framework.context import CommandContext
from .resolver import Resolver
from .workspace import Workspace


class PackageCommand(Command):
    spec = CommandSpec(name="package", description="Manage local and Git source packages")

    def configure(self, parser: ArgumentParser) -> None:
        parser.epilog = """Examples:
  python scripts package install ./my-package --dry-run
  python scripts package install https://example.org/repo.git --ref v1.0 --path demo
  python scripts package update demo --ref v2.0
  python scripts package info demo
  python scripts package status --check
  python scripts package sync packages.toml
  python scripts package uninstall demo
  python scripts package recover

Only install trusted packages: Git dependencies are fetched recursively.
Use package recover to finish an interrupted operation."""
        parser.add_argument("action", choices=("install", "update", "uninstall", "list",
                                               "info", "status", "sync", "recover"))
        parser.add_argument("item", nargs="?", help="Source, installed name or sync manifest")
        parser.add_argument("--ref", help="Git tag, branch or full commit ID")
        parser.add_argument("--path", help="Package directory within the source tree")
        attach_path_completion(parser.add_argument(
            "-o", "--output", help="Destination (default: project root)",
        ), DIRECTORY_COMPLETION)
        parser.add_argument("--dry-run", action="store_true", help="Preview changes")
        parser.add_argument("--force", action="store_true", help="Uninstall even if files have changed")
        parser.add_argument("--check", action="store_true", help="Fail status if files changed")
        parser.add_argument("--cache", action="store_true", help="Reuse Git objects in ~/.cache/mrx/package")

    @staticmethod
    def validate(args):
        action = args.action
        if action in ("list", "recover") and args.item is not None:
            raise ValueError(f"{action} takes no argument")
        if action in ("install", "update", "uninstall", "info") and not args.item:
            raise ValueError(f"{action} requires an argument")
        for option, actions in (
                ("force", ("uninstall",)), ("check", ("status",)),
                ("ref", ("install", "info", "update")), ("path", ("install", "info")),
                ("cache", ("install", "info", "update", "sync")),
                ("dry_run", ("install", "update", "uninstall", "sync"))):
            value = getattr(args, option)
            if value is not None and value is not False and action not in actions:
                raise ValueError(f"--{option.replace('_', '-')} cannot be used with {action}")

    def execute(self, context: CommandContext, arguments: Namespace) -> CommandResult:
        try:
            self.validate(arguments)
            output = (context.resolve_path(arguments.output) if arguments.output
                      else context.project_root.resolve())
            workspace = Workspace(output)
            readonly = arguments.dry_run or arguments.action in ("list", "status", "info")
            cache = Path.home() / ".cache/mrx/package" if arguments.cache else None
            with (workspace.open(readonly, arguments.action == "recover"),
                  Resolver(workspace, context, cache) as resolver):
                self.run_action(context, arguments, workspace, resolver)
        except (OSError, ValueError) as exc:
            return CommandResult.failure(str(exc))
        return CommandResult.success()

    def run_action(self, context, args, workspace, resolver):
        action, item = args.action, args.item
        console = context.console
        installed = workspace.installed
        if action == "recover":
            console.write("Recovery complete")
            return
        if action == "info":
            if item in installed and args.ref is None and args.path is None:
                data = installed[item]
            else:
                data, _ = resolver.read(item, args.ref, args.path or ".")
            self.describe(console, data)
            return
        if action in ("status", "update", "uninstall") and item is not None and item not in installed:
            raise ValueError(f"Package not installed: {item}")
        if action in ("list", "status"):
            self.report(console, workspace, args)
            return
        if action == "install":
            resolver.add(item, args.ref, args.path or ".")
        elif action == "update":
            old = installed[item]
            resolver.add(old["source"], args.ref if args.ref is not None else old.get("ref"),
                         old.get("path", "."), item)
        elif action == "sync":
            manifest = (context.resolve_path(item) if item else workspace.root / "packages.toml")
            resolver.sync(manifest)
        elif action == "uninstall":
            resolver.records[item] = None
        resolver.resolve()
        workspace.plan(resolver.records, resolver.sources, args.force, console, args.dry_run)

    @staticmethod
    def describe(console, data):
        console.write(f"Package: {data['name']} {data['package_version']}")
        for name, path in data.get("scripts", {}).items():
            if isinstance(path, dict):
                path = path["plugin"]
            console.write(f"Script: {name} -> {path}")
        for key, value in data.get("metadata", {}).items():
            text = ", ".join(value) if isinstance(value, list) else value
            console.write(f"{key.title()}: {text}")
        for key in ("source", "path", "ref", "commit", "exclusive"):
            if data.get(key):
                console.write(f"{key.title()}: {data[key]}")
        console.write(f"Dependencies: {data['dependencies'] or 'None'}")
        console.write(f"Files: {len(data['files'])}")

    def report(self, console, workspace, args):
        if not workspace.installed:
            console.write("No packages installed")
            return
        rows = []
        changed = 0
        for name in ([args.item] if args.item else workspace.installed):
            data = workspace.installed[name]
            modified, missing = workspace.changes(name)
            count = len(modified) + len(missing)
            changed += count
            if args.action == "list":
                status = "Missing" if missing else "Modified" if modified else "OK"
                rows.append((name, data["package_version"], data.get("exclusive") or "-",
                             str(len(data["files"])), status))
            else:
                self.describe(console, data)
                console.write(f"Changed: {count}")
                for label, paths in (("Modified", modified), ("Missing", missing)):
                    console.write(f"{label}: {len(paths)}")
                    for path in paths:
                        console.write(f"  {path}")
        if rows:
            console.table(("NAME", "VERSION", "GROUP", "FILES", "STATUS"), rows)
        if args.check and changed:
            raise ValueError(f"{changed} package file(s) changed")
