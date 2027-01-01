"""Read selected local session logs and emit only counts and allowlisted signals."""

import argparse
import json
import posixpath
import re
import shlex
import sys
from collections import Counter
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from pathlib import Path, PurePosixPath

SKILL = "pr-review-and-feedback"
ROOT = Path(__file__).resolve().parents[1] / "skills" / SKILL


class Skill:
    """Compile identifiers from a trusted package, never from paths in session data."""

    def __init__(self, root, *, validate=False):
        self.names = (root.name,)
        if root.name == SKILL:
            self.names += ("oss-contribution-collaboration",)
        names = "(?:" + "|".join(map(re.escape, self.names)) + ")"
        main = (root / "SKILL.md").read_text(encoding="utf-8")
        self.body = main[main.index("\n# ") + 1 :].rstrip()
        self.title = self.body.splitlines()[0]
        self.alternate_body = None
        heading = r"(?P<title>^# [^\r\n<]+)"
        self.headings = {}
        self.reference_bytes = {}
        for p in (root / "references").glob("*.md"):
            self.headings[p.stem] = p.read_text(encoding="utf-8").partition("\n")[0]
            self.reference_bytes[p.stem] = p.stat().st_size
        if validate:
            linked = set(re.findall(r"\]\(references/([^/#)]+)\.md(?:#[^)]*)?\)", main))
            if linked - self.headings.keys():
                raise ValueError("Missing linked reference guide")
            if not all(title.strip() for title in self.headings.values()):
                raise ValueError("Expected a title for each reference guide")
        self.headings = {k: v for k, v in self.headings.items() if v.strip()}
        self.injection = re.compile(
            r"^\s*<skill>\s*<name>(" + names + r")</name>\s*(?:<path>[^<]*</path>\s*)?"
            r"---\s+name:\s*\1\s+.*?" + heading + r".*?</skill>\s*$",
            re.MULTILINE | re.DOTALL,
        )
        self.explicit = re.compile(
            r"\$"
            + names
            + r"(?![\w-])|(?:^|\s|<command-name>)/"
            + names
            + r"(?=\s|</command-name>|$)"
        )
        self.dsh_body = re.compile(
            r'^<skill_content name="('
            + names
            + r')">.*?'
            + heading
            + r".*?</skill_content>\s*$",
            re.MULTILINE | re.DOTALL,
        )
        self.claude_body = re.compile(
            r"^Base directory for this skill: [^\n]*[/\\]("
            + names
            + r")[/\\]?\s*\n"
            + heading,
            re.MULTILINE,
        )
        # Do not borrow the heading from another package in a batched output.
        self.file_body = re.compile(
            r"(?m)^name:[ \t]*("
            + names
            + r")[ \t]*\r?\n(?:(?!name:|# ).*\n)*"
            + heading
        )


def catalog(skills_dir, *, validate=True):
    """Read one version of the available packages and guide headings."""
    skills = {
        path.parent.name: Skill(path.parent, validate=validate)
        for path in sorted(Path(skills_dir).glob("*/SKILL.md"))
    }
    if not skills:
        raise ValueError("Expected a skills directory with package manifests")
    return skills


def package_index(skills):
    return {name: spec for spec in skills.values() for name in spec.names}


SKILLS = catalog(ROOT.parent, validate=False)
PACKAGES = package_index(SKILLS)
HEADINGS = SKILLS[SKILL].headings

# Recognize only flat, literal exec_command arguments. Skip quoted code and
# comments so examples in a wrapper do not look like tool invocations.
JS_STRING = r"""(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\x60(?:\\.|[^\x60\\])*\x60)"""
WRAPPED = re.compile(
    r"//[^\n]*|/\*.*?\*/|"
    + JS_STRING
    + r"|\btools\.exec_command\s*\(\s*\{(?P<fields>(?:"
    + JS_STRING
    + r"""|[^{}"'\x60])*)\}\s*\)""",
    re.DOTALL,
)
FIELD = re.compile(
    r"""(["']?)(\w+)\1\s*:\s*("""
    + JS_STRING
    + r"""|\d+|true|false|null)\s*(?:,\s*|$)""",
    re.DOTALL,
)


