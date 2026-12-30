"""Discover declared package commands and load their code on demand."""

from argparse import ArgumentParser, Namespace
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import re
import subprocess
import sys

from framework.builtins import CdCommand, ClearCommand, ExitCommand, HelpCommand
from framework.builtins import HistoryCommand, ListCommand, PwdCommand, QuitCommand
from framework.command import Command, CommandResult, CommandSpec
from framework.context import CommandContext, current_environment
from framework.diagnostics import Diagnostic, DiagnosticLevel
from framework.registry import CommandRegistry
from framework.plugin import ApplicationServices, PluginLoadError, plugin_from_module
from plugins.catalog import BUILTIN_COMMANDS
from .source import checked, relative
from .workspace import Workspace


_RESERVED = BUILTIN_COMMANDS | {"shell"} | {
    identifier
    for command in (CdCommand, ClearCommand, ExitCommand, HelpCommand,
                    HistoryCommand, ListCommand, PwdCommand, QuitCommand)
    for identifier in (command.spec.name, *command.spec.aliases)
}


def entry_file(path: Path) -> Path:
    return path if path.suffix == ".py" else path / "__main__.py"


def validate_scripts(scripts: dict, files: dict) -> dict:
    """Require each entry point to be installed by the declaring package."""
    if not isinstance(scripts, dict):
        raise ValueError("Invalid [scripts] table")
    result = {}
    for name, target in scripts.items():
        if not re.fullmatch("[a-z][a-z0-9-]*", name) or name in _RESERVED:
            raise ValueError(f"Invalid or reserved script name: {name}")
        plugin = isinstance(target, dict) and target.keys() == {"plugin"}
        path = relative(target["plugin"] if plugin else target)
        entry = path / "__init__.py" if plugin else entry_file(path)
        if not path.parts or entry.as_posix() not in files:
            raise ValueError(f"Script entry is not installed by this package: {target}")
        result[name] = {"plugin": path.as_posix()} if plugin else path.as_posix()
    return result


class ScriptCommand(Command):
    """Pass the original argument vector to a standalone Python tool."""

    forward_arguments = True

    def __init__(self, name: str, package: str, path: Path) -> None:
        self.spec = CommandSpec(name, f"Run {name} (package: {package})", category="package")
        self.path = path

    def execute(self, context: CommandContext, arguments: Namespace) -> CommandResult:
        try:
            entry = checked(context.project_root, entry_file(self.path))
            if not entry.is_file():
                raise ValueError(f"Missing script entry: {entry}")
            result = subprocess.run([sys.executable, "-B", str(self.path), *arguments.argv],
                                    cwd=context.cwd)
        except (OSError, ValueError) as exc:
            return CommandResult.failure(str(exc), code="SCRIPT_FAILED")
        return CommandResult(exit_code=result.returncode)


class PluginCommand(Command):
    """Load a single declared command only when its parser is requested."""

    def __init__(self, name: str, package: str, path: Path, services: ApplicationServices) -> None:
        self.spec = CommandSpec(name, f"Run {name} (package: {package})", category="package")
        self.path = path
        self.services = services
        self.key = f"_mrx_package_{name.replace('-', '_')}_{id(self)}"
        self.command = None

    def load(self) -> Command:
        entry = checked(self.services.project_root, self.path / "__init__.py")
        spec = spec_from_file_location(self.key, entry)
        module = module_from_spec(spec)
        sys.modules[self.key] = module
        # Keep unmanaged bytecode out of package-owned directories.
        previous = sys.dont_write_bytecode
        try:
            sys.dont_write_bytecode = True
            spec.loader.exec_module(module)
            plugin = plugin_from_module(self.services, module)
            command, = plugin.commands
            if command.spec.name != self.spec.name or command.spec.aliases or tuple(command.subcommands()):
                raise ValueError(f"Expected one standalone command named {self.spec.name}")
            return command
        except BaseException:
            self.unload()
            raise
        finally:
            sys.dont_write_bytecode = previous

    def unload(self) -> None:
        for module in tuple(sys.modules):
            if module == self.key or module.startswith(self.key + "."):
                del sys.modules[module]

    def create_parser(self, prog: str) -> ArgumentParser:
        try:
            if self.command is None:
                self.command = self.load()
            return self.command.create_parser(prog)
        except (Exception, SystemExit) as exc:
            raise PluginLoadError(f"Cannot prepare {self.spec.name}: {exc}") from exc

    def complete(self, context, request):
        return self.command.complete(context, request) if self.command else ()

    def execute(self, context: CommandContext, arguments: Namespace) -> CommandResult:
        return self.command.execute(context, arguments)


def refresh_scripts(root: Path, registry: CommandRegistry, console) -> list[Diagnostic]:
    """Refresh the shell and help registry from the installed package records."""
    for node in registry.roots():
        if isinstance(node.command, PluginCommand):
            node.command.unload()
        if isinstance(node.command, (ScriptCommand, PluginCommand)):
            registry.unregister_leaf(node.command.spec.name)
    diagnostics = []
    try:
        workspace = Workspace(root)
        workspace.load()
    except (OSError, ValueError) as exc:
        return [Diagnostic(DiagnosticLevel.WARNING, "PACKAGE_STATE_INVALID", str(exc))]
    services = ApplicationServices(root, current_environment(), console)
    for name, data in workspace.installed.items():
        try:
            scripts = validate_scripts(data.get("scripts", {}), data["files"])
            for command, target in scripts.items():
                if isinstance(target, dict):
                    path = workspace.path(target["plugin"])
                    registry.register(PluginCommand(command, name, path, services))
                else:
                    registry.register(ScriptCommand(command, name, workspace.path(target)))
        except (OSError, ValueError) as exc:
            diagnostics.append(Diagnostic(DiagnosticLevel.WARNING, "PACKAGE_SCRIPT_INVALID",
                                          f"{name}: {exc}"))
    return diagnostics
