"""Plan changes against package ownership before touching any project files."""

from contextlib import contextmanager
from pathlib import Path
import hashlib
import json
import os
import shutil

from .manifest import package_name
from .source import checked, relative


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


@contextmanager
def writer(state):
    """The OS releases the advisory lock even after a process is killed."""
    guard = checked(state, state / "writer")
    with guard.open("a+b") as stream:
        try:
            if os.name == "nt":
                import msvcrt
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
                if not os.path.samestat(guard.stat(), os.fstat(stream.fileno())):
                    raise ValueError("Workspace lock changed; retry")
        except OSError as exc:
            raise ValueError(f"Workspace locked: {state}") from exc
        try:
            yield
        finally:
            if os.name == "nt":
                stream.close()
            try:
                guard.unlink()
            except PermissionError:
                pass  # Another Windows process has already opened it.


class Workspace:
    def __init__(self, root: Path):
        self.root = root
        self.state = checked(root, root / ".package")
        self.stage = checked(self.state, self.state / "pending")
        self.installed = {}

    def path(self, key):
        path = checked(self.root, self.root / relative(key))
        if path == self.root:
            raise ValueError("Invalid package path: .")
        return path

    def record(self, name):
        return checked(self.state, self.state / f"{package_name(name)}.json")

    @contextmanager
    def open(self, readonly: bool, recover=False):
        created_root = not self.root.exists()
        try:
            if readonly:
                self.load()
                yield
                return
            self.state.mkdir(parents=True, exist_ok=True)
            with writer(self.state):
                if (self.state / "lock").exists():
                    raise ValueError("Legacy .package/lock exists; verify the old installer has stopped "
                                     "before manually removing its empty lock directory")
                if recover:
                    self.recover()
                else:
                    self.load()
                yield
        finally:
            if not readonly:
                try:
                    self.state.rmdir()
                    if created_root:
                        self.root.rmdir()
                except OSError:
                    pass

    def load(self):
        if self.stage.exists() or (self.state / "install.tmp").exists():
            raise ValueError("Interrupted operation: run `package recover` with the same output directory")
        for path in sorted(self.state.glob("*.json")):
            data = json.loads(self.record(path.stem).read_text(encoding="utf-8"))
            if (not isinstance(data, dict) or data.get("name") != path.stem
                    or not isinstance(data.get("package_version"), str)
                    or not isinstance(data.get("dependencies"), dict)
                    or not isinstance(data.get("files"), dict)
                    or not isinstance(data.get("directories", []), list)):
                raise ValueError(f"Invalid package state: {path}")
            self.installed[path.stem] = data

    def changes(self, name):
        modified, missing = [], []
        for key, expected in self.installed[name]["files"].items():
            path = self.path(key)
            if not path.exists():
                missing.append(key)
            elif not path.is_file() or digest(path) != expected:
                modified.append(key)
        return modified, missing

    def plan(self, records, sources, force, console, preview):
        """records contains only replacements, additions and deletions (None)."""
        owners, managed = {}, set()
        for name, data in self.installed.items():
            managed.update(self.path(key) for key in data.get("directories", []))
            for key in data["files"]:
                path = self.path(key)
                if path in owners:
                    raise ValueError(f"Conflicting ownership: {path}")
                owners[path] = name

        targets, groups, names, commands = {}, {}, set(), {}
        for name, data in (self.installed | records).items():
            if not data:
                continue
            record = self.record(name)
            if record in names:
                raise ValueError(f"Duplicate package: {name}")
            names.add(record)
            for command in data.get("scripts", {}):
                if command in commands:
                    raise ValueError(f"Script conflict: {command} ({commands[command]}, {name})")
                commands[command] = name
            group = data.get("exclusive")
            if group and group in groups:
                raise ValueError(f"Exclusive group '{group}' already used by {groups[group]}")
            if group:
                groups[group] = name
            directories = set()
            for key in data["files"]:
                path = self.path(key)
                if path in targets or owners.get(path, name) != name:
                    raise ValueError(f"File conflict: {path}")
                if name in records and path not in owners and path.exists():
                    raise ValueError(f"Destination already exists: {path}")
                targets[path] = name
                for parent in path.parents:
                    if parent == self.root:
                        break
                    if parent in owners or (parent.exists() and not parent.is_dir()):
                        raise ValueError(f"Invalid destination directory: {parent}")
                    if parent in managed or not parent.exists():
                        directories.add(parent.relative_to(self.root).as_posix())
            if name in records:
                data["directories"] = sorted(directories)
        for target in targets:
            if any(parent in targets for parent in target.parents):
                raise ValueError(f"File/directory conflict: {target}")

        remove, writes, cleanup = {}, {}, set()
        for name, new in records.items():
            old = self.installed.get(name, {})
            files = new["files"] if new else {}
            cleanup.update(old.get("directories", []))
            for key, expected in old.get("files", {}).items():
                path = self.path(key)
                if not path.exists() and force:
                    continue
                if not path.is_file():
                    raise ValueError(f"Missing or invalid file: {path}")
                actual = digest(path)
                if actual != expected and not force:
                    raise ValueError(f"Modified file: {path}; inspect with `package status {name}`")
                if files.get(key) != actual:
                    if (not os.access(path.parent, os.W_OK)
                            or (os.name == "nt" and not os.access(path, os.W_OK))):
                        raise ValueError(f"Cannot remove: {path}")
                    remove[key] = actual
                    if key not in files:
                        console.write(f"Delete: {path}")
            for key, value in files.items():
                if old.get("files", {}).get(key) != value:
                    writes[key] = value
                    console.write(f"{'Update' if key in remove else 'Copy'}: {self.path(key)}")
        changes = {name: data for name, data in records.items()
                   if data != self.installed.get(name)}
        if not preview and changes:
            self.commit(dict(records=changes, remove=remove, writes=writes,
                             cleanup=sorted(cleanup)), sources)

    def commit(self, plan, sources):
        # Only incoming content is staged. Publishing the plan marks the point
        # after which an interrupted operation must be completed forward.
        self.stage.mkdir()
        try:
            for i, (key, expected) in enumerate(plan["writes"].items()):
                incoming = self.stage / str(i)
                shutil.copyfile(sources[self.path(key)], incoming)
                if digest(incoming) != expected:
                    raise ValueError(f"Source changed while staging: {key}")
            temp = self.stage / "plan.tmp"
            temp.write_text(json.dumps(plan), encoding="utf-8")
            temp.rename(self.stage / "plan")
        except (Exception, KeyboardInterrupt):
            shutil.rmtree(self.stage)
            raise
        try:
            self.recover()
        except (OSError, ValueError) as exc:
            raise ValueError(f"{exc}; resolve the problem and run `package recover`") from exc

    def recover(self):
        legacy = checked(self.state, self.state / "install.tmp")
        if legacy.exists():
            if legacy.stat().st_size:
                raise ValueError("Inspect nonempty legacy install.tmp manually; ownership is unknown")
            legacy.unlink()
        if not self.stage.exists():
            return
        journal = checked(self.stage, self.stage / "plan")
        if journal.exists():
            plan = json.loads(journal.read_text(encoding="utf-8"))
            self.apply(plan)
            journal.unlink()
        for path in self.stage.iterdir():
            if path.name == "plan.tmp" or path.name.isdecimal():
                checked(self.stage, path).unlink()
        self.stage.rmdir()

    def apply(self, plan):
        # Recovery can run long after staging. Check the incoming content first
        # so a damaged staging area cannot cause the loss of an old version.
        writes = plan["writes"]
        for i, (key, expected) in enumerate(writes.items()):
            path = self.path(key)
            incoming = checked(self.stage, self.stage / str(i))
            if incoming.exists():
                if digest(incoming) != expected:
                    raise ValueError(f"Staged content changed: {key}")
                if path.exists() and key not in plan["remove"] and not path.samefile(incoming):
                    raise ValueError(f"Destination already exists: {path}")
            elif not path.is_file() or digest(path) != expected:
                raise ValueError(f"Interrupted write changed: {path}")

        # Revalidate each deletion, including on resume. Never delete an
        # unexpected file created or edited after the original preflight.
        for key, expected in plan["remove"].items():
            path = self.path(key)
            if path.exists():
                actual = digest(path)
                if actual == writes.get(key):
                    continue
                if actual != expected:
                    raise ValueError(f"File changed since preflight: {path}")
                path.unlink()
        for i, key in enumerate(writes):
            path = self.path(key)
            incoming = checked(self.stage, self.stage / str(i))
            if not incoming.exists():
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            if os.name == "nt":
                incoming.rename(path)  # Windows rename rejects existing destinations.
            else:
                if not path.exists() or not path.samefile(incoming):
                    os.link(incoming, path)
                incoming.unlink()
        for key in sorted(plan["cleanup"], key=len, reverse=True):
            try:
                self.path(key).rmdir()
            except OSError:
                pass
        for name, data in plan["records"].items():
            manifest = self.record(name)
            if data is None:
                manifest.unlink(missing_ok=True)
            else:
                temp = checked(self.stage, self.stage / "record")
                temp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
                temp.replace(manifest)