def wrapped_commands(source):
    for call in WRAPPED.finditer(source):
        fields = (call["fields"] or "").strip()
        if not fields:
            continue
        args = {}
        pos = 0
        while pos < len(fields):
            pair = FIELD.match(fields, pos)
            if not pair or pair[2] in args:
                break
            # In a quoted JS string, shell parameter expansion in a later
            # command does not invalidate an earlier literal read.
            if pair[3].startswith("`") and "${" in pair[3]:
                break
            key, value = pair[2], pair[3]
            if key in {"cmd", "workdir"}:
                if value[0] not in "\"'\x60":
                    break
                value = re.sub(
                    r"""\\([nt"'\x60\\])""",
                    lambda m: {"n": "\n", "t": "\t"}.get(m[1], m[1]),
                    value[1:-1],
                )
            args[key] = value
            pos = pair.end()
        else:
            if "cmd" in args:
                yield args["cmd"], args.get("workdir", "")


def mapping(raw):
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (ValueError, RecursionError):
            return {}
    return raw if isinstance(raw, dict) else {}


def content(raw):
    if isinstance(raw, list):
        return "\n".join(content(item) for item in raw)
    if isinstance(raw, dict):
        return content(raw.get("text"))
    return raw if isinstance(raw, str) else ""


# Split compound commands outside quoted text and comments. Do not inspect
# later lines once a here document makes the command boundary ambiguous.
SHELL_PART = re.compile(
    JS_STRING + r"|\\.|(?<!\S)#[^\n]*|(?P<end><<|\n|&&|;|\|\|)|(?P<pipe>\|)", re.DOTALL
)


def command_parts(command, *, pipelines=False):
    start = 0
    for marker in SHELL_PART.finditer(command):
        if marker["end"] == "<<":
            return
        if marker["end"] or (pipelines and marker["pipe"]):
            yield command[start : marker.start()]
            start = marker.end()
    yield command[start:]


def log_path(folder, path):
    """Normalize transcript paths lexically, independent of the audit host."""
    folder, path = folder.replace("\\", "/"), path.replace("\\", "/")
    if re.match(r"^[a-zA-Z]:/", path):
        folder = ""
    joined = posixpath.normpath(posixpath.join(folder, path))
    return joined.lower() if re.match(r"^(?:[a-zA-Z]:/|//)", joined) else joined


def file_targets(folder, path, packages=PACKAGES):
    if not path:
        return
    normalized = log_path(folder, path)
    file = PurePosixPath(normalized)
    main = "skill.md" if re.match(r"^(?:[a-z]:/|//)", normalized) else "SKILL.md"
    if file.name == main and file.parent.name in packages:
        yield packages[file.parent.name].names[0], "main"
    elif file.parent.name == "references" and file.suffix == ".md":
        spec = packages.get(file.parent.parent.name)
        if spec and file.stem in spec.headings:
            yield spec.names[0], file.stem


def loop_reads(parts, index, folder, packages):
    """Recognize a literal list of guides, an optional label and one file reader."""
    header = re.fullmatch(
        r"for\s+([A-Za-z_]\w*)\s+in((?:\s+[a-z0-9-]+\.md)+)", parts[index]
    )
    if not header or index + 2 >= len(parts):
        return
    body = parts[index + 1]
    if not body.startswith("do "):
        return
    body = body[3:].strip()
    end = index + 2
    if re.fullmatch(r"printf\s+'[^']*'\s+\"\$\w+\"", body):
        body = parts[end]
        end += 1
    if end >= len(parts) or parts[end] != "done":
        return
    reader = re.fullmatch(
        r"(?:cat|sed\s+-n\s+'[0-9,]+p')\s+\"([^\"$`\\]*/)?\$(\w+)\"",
        body,
    )
    if reader and reader[2] == header[1]:
        for filename in header[2].split():
            yield from file_targets(folder, (reader[1] or "") + filename, packages)


