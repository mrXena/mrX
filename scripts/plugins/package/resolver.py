"""Resolve sources and validate the final dependency graph before applying it."""

from contextlib import ExitStack
from pathlib import Path

from .manifest import Package, project_packages
from .scripts import validate_scripts
from .source import GIT_PREFIXES, package_source
from .workspace import digest


def matches(data, spec):
    if isinstance(spec, str):
        return data["package_version"] == spec
    return (data.get("source") == spec["git"]
            and ("path" not in spec or data.get("path", ".") == spec["path"])
            and all(data.get(key) == spec[key] for key in ("ref", "tag") if key in spec))


class Resolver(ExitStack):
    def __init__(self, workspace, context, cache):
        super().__init__()
        self.workspace = workspace
        self.context = context
        self.console = context.console
        self.cache = cache
        self.records = {}
        self.sources = {}

    def read(self, source, ref=None, subdir=".", cwd=None):
        root, origin = self.enter_context(package_source(
            cwd or self.context.cwd, source, ref, subdir, self.cache, self.console))
        path = root / "package.toml" if root.is_dir() else root
        if path.name not in ("package.toml", "install.toml"):
            raise ValueError(f"Expected a package manifest: {path}")
        pkg = Package.load(path)
        files = {}
        paths = {}
        for rule in pkg.files:
            for src, target in rule.expand(path.parent, self.workspace.root):
                if target in paths:
                    raise ValueError(f"Duplicate destination: {target}")
                paths[target] = src
                files[target.relative_to(self.workspace.root).as_posix()] = digest(src)
        if not files:
            raise ValueError("No files selected for installation")
        data = dict(origin, name=pkg.name, package_version=pkg.version, metadata=pkg.metadata,
                    exclusive=pkg.exclusive, dependencies=pkg.dependencies, files=files)
        if pkg.scripts:
            data["scripts"] = validate_scripts(pkg.scripts, files)
        return data, paths

    def add(self, source, ref=None, subdir=".", expected=None, cwd=None):
        data, paths = self.read(source, ref, subdir, cwd)
        name = data["name"]
        if expected is not None and expected != name:
            raise ValueError(f"Expected package {expected}, got {name}")
        old = self.workspace.installed.get(name)
        if old and expected is None:
            raise ValueError(f"Already installed: {name}")
        if old and old["source"] != data["source"]:
            raise ValueError(f"Source conflict for {name}; uninstall explicitly before switching")
        self.records[name] = data
        self.sources.update(paths)
        self.console.write(f"Package: {name} {data['package_version']}")
        if data.get("commit"):
            self.console.write(f"Commit: {data['commit']}")
        return data

    def from_spec(self, name, spec, cwd=None):
        source = spec.get("git") or spec.get("local")
        if ("git" in spec) != source.startswith(GIT_PREFIXES):
            raise ValueError(f"Expected {'Git URL' if 'git' in spec else 'local path'} for {name}")
        data = self.add(source, spec.get("ref", spec.get("tag")), spec.get("path", "."), name, cwd)
        if "tag" in spec and data.get("tag") != spec["tag"]:
            raise ValueError(f"Expected Git tag {spec['tag']} for {name}")

    def sync(self, manifest: Path):
        for name, spec in project_packages(manifest).items():
            self.from_spec(name, spec, manifest.parent)

    def resolve(self):
        installed = self.workspace.installed
        # Discover all explicit sources first, including providers of version-only
        # requirements. This makes resolution independent of declaration order.
        queue = list(self.records.values())
        for data in queue:
            if not data:
                continue
            for name, spec in data["dependencies"].items():
                if isinstance(spec, dict) and name not in self.records and name not in installed:
                    self.from_spec(name, spec)
                    queue.append(self.records[name])

        final = installed | self.records
        visited = set()

        def visit(name, stack):
            if name in stack:
                raise ValueError("Dependency cycle: " + " -> ".join((*stack, name)))
            if name in visited:
                return
            for dep, spec in final[name]["dependencies"].items():
                data = final.get(dep)
                if not data:
                    raise ValueError(f"Missing dependency: {dep} is required by {name} ({spec})")
                if not matches(data, spec):
                    raise ValueError(f"Dependency conflict: {name} requires {dep} ({spec})")
                visit(dep, (*stack, name))
            visited.add(name)

        for name, data in final.items():
            if data:
                visit(name, ())

        checked = set()

        def verify(name):
            if name in checked:
                return
            checked.add(name)
            if name not in self.records:
                modified, missing = self.workspace.changes(name)
                if missing:
                    raise ValueError(f"Damaged dependency {name}: missing {missing[0]}")
                if modified:
                    self.console.warning(f"Modified dependency {name}: {len(modified)} file(s)")
            for dep in final[name]["dependencies"]:
                verify(dep)

        for name, data in self.records.items():
            if data:
                verify(name)
