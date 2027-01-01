"""Read-only diagnostics for local review notes. No network, Git or repairs."""

import os
from pathlib import Path
import re
import stat
from urllib.parse import unquote


# Inspect ordinary Markdown links and reference definitions. Do not interpret
# text inside fenced examples, inline code or link destinations as new records.
LINK = re.compile(r'\]\(\s*(?:<([^>]+)>|((?:[^()\s]|\([^()]*\))+))(?:\s+["\'][^)]*["\'])?\s*\)')
DEFINITION = re.compile(r"^ {0,3}\[[^]]+\]:\s*(?:<([^>]+)>|(\S+))")
HEADING = re.compile(r"^ {0,3}#{1,6}\s+(.+?)\s*#*\s*$")
ITEM = re.compile(r"(?:(?:pr|issue)[-_ ]?)?(\d+)(?:[-_ ].*)?$", re.I)
ADR = re.compile(r"(?:adr[-_ ]?)?(\d+)(?:[-_ ].*)?$", re.I)
REPLACES = re.compile(r"\b(superseded by|supersedes)\b|被取代于|取代了?|替代了?", re.I)
ADR_ID = re.compile(r"\bADR[-_ #]*(\d+)\b|(?:^|[/\s(])(\d{4,})[-_]", re.I)
TEMP = {".dtmp", ".cache", "worktrees"}
SKIP = {"node_modules", "venv", "build", "dist", "data", "job-search-cases", "__pycache__"}


def markdown(path):
    """Preserve source line numbers while masking examples."""
    fence = ""
    for number, text in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if fence:
            if re.fullmatch(r" {0,3}" + fence[0] + "{%d,}" % len(fence) + r"\s*", text):
                fence = ""
            continue
        opening = re.match(r"^ {0,3}(`{3,}|~{3,})", text)
        if opening:
            fence = opening[1]
        elif not text.startswith(("    ", "\t")):
            yield number, text, re.sub(r"(`+)(.+?)\1", r"\2" if HEADING.match(text) else "", text)


def slug(text):
    plain = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", text)
    return re.sub(r"[^\w -]", "", plain.lower()).replace(" ", "-")


def redirected(path):
    try:
        info = path.lstat()
    except (FileNotFoundError, NotADirectoryError):
        return False
    return stat.S_ISLNK(info.st_mode) or (
        os.name == "nt" and info.st_reparse_tag == stat.IO_REPARSE_TAG_MOUNT_POINT
    )