def targets(command, workdir="", packages=PACKAGES):
    """Recognize direct file reads, never execute or expand session commands."""
    folder = workdir
    parts = [part.strip() for part in command_parts(command) if part.strip()]
    for index, part in enumerate(parts):
        if part.startswith("for "):
            yield from loop_reads(parts, index, folder, packages)
            continue
        # Preserve Windows separators before shlex can treat them as escapes.
        if re.match(r"(?i)^\s*(get-content|set-location)\s", part) or re.search(
            r"[A-Za-z]:\\|\\\\", part
        ):
            part = part.replace("\\", "/")
        try:
            words = shlex.split(part, comments=True)
        except ValueError:
            continue
        if not words:
            continue
        reader = words[0].lower()
        if reader in {"cd", "set-location"}:
            # Follow literal directory changes lexically. Never resolve a logged path on disk.
            if len(words) == 3 and words[1].lower() in {"-path", "-literalpath"}:
                del words[1]
            if (
                len(words) == 2
                and not words[1].startswith("-")
                and "${" not in words[1]
                and not (reader == "set-location" and "$" in words[1])
            ):
                folder = log_path(folder, words[1])
            else:
                folder = ""
            continue
        if reader not in {"cat", "nl", "head", "tail", "sed", "bat", "get-content"}:
            continue
        for word in words[1:]:
            if word in {"|", ">", ">>", "<", "<<"}:
                break
            if "${" in word or (reader == "get-content" and "$" in word):
                continue
            for path in expand_paths(word):
                yield from file_targets(folder, path, packages)


def expand_paths(word):
    match = re.fullmatch(r"((?:.*/)?)\{([a-z,-]+)\}(\.md)", word)
    if match:
        for name in match[2].split(","):
            yield match[1] + name + match[3]
    else:
        yield word


def edit_signal(name, raw):
    """Flag edit-tool envelopes for manual checks, even on rejected calls."""
    if name in {"apply_patch", "write", "edit", "multiedit", "write_file", "edit_file"}:
        return True
    if name == "exec":
        source = content(raw)
        if re.search(
            r"(?m)^[ \t]*(?:text\(\s*)?(?:await\s+)?tools\.apply_patch\s*\(", source
        ):
            return True
        return any(
            re.match(r"^\s*apply_patch\b", cmd) for cmd, _ in wrapped_commands(source)
        )
    if name in {"bash", "exec_command", "shell", "shell_command"}:
        args = mapping(raw)
        return bool(
            re.match(
                r"^\s*apply_patch\b", content(args.get("cmd") or args.get("command"))
            )
        )
    return False


def shell_commands(name, raw):
    if name == "exec":
        yield from wrapped_commands(content(raw))
        return
    args = mapping(raw)
    if name in {"bash", "exec_command", "shell", "shell_command", "powershell", "pwsh"}:
        command = args.get("cmd") or args.get("command")
        if isinstance(command, list) and len(command) >= 3:
            if content(command[1]).lower() in ("-c", "-lc", "-command"):
                command = command[2]
            elif content(command[-2]).lower() in ("-c", "-command"):
                command = command[-1]
        yield content(command), content(args.get("workdir"))


def workspace_operations(command):
    """Return only action categories. A disposable directory can be legitimate."""
    for part in command_parts(command, pipelines=True):
        try:
            words = shlex.split(part, comments=True)
        except ValueError:
            continue
        if words[:1] in (["do"], ["then"]):
            words = words[1:]
        if len(words) < 2:
            continue
        if words[0] == "git":
            args = words[1:]
            if args[0] == "-C":
                args = args[2:]
            if args and args[0] in {
                "switch",
                "checkout",
                "restore",
                "reset",
                "merge",
                "rebase",
            }:
                yield "git_update"
        elif words[0] == "tar" and (
            words[1] in {"--extract", "--get"}
            or re.fullmatch(r"-?[a-zA-Z]*x[a-zA-Z]*", words[1])
        ):
            yield "extract"


