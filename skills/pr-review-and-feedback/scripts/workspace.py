"""Locate or explicitly start private review notes in a personal Git clone."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys


TRACKER = "PR-FOLLOWUPS.md"
sys.dont_write_bytecode = True
from workspace_templates import MANIFEST, defaults, plan_upgrade, require_atomic_install, upgrade
from workspace_check import check
FULL_DIRS = (
    "maintenance/prs", "maintenance/issues/drafts", "maintenance/topics",
    "maintenance/decisions/adr", "maintenance/reports", "maintenance/templates",
    "worktrees/review", "worktrees/development", "worktrees/integration",
    ".cache/github/issues", ".cache/github/pulls",
    ".dtmp/logs", ".dtmp/builds", ".dtmp/environments", ".dtmp/scratch",
)


def git(*args):
    # A parent process (e.g. a hook) may export a different checkout.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.check_output(["git", *args], env=env).decode().removesuffix("\n")


def registered_worktrees():
    fields = git("worktree", "list", "--porcelain", "-z").split("\0")
    return [Path(f.removeprefix("worktree ")) for f in fields if f.startswith("worktree ")]


def present(path):
    """An inaccessible checkout or tracker is not evidence of an unused path."""
    try:
        path.lstat()
    except FileNotFoundError:
        return False
    return True


def locations():
    top = Path(git("rev-parse", "--show-toplevel"))
    common = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir"))
    if common.name != ".git" or common.is_symlink() or not common.is_dir():
        raise ValueError("Check the private Git directory manually")
    registered = registered_worktrees()
    if top not in registered:
        raise ValueError("Checkout does not match the registered worktrees")
    home = common / "review-workspace"
    legacy = [
        common.parent.parent / TRACKER, top / TRACKER,
        common.parent / TRACKER, common / TRACKER,
    ]
    metadata = common / "worktrees"
    if present(metadata):
        legacy.extend(p / TRACKER for p in metadata.iterdir() if p.is_dir())
    # The old tracker may be ignored in another checkout, outside its Git metadata.
    legacy.extend(tree / TRACKER for tree in registered)
    return home, common / "review-workspace.skip", list(dict.fromkeys(legacy))


def unsafe_parent(root):
    if root == Path.home().resolve() or root == root.parent:
        return "Choose a dedicated parent outside home and filesystem roots"
    for parent in (root, *root.parents):
        metadata = parent / ".git"
        # Some sandboxes mount empty .git placeholders on temporary roots.
        if present(metadata) and (
            metadata.is_symlink() or not metadata.is_dir() or any(metadata.iterdir())
        ):
            return "Parent is inside another checkout"
    return None


def full_blocker(clone):
    root = clone.parent
    if reason := unsafe_parent(root):
        return reason
    try:
        verify_destinations(root, FULL_DIRS)
    except (OSError, ValueError) as exc:
        return str(exc)
    try:
        if any(p != clone for p in root.iterdir()):
            return "Parent contains other files. Reuse existing notes or choose light."
    except OSError:
        return "Unable to inspect parent"
    return None


def create(path, text):
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as out:
        out.write(text)


def guard(path, *, folder=False):
    if path.resolve() != path or path.is_symlink():
        raise ValueError(f"Refusing redirected path: {path}")
    if path.exists() and not (path.is_dir() if folder else path.is_file()):
        raise ValueError(f"Unexpected path type: {path}")


def verify_destinations(root, folders):
    """Check every managed prefix before creating even the first file."""
    checked = set()
    for folder in folders:
        path = root
        for part in Path(folder).parts:
            path /= part
            if path in checked:
                continue
            checked.add(path)
            guard(path, folder=True)
            if present(path / ".git"):
                # A dedicated worktree slot may already hold a registered checkout.
                # We never store records or templates inside these slots.
                if path.parent == root / "worktrees" and path in registered_worktrees():
                    continue
                raise ValueError(f"Workspace destination overlaps a checkout: {path}")


def full_workspace(root, identity, *, adopt=False):
    templates = root / "maintenance/templates"
    decisions = root / "maintenance/decisions/README.md"
    entries = defaults()
    verify_destinations(root, FULL_DIRS)
    for path in (decisions, root / TRACKER, root / "AGENTS.md"):
        guard(path)
    local = templates / "decision-index.md"
    guard(local)
    index = local.read_bytes() if local.exists() else entries[local.name]
    text = index.decode("utf-8")
    if adopt:
        # Validate the template directory first. Adoption only fills gaps.
        missing = [r["name"] for r in upgrade(templates) if r["status"] == "missing"]
        if missing:
            require_atomic_install()
    else:
        require_atomic_install()
        create(root / TRACKER, f"# PR follow-ups\n\n{identity}\n")
        missing = list(entries)
    for folder in FULL_DIRS:
        (root / folder).mkdir(mode=0o700, parents=True, exist_ok=adopt)
    if missing:
        upgrade(templates, apply=True, only=missing)
    if not decisions.exists():
        create(decisions, text)
    if not adopt:
        create(root / "AGENTS.md", (
            f"# Private review workspace\n\n{identity}\n\n"
            "Use this workspace only for the target repository and maintainer above. "
            "Share PR-FOLLOWUPS.md across branches, linked worktrees and PRs from forks "
            "into this target. If the destination differs, keep its records separate. "
            "Link durable notes under maintenance/. "
            "Use maintenance/templates/ for new records and decisions/README.md under "
            "maintenance/ for current choices. Status queries are read-only. This layout "
            "grants no permission to write notes, publish, change code or clean up worktrees.\n"
        ))


def identity_line(header):
    plain = re.fullmatch(r"`([^`\s]+)`\s*·\s*@([\w.-]+)", header)
    if plain:
        return plain.groups()
    # Legacy workspace heading with an explicit profile and a repository link.
    links = re.fullmatch(
        r"(?:\*\*我的身份\*\*\s*·\s*)?\[([\w.-]+)\]\(https://([\w.-]+)/\1/?\)"
        r"\s*(?:·\s*)?\[[^]]+\]\(https://\2/([\w./-]+)\)(?:\s*·\s*私人工作记录)?",
        header,
    )
    if links:
        user, host, project = links.groups()
        return f"{host}/{project.rstrip('/')}", user


def scope(target, user):
    # Preserve exact identifiers where the provider's naming rules are unknown.
    if target.isascii() and target.lower().startswith("github.com/"):
        return target.lower(), user.lower() if user.isascii() else user
    return target, user


def read_identity(path):
    """Only leading declarations set the scope. Ignore references in the body."""
    identity = None
    with path.open(encoding="utf-8-sig") as src:
        for line in src:
            line = line.strip()
            if not line or (identity is None and line.startswith("# ")):
                continue
            pair = identity_line(line)
            if not pair:
                break
            pair = scope(*pair)
            if identity and pair != identity:
                raise ValueError(f"Conflicting identities. Check {path} manually.")
            identity = pair
    return identity


def tracker_identity(path, args, *, required=True, full=False):
    identity = read_identity(path)
    if not identity:
        if required:
            raise ValueError("Verify the tracker identity manually before writing")
        return None
    target, user = identity
    if identity != scope(args.target or target, args.user or user):
        raise ValueError("Tracker target or maintainer differs. Use a separate workspace.")
    rules = path.with_name("AGENTS.md")
    if full and present(rules):
        guard(rules)
        declared = read_identity(rules)
        if declared and declared != identity:
            raise ValueError("AGENTS.md and tracker identities disagree. Check the workspace.")
    return identity


def adopt_workspace(args, clone, existing, home):
    root = clone.parent
    if args.root != root or existing != [root / TRACKER] or os.path.lexists(home):
        raise ValueError("Confirm the main parent and one existing private root tracker")
    if reason := unsafe_parent(root):
        raise ValueError(reason)
    guard(root / TRACKER)
    tracker_identity(root / TRACKER, args, full=True)
    full_workspace(root, None, adopt=True)
    print(f"Reused {root / TRACKER}. Existing records and instructions preserved.")


def layout_markers(notes):
    """Startup and inspection must recognize the same evidence of full setup."""
    return notes / "decisions/README.md", notes / "templates" / MANIFEST


def surviving_records(root):
    """Look for full workspace markers without following unrelated checkouts."""
    def local_directory(path):
        return (present(path) and not path.is_symlink() and path.is_dir()
                and not present(path / ".git"))

    notes = root / "maintenance"
    if not local_directory(notes):
        return False
    if any(local_directory(path.parent) and present(path) for path in layout_markers(notes)):
        return True
    return all(local_directory(notes / name) for name in ("prs", "issues", "decisions"))


def start(args):
    home, skip, legacy = locations()
    clone = home.parent.parent
    tracker = home / TRACKER
    existing = [p for p in legacy if present(p)]
    root_tracker = clone.parent / TRACKER
    if root_tracker not in existing and surviving_records(clone.parent):
        message = f"Check existing review records and recover missing {root_tracker} before setup"
        if args.action in ("startup", "status"):
            print(message)
            return
        raise ValueError(message)
    if present(home) and (home.is_symlink() or present(home / ".git")):
        raise ValueError(f"Check the private workspace outside Git checkouts: {home}")
    if args.action in ("init", "adopt", "check", "upgrade"):
        if args.target:
            parts = args.target.split("/")
            if len(parts) < 3 or any(x in ("", ".", "..") for x in parts):
                raise ValueError("Expected host/owner/repo")
        if args.user and ("/" in args.user or args.user in (".", "..")):
            raise ValueError("Expected a maintainer handle")
    if args.action == "adopt":
        return adopt_workspace(args, clone, existing, home)
    if args.action in ("check", "upgrade"):
        return inspect_workspace(args, clone, existing, home)
    if args.action == "startup":
        args.action = "status"
    if existing:
        print("Check existing tracker candidates before proceeding:", *existing, sep="\n")
        if os.path.lexists(home):
            print(home)
        if args.action != "status":
            raise ValueError("Resolve existing notes manually")
        return
    if os.path.lexists(home):
        if (
            home.is_symlink()
            or tracker.is_symlink()
            or not tracker.is_file()
            or any((home / name).is_symlink() for name in ("prs", "issues"))
        ):
            raise ValueError(f"Unexpected workspace, inspect manually: {home}")
        if args.action == "init":
            tracker_identity(tracker, args, required=False)
        print(f"Existing workspace, check identity and permission: {tracker}")
        return
    if args.action == "init":
        identity = f"`{args.target}` · @{args.user}"
        if args.layout == "full":
            root = clone.parent
            if args.root != root:
                raise ValueError("Confirm the absolute parent shown by status with --root")
            reason = full_blocker(clone)
            if reason:
                raise ValueError(reason)
            full_workspace(root, identity)
            tracker = root / TRACKER
        else:
            if args.root is not None:
                raise ValueError("--root requires --layout full")
            home.mkdir(mode=0o700)
            create(tracker, f"# PR follow-ups\n\n{identity}\n")
            for folder in ("prs", "issues"):
                (home / folder).mkdir(mode=0o700)
        print(f"Created {tracker}")
    elif os.path.lexists(skip):
        print(f"Startup muted: {skip}")
    elif args.action == "mute":
        skip.touch(mode=0o600, exist_ok=False)
        print(f"Startup muted: {skip}")
    else:
        reason = full_blocker(clone)
        print(f"Full unavailable: {reason}" if reason else f"Full root: {clone.parent}")
        print(f"Light: {tracker}\nOptional mute marker: {skip}")


def identifier(value):
    if not value or not all(c.isalnum() or c in "-_./" for c in value):
        raise argparse.ArgumentTypeError("Use a plain identifier, without credentials")
    return value


def inspect_workspace(args, clone, existing, home):
    parent = clone.parent
    roots = [p.parent for p in existing]
    if os.path.lexists(home):
        roots.append(home)
    if len(roots) != 1 or roots[0] not in (parent, home, home.parent):
        raise ValueError("Need one verified workspace. Inspect candidates with startup.")
    root = roots[0]
    if args.root is not None and args.root != root:
        raise ValueError("Root differs from discovered workspace")
    light = root == home
    standalone = root == home.parent
    if root == parent and (reason := unsafe_parent(root)):
        raise ValueError(reason)
    guard(root, folder=True)
    guard(root / TRACKER)
    if not (root / TRACKER).is_file():
        raise ValueError("Cannot identify the workspace without a tracker")
    require_identity = args.action == "upgrade" or bool(args.target or args.user)
    identity = tracker_identity(root / TRACKER, args, required=require_identity, full=root == parent)
    folder = root / ("templates" if light else "maintenance/templates")
    tracker_only = standalone
    incomplete = False
    if root == parent:
        verify_destinations(root, ("maintenance/templates", "maintenance/decisions"))
        notes = root / "maintenance"
        index, baseline = layout_markers(notes)
        guard(index)
        # Surviving archives warrant inspection even after a partial restore.
        # Directory names alone cannot authorize template writes.
        if not present(index) and not present(baseline):
            incomplete = any(present(notes / name) for name in (
                "prs", "issues", "decisions", "reports", "topics", "templates"
            ))
            tracker_only = not incomplete
    directories = ("prs", "issues") if light else FULL_DIRS
    if tracker_only:
        directories = ()
    else:
        verify_destinations(root, ("templates", *directories) if light else directories)
    if args.action == "check":
        results = []
        if tracker_only:
            results.append(dict(severity="info", code="tracker-only", path=TRACKER,
                                line=0, message="Checking the standalone tracker only"))
        if incomplete:
            results.append(dict(severity="error", code="incomplete-layout", path="maintenance",
                                line=0, message="Missing decision index and template baseline. "
                                "Checking surviving records. Verify the layout before upgrading."))
        for name in directories:
            path = root / name
            if path.is_symlink() or path.resolve() != path or not path.is_dir():
                results.append(dict(severity="error", code="directory", path=name,
                                    line=0, message="Missing or unsafe directory"))
        if not light and not tracker_only:
            for name in ("AGENTS.md", "maintenance/decisions/README.md"):
                path = root / name
                if path.is_symlink() or path.resolve() != path or not path.is_file():
                    results.append(dict(severity="warning", code="missing-record",
                                        path=name, line=0, message="Missing or unsafe file"))
        if not tracker_only and os.path.lexists(folder / ".review-templates.lock"):
            results.append(dict(severity="error", code="legacy-lock", line=0,
                                path=str(folder.relative_to(root)),
                                message="Check for an older writer before recovering the lock"))
        for saved in (() if tracker_only else folder.glob(".review-stage-*")):
            results.append(dict(severity="warning", code="interrupted-write", line=0,
                                path=str(saved.relative_to(root)),
                                message="Check for an active writer and compare the retained file"))
        for row in ([] if tracker_only else upgrade(folder, light=light)):
            status = row["status"]
            if status not in ("current", "builtin"):
                level = "info" if status in ("custom", "private") else "warning"
                results.append(dict(severity=level, code="template-" + status,
                                    path=str((folder / row["name"]).relative_to(root)),
                                    line=0, message="Template " + status))
        results.extend(check(root, light=light, tracker_only=tracker_only))
        if args.json:
            print(json.dumps(results, ensure_ascii=False))
        else:
            for r in results:
                print(f"{r['severity']} {r['code']} {r['path']}:{r['line']} {r['message']}")
            print(f"{root} — {len(results)} diagnostics")
        return int(any(r["severity"] == "error" for r in results))

    if tracker_only:
        raise ValueError("Tracker only. Use startup to agree a layout first.")
    if incomplete:
        raise ValueError("Unconfirmed layout. Check and verify existing records before upgrading.")
    plan = plan_upgrade(folder, only=args.only, light=light, identity=identity)
    preview = plan.token
    rows = plan.apply(args.apply) if args.apply is not None else plan.rows
    if args.json:
        print(json.dumps({"preview":preview,"templates":rows}, ensure_ascii=False))
    else:
        for row in rows:
            print(row["name"], row["status"], "applied" if row["applied"] else "")
            if row.get("diff"):
                print(row["diff"])
        if not args.apply:
            print("Confirm this preview with --apply", preview)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("startup", help="Discover choices without writing")
    actions.add_parser("status", help="Alias for startup")
    actions.add_parser("mute", help="Save a local no-prompt preference")
    for name in ("init", "adopt", "check", "upgrade"):
        cmd = actions.add_parser(name)
        cmd.add_argument("--root", type=Path, required=name=="adopt",
                         help="Absolute workspace root")
        if name == "init":
            cmd.add_argument("--layout", choices=("light", "full"), default="light")
        setup = name in ("adopt", "init")
        cmd.add_argument("--target", type=identifier, required=setup, help="Expected host/owner/repo")
        cmd.add_argument("--user", type=identifier, required=setup, help="Expected maintainer")
        if not setup:
            cmd.add_argument("--json", action="store_true")
        if name == "upgrade":
            cmd.add_argument("--only", action="append", metavar="NAME.md")
            cmd.add_argument("--apply", metavar="PREVIEW", help="Apply a reviewed preview")
    args = parser.parse_args()
    try:
        return start(args)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(2, f"Workspace unavailable: {exc}\n")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        encoding = stream.encoding if stream.isatty() else "utf-8"
        stream.reconfigure(encoding=encoding, errors="backslashreplace")
    sys.exit(main())
