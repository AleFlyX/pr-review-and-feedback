"""Compare official Markdown templates with the last installed copy and local edits."""

from contextlib import contextmanager
import ctypes
import difflib
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
from typing import NamedTuple


ASSETS = Path(__file__).resolve().parents[1] / "assets" / "templates"
NAMES = (
    "README.md", "pr.md", "findings.md", "review-round.md", "issue.md",
    "decision-index.md", "adr.md", "topic.md", "report.md",
)
MANIFEST = ".review-templates.json"


def _directory(folder):
    # Reject redirects even in ancestors (including a dangling link).
    if ".." in folder.parts or any(p.is_symlink() for p in (folder, *folder.parents)):
        raise ValueError(f"Unexpected template directory: {folder}")
    if folder.exists() and not folder.is_dir():
        raise ValueError(f"Expected a directory: {folder}")


def _read(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError(f"Expected an unlinked regular file: {path}")
    return path.read_bytes()


def defaults():
    _directory(ASSETS)
    result = {}
    for name in NAMES:
        data = _read(ASSETS / name)
        if not data or not data.decode("utf-8").strip():
            raise ValueError(f"Missing or empty packaged template: {name}")
        result[name] = data
    return result


def _entry(data):
    return {"sha256": hashlib.sha256(data).hexdigest(), "text": data.decode("utf-8")}


def _baseline(raw):
    if raw is None:
        return {}
    try:
        manifest = json.loads(raw)
        if manifest["version"] != 1 or not isinstance(manifest["templates"], dict):
            raise ValueError()
        result = {}
        for name, entry in manifest["templates"].items():
            data = entry["text"].encode("utf-8")
            if Path(name).name != name or not name.endswith(".md") or _entry(data) != entry:
                raise ValueError()
            result[name] = data
        return result
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        raise ValueError(f"Invalid template baseline: {MANIFEST}") from exc


def _diff(name, old, new, source):
    # Keep the distinction between a final newline and no newline.
    lines = difflib.unified_diff(
        old.decode("utf-8", errors="replace").splitlines(True),
        new.decode("utf-8").splitlines(True),
        fromfile=f"{source}/{name}", tofile=f"official/{name}",
    )
    return "".join(line if line.endswith("\n") else line + "\n\\ No newline at end of file\n"
                   for line in lines)


def _compare(name, local, old, new, builtin):
    diff = ""
    if local is None:
        status = "builtin" if builtin else "missing"
        if not builtin:
            diff = _diff(name, b"", new, "missing")
    elif local == new:
        status = "current"
    elif old is None:
        status = "unknown"
        diff = _diff(name, local, new, "local")
    elif local == old:
        status = "update"
        diff = _diff(name, old, new, "previous")
    elif old == new:
        status = "custom"
        diff = _diff(name, local, new, "local")
    else:
        status = "conflict"
        diff = _diff(name, old, new, "previous") + _diff(name, local, new, "local")
    return dict(name=name, status=status, diff=diff, applied=False)


@contextmanager
def _locked(folder):
    """Process-owned lock. A killed writer must never leave a live lock behind."""
    if os.path.lexists(folder / ".review-templates.lock"):
        raise ValueError("Legacy lock directory found. Check for an older writer before recovery.")
    if os.name == "nt":
        import msvcrt
        lock = folder / ".review-templates.lck"
        _read(lock)
        with lock.open("a+b") as handle:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            yield
    else:
        import fcntl
        fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield
        finally:
            os.close(fd)


def require_atomic_install():
    """Reject unsupported hosts before creating a partial full workspace."""
    if os.name == "nt":
        return
    libc = ctypes.CDLL(None, use_errno=True)
    if sys.platform.startswith("linux") and hasattr(libc, "renameat2"):
        return libc.renameat2
    if sys.platform == "darwin" and hasattr(libc, "renamex_np"):
        return libc.renamex_np
    raise ValueError("No safe atomic template rename available. Apply the preview manually.")


def _install(staged, target, replace):
    """Install exclusively, or atomically exchange while retaining the displaced file."""
    if os.name == "nt":
        if not replace:
            staged.rename(target)  # Windows refuses an existing destination.
            return
        backup = staged.with_suffix(".previous")
        api = ctypes.WinDLL("kernel32", use_last_error=True)
        if not api.ReplaceFileW(str(target), str(staged), str(backup), 0, None, None):
            raise ctypes.WinError(ctypes.get_last_error())
        backup.rename(staged)
        return
    rename = require_atomic_install()
    old, new = os.fsencode(staged), os.fsencode(target)
    if sys.platform.startswith("linux"):
        # AT_FDCWD, RENAME_EXCHANGE / RENAME_NOREPLACE
        result = rename(-100, old, -100, new, 2 if replace else 1)
    else:
        # RENAME_SWAP / RENAME_EXCL
        result = rename(old, new, 2 if replace else 4)
    if result:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), str(target))