def request_targets(name, raw, packages=PACKAGES):
    args = mapping(raw)
    if name == "skill" and isinstance(args.get("name"), str):
        spec = packages.get(args["name"])
        return {(spec.names[0], "skill")} if spec else set()
    workdir = content(args.get("workdir"))
    if name in {"read", "read_file"}:
        path = content(args.get("file_path") or args.get("path"))
        return set(file_targets(workdir, path, packages))
    return {
        target
        for command, folder in shell_commands(name, raw)
        for target in targets(command, folder, packages)
    }


def requested(name, raw, skill=SKILL):
    return {
        target for package, target in request_targets(name, raw) if package == skill
    }


def result_text(raw):
    """Unwrap common text, JSON and batched exec_command responses."""
    parts = []
    failed = False

    def visit(value, depth=0):
        nonlocal failed
        if depth > 10:
            return
        if isinstance(value, list):
            for item in value:
                visit(item, depth + 1)
        elif isinstance(value, dict):
            meta = mapping(value.get("metadata"))
            failed |= value.get("exit_code", meta.get("exit_code")) not in (None, 0)
            failed |= value.get("status") == "rejected" or value.get("isError") is True
            for key in ("output", "text", "value", "result"):
                if key in value:
                    visit(value[key], depth + 1)
                    break
        elif isinstance(value, str):
            if value.lstrip().startswith(("{", "[", '"')):
                try:
                    embedded = json.loads(value)
                except (ValueError, RecursionError):
                    pass
                else:
                    visit(embedded, depth + 1)
                    return
            parts.append(value)

    visit(raw)
    text = "\n".join(parts).replace("\r\n", "\n")
    if re.search(r"(?m)^Process exited with code (?!0\b)\d+", text):
        failed = True
    return re.sub(r"(?m)^[ \t]*\d+(?:→|:?[ \t]+)", "", text), failed


@dataclass
class Turn:
    number: int
    line: int
    complete: bool = False
    explicit: bool = False
    prior_body: bool = False
    first_body_line: int | None = None
    calls: int = 0
    edit_signals: int = 0
    workspace_signals: Counter = field(default_factory=Counter)
    attempted: int = 0
    failed: int = 0
    unconfirmed: int = 0
    title_mismatches: int = 0
    body_match: str | None = None
    alternate_seen: bool = False
    signals: Counter = field(default_factory=Counter)
    references: Counter = field(default_factory=Counter)

    @property
    def observed(self):
        return bool(self.signals)

    def body(self, spec, text, matches, signal):
        # Count each target once, but retain conflicts even alongside a full read.
        confirmed = conflict = False
        for match in matches:
            start = match.start("title")
            if match[1] != spec.names[0]:
                self.body_match = self.body_match or "legacy"
            elif match["title"].rstrip() != spec.title:
                conflict = True
                continue
            elif (
                spec.alternate_body
                and text.startswith(spec.alternate_body, start)
                and (len(spec.alternate_body) > len(spec.body) or not text.startswith(spec.body, start))
            ):
                self.alternate_seen = True
                continue
            elif text.startswith(spec.body, start):
                self.body_match = "current"
            elif self.body_match != "current":
                self.body_match = "title"
            confirmed = True
        if confirmed:
            self.signals[signal] += 1
        self.title_mismatches += int(conflict)
        self.unconfirmed += int(conflict or not confirmed)

    def message(self, spec, text, *, dsh_source=None):
        if dsh_source is None:
            injected = spec.injection.fullmatch(text)
        else:
            # Older DSH transcripts omit source metadata. Prefer it when available.
            if dsh_source.get("kind") == "skill-catalog":
                return
            injected = (
                dsh_source.get("kind") in (None, "skill-invocation")
                and dsh_source.get("name") in (None, *spec.names)
                and spec.dsh_body.fullmatch(text)
            )
        if injected:
            self.body(spec, text, (injected,), "injected")
        elif not text.lstrip().startswith(
            (
                "<environment_context>",
                "<skills_instructions>",
                "<skill>",
                "<skill_content ",
            )
        ):
            self.explicit |= bool(spec.explicit.search(text))

    def result(self, spec, name, text, failed, headings):
        if failed:
            self.failed += 1
        elif name == "skill":
            self.body(spec, text, spec.dsh_body.finditer(text), "skill_tool")
        elif name == "main":
            self.body(spec, text, spec.file_body.finditer(text), "file_read")
        elif name in spec.headings and spec.headings[name] in headings:
            self.references[name] += 1
        else:
            self.unconfirmed += 1

    def public(self):
        report = asdict(self)
        report.update(
            signals=dict(self.signals),
            references=dict(self.references),
            workspace_signals=dict(self.workspace_signals),
        )
        return report


