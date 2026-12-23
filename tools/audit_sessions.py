"""Read selected local session logs and emit only counts and allowlisted signals."""

import argparse
import json
import os
import re
import shlex
import sys
from collections import Counter
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from pathlib import Path

SKILL = "pr-review-and-feedback"
# Retain historical trial evidence without installing a second skill.
SKILL_NAMES = (SKILL, "oss-contribution-collaboration")
NAME_PATTERN = "(?:" + "|".join(map(re.escape, SKILL_NAMES)) + ")"
ROOT = Path(__file__).resolve().parents[1] / "skills" / SKILL
HEADINGS = {
    p.stem: p.read_text(encoding="utf-8").splitlines()[0]
    for p in (ROOT / "references").glob("*.md")
}
INJECTION = re.compile(
    r"^\s*<skill>\s*<name>(" + NAME_PATTERN + r")</name>\s*(?:<path>[^<]*</path>\s*)?"
    r"---\s+name:\s*\1\s+.*?^# .+?</skill>\s*$",
    re.MULTILINE | re.DOTALL,
)
EXPLICIT = re.compile(r"\$" + NAME_PATTERN + r"(?![\w-])")
SLASH = re.compile(
    r"(?:^|\s|<command-name>)/" + NAME_PATTERN + r"(?=\s|</command-name>|$)"
)
DSH_BODY = re.compile(
    r'^<skill_content name="' + NAME_PATTERN + r'">.*?^# .+?</skill_content>\s*$',
    re.MULTILINE | re.DOTALL,
)
CLAUDE_BODY = re.compile(
    r"^Base directory for this skill: [^\n]*[/\\]"
    + NAME_PATTERN
    + r"[/\\]?\s*\n# PR Review and Feedback\s*\n"
)
WRAPPED = re.compile(
    r"""\btools\.exec_command\(\s*\{\s*["']?cmd["']?\s*:\s*(["'\x60])((?:\\.|(?!\1).)*)\1""",
    re.DOTALL,
)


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


def targets(command, workdir=""):
    """Recognize direct file reads, never execute or expand session commands."""
    folder = Path(workdir)
    for part in re.split(r"\n|&&|;|\|\|", command):
        try:
            words = shlex.split(part, comments=True)
        except ValueError:
            continue
        if not words:
            continue
        if words[0] == "cd":
            # Follow literal directory changes lexically. Never resolve a logged path on disk.
            if len(words) == 2 and not words[1].startswith("-"):
                folder = Path(os.path.normpath(folder / words[1]))
            else:
                folder = Path()
            continue
        if words[0] not in {"cat", "nl", "head", "tail", "sed", "bat"}:
            continue
        for word in words[1:]:
            if word in {"|", ">", ">>", "<", "<<"}:
                break
            for path in expand_paths(word):
                file = Path(os.path.normpath(folder / path))
                if file.name == "SKILL.md" and file.parent.name in SKILL_NAMES:
                    yield "main"
                elif (
                    file.parent.name == "references"
                    and file.parent.parent.name in SKILL_NAMES
                    and file.suffix == ".md"
                    and file.stem in HEADINGS
                ):
                    yield file.stem


def expand_paths(word):
    match = re.fullmatch(r"((?:.*/)?)\{([a-z,-]+)\}(\.md)", word)
    if match:
        for name in match[2].split(","):
            yield match[1] + name + match[3]
    else:
        yield word


def requested(name, raw):
    args = mapping(raw)
    if name == "skill" and args.get("name") in SKILL_NAMES:
        return {"skill"}
    workdir = content(args.get("workdir"))
    if name in {"read", "read_file"}:
        path = content(args.get("file_path") or args.get("path"))
        return set(targets("cat " + shlex.quote(path), workdir))
    if name in {"bash", "exec_command", "shell", "shell_command"}:
        command = args.get("cmd") or args.get("command")
        if (
            isinstance(command, list)
            and len(command) >= 3
            and command[1] in ("-c", "-lc")
        ):
            command = command[2]
        return set(targets(content(command), workdir))
    if name == "exec":
        found = set()
        for match in WRAPPED.finditer(content(raw)):
            cmd = match[2].replace(r"\n", "\n")
            if "${" not in cmd:
                found.update(targets(cmd))
        return found
    return set()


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
    text = "\n".join(parts)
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
    attempted: int = 0
    failed: int = 0
    unconfirmed: int = 0
    signals: Counter = field(default_factory=Counter)
    references: Counter = field(default_factory=Counter)

    @property
    def observed(self):
        return bool(self.signals)

    def message(self, text, *, dsh_source=None):
        if dsh_source is None:
            injected = INJECTION.fullmatch(text)
        else:
            # Older DSH transcripts omit source metadata. Prefer it when available.
            if dsh_source.get("kind") == "skill-catalog":
                return
            injected = (
                dsh_source.get("kind") in (None, "skill-invocation")
                and dsh_source.get("name") in (None, *SKILL_NAMES)
                and DSH_BODY.fullmatch(text)
            )
        if injected:
            self.signals["injected"] += 1
        elif not text.lstrip().startswith(
            ("<environment_context>", "<skill>", "<skill_content ")
        ):
            self.explicit |= bool(EXPLICIT.search(text) or SLASH.search(text))

    def result(self, files, raw, error):
        text, failed = result_text(raw)
        for name in files:
            if error or failed:
                self.failed += 1
            elif (
                name == "skill"
                and any(
                    f'<skill_content name="{skill}">' in text for skill in SKILL_NAMES
                )
                and "# " in text
            ):
                self.signals["skill_tool"] += 1
            elif (
                name == "main"
                and re.search(r"(?m)^name:\s*" + NAME_PATTERN + r"\s*$", text)
                and re.search(r"(?m)^# \S", text)
            ):
                self.signals["file_read"] += 1
            elif name in HEADINGS and HEADINGS[name] in text.splitlines():
                self.references[name] += 1
            else:
                self.unconfirmed += 1

    def public(self):
        report = asdict(self)
        report.update(signals=dict(self.signals), references=dict(self.references))
        return report


