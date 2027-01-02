"""Private, clone-local history. The journal is separate from human-edited notes."""

from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import tempfile


class WorkflowError(ValueError):
    """Only static, non-sensitive diagnostics may reach the terminal."""


def require(ok, message="Invalid or incomplete workflow input"):
    if not ok:
        raise WorkflowError(message)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "Duplicate JSON field")
    return result


def reject_number(_):
    raise WorkflowError("Expected an integer")


def parse(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique,
                      parse_constant=reject_number, parse_float=reject_number)


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def digest(value):
    return hashlib.sha256(encode(value)).hexdigest()


def identity(repository, user):
    parts = repository.split("/")
    require(len(parts) >= 3 and all(
        re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*", part) and not part.endswith(".")
        for part in (*parts, user)
    ), "Use host/owner/project and a maintainer login")
    return {"repository": repository, "user": user}


def git(*args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.check_output(["git", *args], env=env, stderr=subprocess.DEVNULL
                                   ).decode("utf-8").removesuffix("\n")


def regular(path, directory=False, private=True):
    info = path.lstat()
    # A reader racing os.replace can briefly observe the unlinked old inode.
    if not directory and info.st_nlink == 0 and stat.S_ISREG(info.st_mode):
        info = path.lstat()
    require(not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
            "Refusing a redirected workflow path")
    require(stat.S_ISDIR(info.st_mode) if directory
            else stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
            "Expected an ordinary private path")
    if private and os.name == "posix":
        require(info.st_uid == os.geteuid() and not info.st_mode & 0o077,
                "Check ownership and private directory/file permissions")


def available(path, **options):
    try:
        regular(path, **options)
        return True
    except FileNotFoundError:
        return False


def location():
    common = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir"))
    top = Path(git("rev-parse", "--show-toplevel"))
    fields = git("worktree", "list", "--porcelain", "-z").split("\0")
    registered = {Path(f.removeprefix("worktree ")) for f in fields if f.startswith("worktree ")}
    require(common.is_absolute() and common.name == ".git"
            and top in registered and common.parent in registered,
            "Run in a trusted personal checkout or its registered linked worktree")
    regular(common, directory=True, private=False)
    return common / "review-flow"


@contextmanager
def exclusive(root):
    lock = root / "writer.lock"
    if not available(lock):
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
    regular(lock)
    with lock.open("r+b") as stream:
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise WorkflowError("Writer busy. Read current state before retrying") from exc
        # Closing the descriptor releases the lock, including after process exit.
        yield


def pack(document):
    return encode({"document": document, "checksum": digest(document)}) + b"\n"


def unpack(raw, scope):
    wrapper = parse(raw)
    require(isinstance(wrapper, dict) and set(wrapper) == {"document", "checksum"},
            "Not a workflow backup")
    doc = wrapper["document"]
    require(digest(doc) == wrapper["checksum"], "Journal checksum mismatch")
    require(isinstance(doc, dict) and set(doc) == {"version", "scope", "instance", "history"}
            and type(doc["version"]) is int and doc["version"] in (1, 2),
            "Unsupported journal version. Use a compatible installation")
    require(doc["scope"] == scope, "Wrong repository or maintainer")
    require(isinstance(doc["instance"], str) and re.fullmatch("[0-9a-f]{32}", doc["instance"])
            and isinstance(doc["history"], list))
    return doc


class Journal:
    def __init__(self, scope):
        self.scope = scope
        self.root = location()
        self.path = self.root / "journal.json"

    def read(self):
        require(available(self.root, directory=True) and available(self.path),
                "Missing journal. Confirm scope and initialize or recover first")
        return unpack(self.path.read_bytes(), self.scope)

    def init(self):
        if not available(self.root, directory=True):
            self.root.mkdir(mode=0o700)
        regular(self.root, directory=True)
        doc = {"version": 1, "scope": self.scope, "instance": secrets.token_hex(16), "history": []}
        self.publish(None, doc)
        return doc

    def publish(self, prior, updated):
        regular(self.root, directory=True)
        raw = pack(updated)
        unpack(raw, self.scope)
        if prior is not None:
            require(updated["instance"] == prior["instance"]
                    and updated["history"][:len(prior["history"])] == prior["history"],
                    "Recovery must preserve the current history and instance")
        with exclusive(self.root):
            if prior is None:
                require(not available(self.path), "Already initialized")
                require({p.name for p in self.root.iterdir()} <= {"writer.lock"},
                        "Incomplete store. Preserve remnants before recovery")
            else:
                require(self.read() == prior, "Stale version. Refresh and reconcile")
            fd, name = tempfile.mkstemp(prefix=".pending-", dir=self.root)
            try:
                with os.fdopen(fd, "wb") as stream:
                    stream.write(raw)
                    stream.flush()
                    os.fsync(stream.fileno())
                if prior is None:
                    require(not available(self.path), "Concurrent initialization")
                else:
                    require(self.read() == prior, "Journal changed during save")
                os.replace(name, self.path)
                if os.name == "posix":
                    directory = os.open(self.root, os.O_RDONLY)
                    try:
                        os.fsync(directory)
                    finally:
                        os.close(directory)
            finally:
                Path(name).unlink(missing_ok=True)