@dataclass
class Session:
    kind: str = "unknown"
    turns: list = field(default_factory=list)
    by_skill: dict = field(default_factory=dict)
    malformed: int = 0
    skipped: bool = False


def claude_events(obj):
    """Map a Claude Code message row to the same boundaries and calls as other clients."""
    msg = obj["message"]
    body = msg.get("content")
    blocks = [b for b in body if isinstance(b, dict)] if isinstance(body, list) else []
    if obj["type"] == "user":
        results = [b for b in blocks if b.get("type") == "tool_result"]
        if results:
            for block in results:
                yield {
                    "type": "response_item",
                    "payload": {
                        "type": "function_call_output",
                        "call_id": block.get("tool_use_id"),
                        "output": block.get("content"),
                        "error": block.get("is_error"),
                    },
                }
        elif obj.get("isMeta"):
            yield {"type": "claude_skill_body", "payload": {"content": body}}
        elif not obj.get("isCompactSummary"):
            yield {"type": "event_msg", "payload": {"type": "task_started"}}
            yield {
                "type": "response_item",
                "payload": {"type": "message", "role": "user", "content": body},
            }
        return
    for block in blocks:
        if block.get("type") != "tool_use":
            continue
        tool = content(block.get("name")).lower()
        args = mapping(block.get("input"))
        if tool == "skill":
            args = {"name": args.get("skill")}
        yield {
            "type": "response_item",
            "payload": {
                "type": "function_call",
                "call_id": block.get("id"),
                "name": tool,
                "arguments": args,
            },
        }
    if msg.get("stop_reason") == "end_turn" and not obj.get("isApiErrorMessage"):
        yield {"type": "event_msg", "payload": {"type": "task_complete"}}


def session_records(lines, session, cwd):
    """Preserve original line numbers even when one message carries several calls."""
    for number, line in enumerate(lines, 1):
        try:
            obj = json.loads(line)
        except (ValueError, RecursionError, UnicodeError):
            session.malformed += 1
            continue
        if not isinstance(obj, dict):
            session.malformed += 1
            continue
        kind = obj.get("type")
        if (
            kind in ("user", "assistant")
            and obj.get("sessionId")
            and isinstance(obj.get("message"), dict)
            and obj["message"].get("role") == kind
            and session.kind in ("unknown", "claude")
        ):
            if obj.get("isSidechain"):
                continue
            if session.kind == "unknown":
                session.kind = "claude"
                if cwd is not None and obj.get("cwd") != cwd:
                    session.skipped = True
                    return
            for event in claude_events(obj):
                yield number, event
        else:
            yield number, obj