def _publish(path, expected, data):
    _directory(path.parent)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".review-stage-", delete=False) as out:
        staged = Path(out.name)
        try:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        except OSError:
            out.close()
            staged.unlink(missing_ok=True)
            raise
    try:
        _directory(path.parent)
        if _read(path) != expected:
            raise ValueError(f"Changed while upgrading, preview again: {path}")
        _install(staged, path, expected is not None)
    except (ValueError, OSError):
        staged.unlink(missing_ok=True)
        raise
    if expected is None:
        return
    # A save can land even after the last read. Check the exact file displaced
    # by the exchange. Never unlink a competing edit or overwrite a newer save.
    if _read(staged) != expected:
        if _read(path) == data:
            _install(staged, path, True)
            if _read(staged) == data:
                staged.unlink()
                raise ValueError(f"Concurrent edit restored. Preview again: {path}")
        raise ValueError(f"Concurrent saves. Inspect both {path} and {staged}")
    staged.unlink()


class UpgradePlan(NamedTuple):
    folder: Path
    raw: bytes | None
    local: dict
    official: dict
    rows: list
    token: str

    def apply(self, token):
        if token != self.token:
            raise ValueError("Preview changed. Review upgrade again before applying.")
        folder = self.folder
        rows = [dict(row) for row in self.rows]
        base = _baseline(self.raw)
        updated = dict(base)
        for row in rows:
            if row["status"] in ("missing", "update", "current"):
                name = row["name"]
                updated[name] = self.official[name]
        pending = [row for row in rows if row["status"] in ("missing", "update")]
        if updated == base and not pending:
            return rows
        require_atomic_install()
        _directory(folder)
        folder.mkdir(exist_ok=True, mode=0o700)
        _directory(folder)
        manifest = folder / MANIFEST
        with _locked(folder):
            if (_read(manifest) != self.raw
                    or any(_read(folder / k) != v for k, v in self.local.items())):
                raise ValueError("Template inputs changed during upgrade, preview again")
            for row in pending:
                name = row["name"]
                _publish(folder / name, self.local[name], self.official[name])
                row["applied"] = True
            if any(_read(folder / name) != value for name, value in updated.items()
                   if name in self.local and updated.get(name) != base.get(name)):
                raise ValueError("Template changed before recording its baseline. Preview again.")
            data = {"version": 1, "templates": {k: _entry(v) for k, v in updated.items()}}
            payload = json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
            if payload.encode("utf-8") != self.raw:
                _publish(manifest, self.raw, payload.encode("utf-8"))
        return rows


def plan_upgrade(folder, *, only=None, light=False, identity=None):
    """Bind the exact supplied defaults and local data to this selection and destination."""
    folder = Path(folder).absolute()
    _directory(folder)
    official = dict(defaults())
    selected = list(official) if only is None else list(dict.fromkeys(only))
    if not selected or not set(selected) <= official.keys():
        raise ValueError("Select one or more official template filenames")
    raw = _read(folder / MANIFEST)
    base = _baseline(raw)
    local = {name: _read(folder / name) for name in official}
    rows = [
        _compare(name, local[name], base.get(name), official[name], light and only is None)
        for name in selected
    ]
    if only is None:
        for path in sorted(folder.glob("*.md")):
            if path.name not in official:
                rows.append(dict(name=path.name, status="removed" if path.name in base else "private",
                                 diff="", applied=False))
    stamp = hashlib.sha256(json.dumps([str(folder), identity, only, rows], sort_keys=True).encode())
    for value in (raw, *local.values(), *official.values()):
        stamp.update(b"-" if value is None else b"+" + hashlib.sha256(value).digest())
    return UpgradePlan(folder, raw, local, official, rows, stamp.hexdigest())


def upgrade(folder, *, apply=False, only=None, light=False):
    plan = plan_upgrade(folder, only=only, light=light)
    return plan.apply(plan.token) if apply else plan.rows
