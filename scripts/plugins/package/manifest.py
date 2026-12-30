"""Read package.toml and expand source-to-destination mappings."""

from dataclasses import dataclass
from fnmatch import fnmatchcase
from functools import lru_cache
from pathlib import Path
import re
import tomllib

from .source import checked, relative


def _text(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Expected a non-empty string: {field}")
    return value


def package_name(value: str) -> str:
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.,-]*", _text(value, "package.name"))
            or value.endswith(".")
            or re.match(r"(?i)(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)", value)):
        raise ValueError(f"Invalid package name: {value}")
    return value


def reference(spec: dict, *, project=False) -> dict:
    allowed = {"git", "ref", "tag", "path"}
    if project:
        allowed.add("local")
    if (not isinstance(spec, dict) or spec.keys() - allowed
            or ("git" in spec) == ("local" in spec)
            or {"tag", "ref"} <= spec.keys()):
        raise ValueError("Expected one source with optional ref and path")
    result = {key: _text(value, key) for key, value in spec.items()}
    if "path" in result:
        result["path"] = relative(result["path"]).as_posix()
    return result


def project_packages(path: Path) -> dict:
    with path.open("rb") as stream:
        data = tomllib.load(stream)
    if data.keys() != {"packages"} or not isinstance(data["packages"], dict):
        raise ValueError("Expected [packages] in packages.toml")
    return {package_name(name): reference(spec, project=True)
            for name, spec in data["packages"].items()}


@lru_cache(maxsize=4096)
def _matches(parts: tuple[str, ...], pattern: tuple[str, ...]) -> bool:
    """Match whole path segments; ** consumes zero or more segments."""
    if not pattern:
        return not parts
    if pattern[0] == "**":
        return _matches(parts, pattern[1:]) or bool(parts and _matches(parts[1:], pattern))
    return bool(parts and fnmatchcase(parts[0], pattern[0]) and _matches(parts[1:], pattern[1:]))


@dataclass(frozen=True)
class Mapping:
    source: Path
    destination: str
    exclude: list[Path]

    @classmethod
    def parse(cls, key: str, value: object):
        if isinstance(value, str):
            value = {"to": value}
        if not isinstance(value, dict) or value.keys() - {"to", "exclude"}:
            raise ValueError(f"Invalid mapping for {key}: expected a path or {{ to, exclude }}")
        exclude = value.get("exclude", [])
        if not isinstance(exclude, list):
            raise ValueError(f"Expected an exclude array for {key}")
        destination = _text(value.get("to"), f"files.{key}.to")
        relative(destination)
        return cls(relative(key), destination, [relative(item) for item in exclude])

    def expand(self, root: Path, output: Path):
        parts = self.source.parts
        split = next((i for i, part in enumerate(parts) if any(c in part for c in "*?[")), len(parts))
        pattern = parts[split:]
        source = checked(root, root.joinpath(*parts[:split]))
        destination = output / relative(self.destination)
        if source.is_dir():
            paths = sorted(source.rglob("*"))
        elif source.is_file() and not pattern:
            paths = [source]
            if destination == output or destination.is_dir() or self.destination.endswith(("/", "\\")):
                destination /= source.name
        else:
            raise ValueError(f"Source path not found: {self.source}")

        matched = not pattern
        for path in paths:
            local = path.relative_to(source) if path != source else Path(source.name)
            if any(part.lower() in {".git", ".package", ".platform"} for part in local.parts):
                continue
            # A directory match includes its descendants, as in platform.add.
            prefixes = [local.parts[:i] for i in range(1, len(local.parts) + 1)]
            if pattern and not any(_matches(prefix, pattern) for prefix in prefixes):
                continue
            matched = True
            if any(_matches(prefix, rule.parts) for rule in self.exclude for prefix in prefixes):
                continue
            checked(root, path)
            if path.is_file():
                target = destination / relative(local.as_posix()) if path != source else destination
                checked(output, target)
                yield path, target
        if not matched:
            raise ValueError(f"No matches for source: {self.source}")


@dataclass(frozen=True)
class Package:
    name: str
    version: str
    exclusive: str | None
    files: list[Mapping]
    dependencies: dict
    metadata: dict
    scripts: dict

    @classmethod
    def load(cls, path: Path):
        with checked(path.parent, path).open("rb") as stream:
            data = tomllib.load(stream)
        # Legacy ports use install.toml. Never take the output
        # directory from a repository-controlled [dir].dst.
        if path.name == "install.toml":
            info = data.get("platform")
            if not isinstance(info, dict) or not isinstance(info.get("add"), list):
                raise ValueError("Invalid legacy platform manifest")
            directory = data.get("dir", {})
            if not isinstance(directory, dict) or directory.get("src", ".") != ".":
                raise ValueError("Legacy platform sources must be relative to install.toml")
            files = []
            for rule in info["add"]:
                if not isinstance(rule, dict):
                    raise ValueError("Invalid platform.add rule")
                files.append(Mapping.parse(rule.get("src"), rule.get("dst")))
            return cls(package_name(info.get("name")), "legacy", "platform", files, {}, {}, {})
        unknown = data.keys() - {"package", "install", "files", "dependencies", "scripts"}
        if unknown:
            raise ValueError(f"Unknown package sections: {sorted(unknown)}")
        for key in ("package", "install", "files", "dependencies", "scripts"):
            if not isinstance(data.get(key, {}), dict):
                raise ValueError(f"Invalid table: [{key}]")
        info = data.get("package", {})
        metadata = {}
        for key, value in info.items():
            if key in ("name", "version"):
                continue
            if key == "authors" and isinstance(value, list):
                metadata[key] = [_text(author, "authors") for author in value]
            elif key in ("description", "license", "repository"):
                metadata[key] = _text(value, key)
            else:
                raise ValueError(f"Invalid package field: {key}")
        install = data.get("install", {})
        if install.keys() - {"exclusive"}:
            raise ValueError("Only 'exclusive' is supported in [install]")
        exclusive = _text(install["exclusive"], "install.exclusive") if "exclusive" in install else None
        files = [Mapping.parse(key, value) for key, value in data.get("files", {}).items()]
        if not files:
            raise ValueError("Missing or empty [files] table")
        dependencies = data.get("dependencies", {})
        for name, spec in dependencies.items():
            package_name(name)
            if isinstance(spec, dict):
                dependencies[name] = reference(spec)
            else:
                _text(spec, f"dependencies.{name}")
        return cls(package_name(info.get("name")), _text(info.get("version"), "package.version"),
                   exclusive, files, dependencies, metadata, data.get("scripts", {}))