def parse(lines, cwd=None, skill=SKILL, *, skills=SKILLS):
    # One pass keeps batched reads and call IDs together across co-installed skills.
    if skill not in skills:
        raise ValueError("Missing target package in catalog")
    packages = package_index(skills)
    session = Session(by_skill={key: [] for key in skills})
    session.turns = session.by_skill[skill]
    pending = {}
    current = {}
    seen = set()
    for number, obj in session_records(lines, session, cwd):
        kind = obj.get("type")
        d = mapping(obj.get("payload") if "payload" in obj else obj.get("data"))
        if kind in ("session_meta", "session"):
            session.kind = "codex" if kind == "session_meta" else "dsh"
            location = d.get("cwd") if kind == "session_meta" else obj.get("cwd")
            if cwd is not None and location != cwd:
                session.skipped = True
                return session
            continue
        event = d.get("type") if kind == "event_msg" else None
        item = d.get("type") if kind == "response_item" else None
        if kind == "turn/start" or event == "task_started":
            for package, turns in session.by_skill.items():
                current[package] = Turn(
                    len(turns) + 1, number, prior_body=package in seen
                )
                turns.append(current[package])
            continue
        if kind == "turn/end" or event == "task_complete":
            reason = d.get("reason")
            if isinstance(reason, dict):
                reason = reason.get("kind")
            for turn in current.values():
                turn.complete = event == "task_complete" or reason in (
                    None,
                    "completed",
                )
            current.clear()  # Outstanding calls retain their owner in pending.
        elif (item == "message" and d.get("role") == "user") or kind in (
            "user/message",
            "claude_skill_body",
        ):
            raw = d.get("content")
            if kind == "claude_skill_body" or not isinstance(raw, list):
                raw = [raw]
            blocks = [content(block).replace("\r\n", "\n") for block in raw]
            source = mapping(d.get("source")) if kind == "user/message" else None
            for package, turn in current.items():
                spec = skills[package]
                if kind == "claude_skill_body":
                    text = blocks[0]
                    match = spec.claude_body.match(text)
                    if match:
                        turn.body(spec, text, (match,), "injected")
                else:
                    for text in blocks:
                        turn.message(spec, text, dsh_source=source)
                if turn.observed and turn.first_body_line is None:
                    turn.first_body_line = number
                    seen.add(package)
        elif item in ("function_call", "custom_tool_call") or kind == "tool/call":
            key = d.get("call_id") or d.get("callId")
            if isinstance(key, str):
                for previous, _, _ in pending.pop(key, []):
                    previous.unconfirmed += 1
            if not current:
                continue
            tool = content(d.get("name"))
            arguments = d.get("arguments", d.get("input"))
            edit = edit_signal(tool, arguments)
            operations = {
                action
                for command, _ in shell_commands(tool, arguments)
                for action in workspace_operations(command)
            }
            for turn in current.values():
                turn.calls += 1
                turn.edit_signals += int(edit)
                turn.workspace_signals.update(operations)
            targets = request_targets(tool, arguments, packages)
            for package, name in targets:
                owner = current[package]
                owner.attempted += 1
                if isinstance(key, str):
                    pending.setdefault(key, []).append((owner, package, name))
                else:
                    owner.unconfirmed += 1
        elif (
            item in ("function_call_output", "custom_tool_call_output")
            or kind == "tool/result"
        ):
            msg = mapping(d.get("message"))
            key = d.get("call_id") or msg.get("toolCallId")
            if isinstance(key, str) and key in pending:
                reads = pending.pop(key)
                text, failed = result_text(d.get("output", msg.get("content")))
                failed |= bool(d.get("error") or msg.get("isError"))
                # A single heading in a combined output cannot confirm two reads.
                needed = Counter(
                    skills[package].headings[name]
                    for _, package, name in reads
                    if name in skills[package].headings
                )
                found = Counter(text.splitlines()) if needed else {}
                matched = {h for h in needed if found[h] >= needed[h]}
                for owner, package, name in reads:
                    owner.result(skills[package], name, text, failed, matched)
                    if owner.observed and owner.first_body_line is None:
                        owner.first_body_line = number
                        seen.add(package)
    for reads in pending.values():
        for owner, _, _ in reads:
            owner.unconfirmed += 1
    if cwd is not None and session.kind == "unknown":
        session.skipped = True
    return session