@dataclass
class Session:
    kind: str = "unknown"
    turns: list = field(default_factory=list)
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
            if CLAUDE_BODY.match(content(body)):
                yield {"type": "claude_skill_body"}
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


def parse(lines, cwd=None):
    session = Session()
    pending = {}
    turn = None
    seen = False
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
            seen |= bool(turn and turn.observed)
            turn = Turn(len(session.turns) + 1, number, prior_body=seen)
            session.turns.append(turn)
            continue
        if not turn:
            continue
        if kind == "turn/end" or event == "task_complete":
            reason = d.get("reason")
            if isinstance(reason, dict):
                reason = reason.get("kind")
            turn.complete = event == "task_complete" or reason in (None, "completed")
        elif (item == "message" and d.get("role") == "user") or kind in (
            "user/message",
            "claude_skill_body",
        ):
            if kind == "claude_skill_body":
                turn.signals["injected"] += 1
            else:
                source = mapping(d.get("source")) if kind == "user/message" else None
                turn.message(content(d.get("content")), dsh_source=source)
            if turn.observed and turn.first_body_line is None:
                turn.first_body_line = number
        elif item in ("function_call", "custom_tool_call") or kind == "tool/call":
            turn.calls += 1
            files = requested(
                content(d.get("name")), d.get("arguments", d.get("input"))
            )
            if files:
                turn.attempted += len(files)
                key = d.get("call_id") or d.get("callId")
                if isinstance(key, str):
                    if key in pending:
                        previous, old_files = pending[key]
                        previous.unconfirmed += len(old_files)
                    pending[key] = turn, files
                else:
                    turn.unconfirmed += len(files)
        elif (
            item in ("function_call_output", "custom_tool_call_output")
            or kind == "tool/result"
        ):
            msg = mapping(d.get("message"))
            key = d.get("call_id") or msg.get("toolCallId")
            if isinstance(key, str) and key in pending:
                owner, files = pending.pop(key)
                owner.result(
                    files,
                    d.get("output", msg.get("content")),
                    d.get("error") or msg.get("isError"),
                )
                if owner.observed and owner.first_body_line is None:
                    owner.first_body_line = number
    for owner, files in pending.values():
        owner.unconfirmed += len(files)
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


def load(path, cwd=None):
    with open_log(path) as lines:
        return parse(lines, cwd)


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


def audit(inputs, cwd=None, details=False):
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
        attempted=0,
        failed=0,
        unconfirmed=0,
    )
    signals, references = Counter(), Counter()
    records = []
    for index, path in enumerate(paths(inputs), 1):
        totals["files"] += 1
        try:
            session = load(path, cwd)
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
                attempted=turn.attempted,
                failed=turn.failed,
                unconfirmed=turn.unconfirmed,
            )
            signals.update(turn.signals)
            references.update(turn.references)
            if details:
                records.append(dict(file=index, kind=session.kind, **turn.public()))
    report = {
        "totals": dict(totals),
        "signals": dict(signals),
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
    parser.add_argument("--cwd", help="match session metadata directory exactly")
    parser.add_argument(
        "--details", action="store_true", help="include anonymous turn and line numbers"
    )
    args = parser.parse_args()
    if not all(p.exists() for p in args.inputs):
        parser.error("An input does not exist")
    try:
        report = audit(args.inputs, args.cwd, args.details)
    except RuntimeError as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2, sort_keys=True))
    totals = report["totals"]
    return int(not totals["turns"] or totals["unreadable"] or totals["malformed"])


if __name__ == "__main__":
    sys.exit(main())
