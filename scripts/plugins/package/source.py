"""Resolve local packages or a detached Git snapshot for one installation."""

from contextlib import contextmanager, nullcontext
from pathlib import Path
import errno
import hashlib
import os
import re
import subprocess
import tempfile
import time
from urllib.parse import urlsplit


GIT_PREFIXES = ("https://", "http://", "ssh://", "git://", "file://", "git@")


def relative(value: str) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Invalid relative path: {value!r}")
    path = Path(value.replace("\\", "/"))
    if path.anchor or ".." in path.parts or any(
            part.rstrip(" .").lower() in {".git", ".package", ".platform"}
            or part.endswith((" ", ".")) or ":" in part for part in path.parts):
        raise ValueError(f"Invalid relative path: {value}")
    return path


def checked(root: Path, path: Path) -> Path:
    if not path.is_relative_to(root) or path.resolve() != path or path.is_symlink():
        raise ValueError(f"Redirected package path: {path}")
    return path


def _git(cwd, *args, network=False, env=None):
    for attempt in range(3):
        try:
            result = subprocess.run(
                ["git", *args], cwd=cwd, capture_output=True, encoding="utf-8",
                errors="replace", timeout=120, env=env,
            )
        except subprocess.TimeoutExpired as exc:
            if network and attempt < 2:
                continue
            raise ValueError(f"Git {args[0]} timed out") from exc
        if not result.returncode:
            return result.stdout.strip()
        if not network or not re.search(
                "timed out|connection|resolve host|early EOF|HTTP (429|5..)|error: 5..",
                result.stderr, re.I):
            break
    raise ValueError(f"Git {args[0]} failed: {result.stderr.strip()}")


@contextmanager
def _cache_writer(repo: Path):
    """Serialize bare repo initialization and shallow fetches across processes."""
    # Keep the file in place: waiters must always lock the same inode.
    with repo.with_suffix(".lock").open("a+b") as stream:
        deadline = time.monotonic() + 360
        while True:
            try:
                if os.name == "nt":
                    import msvcrt
                    stream.seek(0)
                    msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError as exc:
                if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                    raise
                if time.monotonic() >= deadline:
                    raise ValueError(f"Timed out waiting for Git cache: {repo}") from exc
                time.sleep(0.1)
        yield


def _checkout(directory, url, ref, cache, console):
    if ref is not None and (not ref or ref.startswith("-") or ".." in ref):
        raise ValueError(f"Invalid Git ref: {ref}")
    if console:
        console.write(f"Resolving {url} ({ref or 'HEAD'})")
    repo = (cache / hashlib.sha256(url.encode()).hexdigest() if cache else directory / "objects")
    repo.mkdir(parents=True, exist_ok=True)
    tag = None
    if ref and re.fullmatch(r"[0-9a-fA-F]{40}|[0-9a-fA-F]{64}", ref):
        commit = ref.lower()
    else:
        if ref:
            _git(directory, "check-ref-format", f"refs/tags/{ref}")
        keys = [f"refs/tags/{ref}^{{}}", f"refs/tags/{ref}", f"refs/heads/{ref}"] if ref else ["HEAD"]
        lines = _git(directory, "ls-remote", "--", url, *keys, network=True)
        refs = dict(line.split("\t")[::-1] for line in lines.splitlines())
        key = next((key for key in keys if key in refs), None)
        if not key:
            raise ValueError(f"Git ref not found: {ref or 'HEAD'}")
        tag = ref if key.startswith("refs/tags/") else None
        commit = refs[key]
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", commit):
        raise ValueError("Invalid Git object ID")
    with _cache_writer(repo) if cache else nullcontext():
        if not (repo / "HEAD").exists():
            fmt = "sha256" if len(commit) == 64 else "sha1"
            _git(repo, "init", "--bare", "--quiet", f"--object-format={fmt}")
        try:
            _git(repo, "cat-file", "-e", commit + "^{commit}")
        except ValueError:
            if console:
                console.write(f"Downloading {commit[:12]} ...")
            _git(repo, "fetch", "--quiet", "--depth=1", "--no-tags", "--no-write-fetch-head",
                 "--", url, f"{commit}:refs/mrx/{commit}", network=True)
    tree = directory / "tree"
    tree.mkdir()
    _git(repo, f"--work-tree={tree}", "read-tree", "--reset", "-u", commit,
         env={**os.environ, "GIT_INDEX_FILE": str(directory / "index")})
    if console:
        console.write(f"Checked out {commit[:12]}")
    return commit, tag


@contextmanager
def package_source(cwd: Path, source: str, ref: str | None, subdir: str, cache=None, console=None):
    """Keep the checkout alive until all planned files have been copied."""
    subpath = relative(subdir)
    remote = source.startswith(GIT_PREFIXES)
    if remote:
        if source.startswith(("https://", "http://")) and urlsplit(source).username is not None:
            raise ValueError("Use a Git credential helper instead of credentials in the URL")
    else:
        path = (cwd / source).resolve()
        if path.is_file() and path.name in ("package.toml", "install.toml"):
            if ref is None and subpath == Path("."):
                yield path, {"source": str(path), "path": "."}
                return
            path = path.parent
        if not path.is_dir():
            raise ValueError(f"Package source not found: {source}")
        source = str(path)
        if ref is None:
            yield checked(path, path / subpath), {"source": source, "path": subpath.as_posix()}
            return

    with tempfile.TemporaryDirectory(prefix="mrx-package-") as tmp:
        root = Path(tmp).resolve()
        commit, tag = _checkout(root, source, ref, cache, console)
        root /= "tree"
        yield checked(root, root / subpath), {
            "source": source, "ref": ref, "tag": tag, "commit": commit, "path": subpath.as_posix(),
        }