@contextmanager
def open_log(path):
    if path.suffix in (".zstd", ".zst"):
        try:
            from compression import zstd
        except ImportError:
            raise RuntimeError(
                "Use Python 3.14 with zstd support for compressed logs"
            ) from None
        try:
            with zstd.open(path, "rb") as file:
                yield file
        except zstd.ZstdError:
            raise ValueError("Invalid zstd stream") from None
    else:
        with path.open("rb") as file:
            yield file


def load(path, cwd=None, skill=SKILL, *, skills=SKILLS):
    with open_log(path) as lines:
        return parse(lines, cwd, skill, skills=skills)


def paths(inputs):
    seen = set()
    for path in inputs:
        entries = sorted(path.rglob("*.jsonl*")) if path.is_dir() else [path]
        for entry in entries:
            if entry.is_symlink() or not entry.is_file():
                continue
            if (
                entry.name.endswith((".jsonl", ".jsonl.zstd", ".jsonl.zst"))
                and entry.resolve() not in seen
            ):
                seen.add(entry.resolve())
                yield entry


def audit(inputs, cwd=None, details=False, skill=SKILL):
    totals = Counter(
        files=0,
        skipped=0,
        unreadable=0,
        unsupported=0,
        malformed=0,
        turns=0,
        completed=0,
        observed=0,
        literal_mentions=0,
        calls=0,
        edit_signals=0,
        attempted=0,
        failed=0,
        unconfirmed=0,
        title_mismatches=0,
        current_body=0,
    )
    signals, references, operations = Counter(), Counter(), Counter()
    records = []
    for index, path in enumerate(paths(inputs), 1):
        totals["files"] += 1
        try:
            session = load(path, cwd, skill)
        except (EOFError, OSError, ValueError):
            totals["unreadable"] += 1
            continue
        if session.skipped:
            totals["skipped"] += 1
            continue
        totals["malformed"] += session.malformed
        if not session.turns:
            totals["unsupported"] += 1
            continue
        for turn in session.turns:
            totals.update(
                turns=1,
                completed=int(turn.complete),
                observed=int(turn.observed),
                literal_mentions=int(turn.explicit),
                calls=turn.calls,
                edit_signals=turn.edit_signals,
                attempted=turn.attempted,
                failed=turn.failed,
                unconfirmed=turn.unconfirmed,
                title_mismatches=turn.title_mismatches,
                current_body=int(turn.body_match == "current"),
            )
            operations.update(turn.workspace_signals)
            signals.update(turn.signals)
            references.update(turn.references)
            if details:
                records.append(dict(file=index, kind=session.kind, **turn.public()))
    report = {
        "skill": skill,
        "totals": dict(totals),
        "signals": dict(signals),
        "workspace_signals": dict(operations),
        "references": dict(references),
    }
    if details:
        report["turns"] = records
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "inputs", nargs="+", type=Path, help="JSONL files or directories to scan"
    )
    parser.add_argument(
        "--skill", choices=sorted(SKILLS), default=SKILL, help="package to audit"
    )
    parser.add_argument("--cwd", help="match session metadata directory exactly")
    parser.add_argument(
        "--details", action="store_true", help="include anonymous turn and line numbers"
    )
    args = parser.parse_args()
    if not all(p.exists() for p in args.inputs):
        parser.error("An input does not exist")
    try:
        report = audit(args.inputs, args.cwd, args.details, args.skill)
    except RuntimeError as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2, sort_keys=True))
    totals = report["totals"]
    return int(not totals["turns"] or totals["unreadable"] or totals["malformed"])


if __name__ == "__main__":
    sys.exit(main())