def check(root: Path, *, light: bool, tracker_only=False) -> list[dict]:
    """Check documentation only. Layout and template versions are checked by the caller."""
    root = Path(os.path.abspath(root))
    notes = root if light else root / "maintenance"
    diagnostics = []
    anchors = {}
    links = []
    seen = {}
    adrs = {}
    relations = {}

    def report(code, path, line, message, severity="warning"):
        diagnostics.append(dict(severity=severity, code=code, path=str(path.relative_to(root)),
                                line=line, message=message))

    def duplicate(key, path, line, code):
        if key in seen:
            origin, n = seen[key]
            report(code, path, line, f"Check possible duplicate of {origin.relative_to(root)}:{n}")
        else:
            seen[key] = path, line

    def files(path):
        try:
            yield from scan(path)
        except OSError:
            report("unreadable", path, 0, "Cannot inspect path", "error")

    def scan(path):
        if redirected(path):
            report("symlink", path, 0, "Skipped symbolic link or junction")
        elif path.is_dir():
            if path.parent == root and path.suffix == ".md":
                return
            if os.path.lexists(path / ".git"):
                report("nested-checkout", path, 0, "Skipped nested checkout")
                return
            for child in sorted(path.iterdir()):
                if not child.name.startswith(".") and child.name not in SKIP:
                    yield from files(child)
        elif path.suffix.lower() == ".md" and path.is_file():
            yield path

    def inspect(path):
        parts = path.relative_to(notes).parts if path.is_relative_to(notes) else ()
        if len(parts) in (2, 3) and parts[0] in ("prs", "issues"):
            name = path.stem if len(parts) == 2 else path.parent.name
            item = ITEM.fullmatch(name)
            if item and (len(parts) == 2 or path.name.lower() == "readme.md"):
                duplicate((parts[0], item[1].lstrip("0")), path, 1, "duplicate-item")
        adr = ADR.fullmatch(path.stem) if parts[:2] == ("decisions", "adr") else None
        if adr:
            identifier = adr[1].lstrip("0")
            duplicate(("adr", identifier), path, 1, "duplicate-adr")
            adrs[identifier] = path

        scope = ""
        anchors[path] = set()
        for n, original, text in markdown(path):
            heading = HEADING.match(text)
            if heading:
                title = heading[1]
                base = anchor = slug(title)
                index = 0
                while anchor in anchors[path]:
                    index += 1
                    anchor = f"{base}-{index}"
                anchors[path].add(anchor)
                number = re.search(r"#(\d+)", title)
                kind = "issue" if re.search(r"\bissues?\b", title, re.I) else "pr"
                scope = (kind, number[1]) if number else title
                finding = re.match(r"F(\d+)\b", title, re.I)
                if finding and path.name == "findings.md":
                    duplicate((path, finding[1]), path, n, "duplicate-finding")
            todo = re.match(r"\s*[-*+]\s+\[ \]\s+(.+)", original)
            if todo and path.name == "PR-FOLLOWUPS.md":
                duplicate((path, scope, " ".join(todo[1].split())), path, n, "duplicate-action")

            for match in (*LINK.finditer(text), *DEFINITION.finditer(text)):
                links.append((path, n, match[1] or match[2]))

            if adr:
                matches = list(REPLACES.finditer(text))
                for i, relation in enumerate(matches):
                    end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
                    target = ADR_ID.search(text[relation.end():end])
                    if not target:
                        continue
                    other = (target[1] or target[2]).lstrip("0")
                    backwards = relation[0].lower() in ("superseded by", "被取代于")
                    relations[identifier, other, backwards] = path, n

            status = re.match(r"\s*(?:[-*]\s*)?\**(?:发布状态|publication|delivery)\**\s*[:：](.*)",
                              text, re.I)
            if status and re.search(r"未发布|未发出|\bunsent\b", status[1], re.I) and re.search(
                    r"已发布|已发出|\bpublished\b", status[1], re.I):
                report("delivery-conflict", path, n, "Check contradictory delivery states")

    try:
        prefixes = (*reversed(root.parents), root)
        valid_root = not any(redirected(p) for p in prefixes) and root.is_dir()
    except OSError:
        valid_root = False
    if not valid_root:
        report("invalid-root", root, 0, "Expected an accessible directory without redirects", "error")
        return diagnostics
    starts = [root / "PR-FOLLOWUPS.md"]
    if not tracker_only:
        starts += [root / "prs", root / "issues"] if light else [root / "AGENTS.md", notes]
    for start in starts:
        for path in files(start):
            try:
                inspect(path)
            except (UnicodeError, OSError):
                report("unreadable", path, 0, "Cannot read Markdown as UTF-8", "error")

    for path, n, href in links:
        if re.match(r"^(?:[a-zA-Z][\w+.-]*:|//)", href):
            continue
        location, _, fragment = href.partition("#")
        location = unquote(location.split("?", 1)[0])
        target = Path(os.path.normpath(path.parent / location)) if location else path
        if not target.is_relative_to(root) or "\0" in location:
            report("outside-root", path, n, "Skipped link outside the workspace")
            continue
        parts = target.relative_to(root).parts
        if TEMP.intersection(parts):
            report("temporary-link", path, n, "Keep durable evidence outside temporary storage")
        if any(part.startswith(".") and part not in TEMP or part in SKIP for part in parts):
            report("restricted-link", path, n, "Skipped private or generated location", "info")
            continue
        try:
            if any(redirected(root / Path(*parts[:i])) for i in range(1, len(parts) + 1)):
                report("symlink", path, n, "Skipped link through a symbolic link or junction")
            elif not target.exists():
                report("broken-link", path, n, f"Missing local target {target.relative_to(root)}")
            elif fragment and target in anchors and unquote(fragment).lower() not in anchors[target]:
                report("broken-anchor", path, n, f"Missing heading in {target.relative_to(root)}")
        except OSError:
            report("unreadable", path, n, "Cannot inspect local link")

    for (source, other, backwards), (path, n) in relations.items():
        if other == source or other not in adrs:
            report("invalid-adr", path, n, "Check missing or self-referencing decision")
        elif (other, source, not backwards) not in relations:
            report("adr-backlink", path, n, f"Check reciprocal reference in {adrs[other].name}")
    return diagnostics
