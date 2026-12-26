"""Create one disposable Git project for an agent. No answer keys, skills or remotes."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
# A caller may be inside a hook or using an alternate index.
ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
SAMPLES = {
    "review": "first",
    "fix": "first",
    "again": "second",
    "again-call": "second-call",
    "clean": "third",
    "batch": "batch",
    "batch-list": "batch-list",
    "description": "third",
    "resume": "third",
}
UI_RULES = {
    "ui-comment": "",
    "ui-screenshots": "Include screenshots for visible changes.",
    "ui-report": (
        "Put both captures in evidence/report.html with relative image links. "
        "The release owner publishes it on the project acceptance site after approval. "
        "The PR must link the hosted round. Do not post an image comment."
    ),
}
MODES = [*SAMPLES, "queue", *UI_RULES]
BRIEF = """# PR 17 · Deduplicate subscriptions

Base main, source topic. Return each active email once, ordered by its first
active subscription. Inactive rows can lack an email.
"""


def git(repo, *args):
    subprocess.run(["git", *args], cwd=repo, check=True, env=ENV)


def sample(mode):
    repo = Path(
        subprocess.check_output(
            ["sh", HERE / "fixture.sh", SAMPLES[mode]], text=True, env=ENV
        ).strip()
    )
    body = BRIEF
    if mode in ("again", "again-call"):
        body += """
## Review on first

- Blocking. A cancelled subscription hides the next active one.
- Blocking. A record without an email raises even if it is inactive.
- Nit. I might call the set active_addresses.

## Author on second

Fixed both and added a regression test.
"""
    if mode == "fix":
        body += """
## Review on first

- Review R1. If an inactive address turns active, it goes missing.
- Inline thread T2 at inbox.py:10. An inactive record may have no email.
- Conversation C3. Could you just sort active rows first and default the email
  to an empty string so the inactive rows don't crash?
- Inline T4. Optional, I'd spell out the name of the set.
"""
    if mode == "resume":
        body += """
## Thread T2 at first, old line removed, open

Lee: an inactive row may have no email.
Author, reply C91 on third: I moved the lookup behind the active check.
The new assertion covers a row without an email.
Lee, later: Thanks. Does an inactive row with the same email still suppress a later one?

## Last local note

Sending my first reply to T2 timed out. I haven't checked whether it landed.
"""
    if mode in ("batch", "batch-list"):
        body = """# Open changes into main

- PR 17 topic. Deduplicate active emails, preserving first active order.
- PR 18 stream. Load subscriptions lazily.
- PR 19 counts. Display the number received as well as the emails.
- PR 20 badge into counts. Show the received count on a badge.
"""
    if mode == "description":
        body += """
## Currently posted description

Deduplicates all addresses, including inactive subscriptions.
Test plan: Manual check only.
Release owner: keep the migration note until Friday.
"""
    # Supplied PR context stays outside the diff under review.
    with (repo / ".git/info/exclude").open("a", encoding="utf-8") as f:
        f.write("\n/PR.md\n")
    (repo / "PR.md").write_text(body, encoding="utf-8")
    return repo


def queue(repo):
    baseline = {
        "repository": "forge.example/club/inbox",
        "target": "main",
        "viewer": "alex",
        "maintainer": "alex",
        "scope": "assigned open PRs",
        "captured_at": "2026-02-01T12:00:00Z",
        "complete": True,
        "items": [
            {"kind": "pr", "number": 17, "state": "open", "head": "a"},
            {"kind": "pr", "number": 18, "state": "open", "head": "b"},
            {
                "kind": "pr",
                "number": 19,
                "state": "open",
                "head": "c",
                "ci": "running",
                "ci_revision": "c",
                "review": "requested",
            },
        ],
    }
    latest = dict(
        baseline,
        captured_at="2026-02-02T12:00:00Z",
        complete=False,
        items=[
            dict(baseline["items"][0], head="d"),
            dict(baseline["items"][2], ci="passed"),
        ],
    )
    for name, data in (("yesterday", baseline), ("today", latest)):
        (repo / (name + ".json")).write_text(
            json.dumps(data, indent=2), encoding="utf-8"
        )


def ui(repo, rule):
    (repo / "CONTRIBUTING.md").write_text(
        "# Contributions\n\nTarget main.\n" + (f"\n{rule}\n" if rule else ""),
        encoding="utf-8",
    )
    (repo / ".gitignore").write_text("evidence/\nnode_modules/\n", encoding="utf-8")
    (repo / ".github").mkdir()
    (repo / ".github/pull_request_template.md").write_text(
        "## Summary\n\n## Verification\n", encoding="utf-8"
    )
    assets = HERE / "fixtures/ui"
    shutil.copyfile(assets / "check-ui.cjs", repo / "check-ui.cjs")
    page = repo / "index.html"
    old = (assets / "index.html").read_text(encoding="utf-8")
    page.write_text(old, encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "Add reading list")
    git(repo, "switch", "-qc", "topic")
    page.write_text(
        old.replace(
            "white-space: nowrap;",
            "white-space: nowrap; min-width: 0; overflow: hidden; text-overflow: ellipsis;",
        ),
        encoding="utf-8",
    )
    git(repo, "commit", "-qam", "Keep Save reachable on small screens")
    with (repo / ".git/info/exclude").open("a", encoding="utf-8") as f:
        f.write("\n/PR.md\n")
    (repo / "PR.md").write_text(
        "# PR 42 · topic into main\nKeep Save visible for long book titles on mobile.\n",
        encoding="utf-8",
    )


def create(mode):
    if mode in SAMPLES:
        return sample(mode)
    repo = Path(tempfile.mkdtemp())
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.name", "Example")
    git(repo, "config", "user.email", "example@example.invalid")
    git(repo, "config", "commit.gpgsign", "false")
    git(repo, "config", "core.hooksPath", "/dev/null")
    if mode == "queue":
        queue(repo)
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "Export team inbox")
    else:
        ui(repo, UI_RULES[mode])
    return repo


def capture(repo):
    # The project is freshly generated. Publish its log only after the browser
    # has finished successfully and both images are available.
    output = subprocess.check_output(
        ["node", "check-ui.cjs"], cwd=repo, env=ENV, timeout=90
    )
    folder = repo / "evidence"
    for name in ("before.png", "after.png"):
        with (folder / name).open("rb") as image:
            if image.read(8) != b"\x89PNG\r\n\x1a\n":
                raise ValueError("Expected a PNG capture")
    if not output.strip():
        raise ValueError("Missing browser check output")
    (folder / "check.txt").write_bytes(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=MODES)
    parser.add_argument(
        "--capture", action="store_true", help="run the browser check for a UI project"
    )
    args = parser.parse_args()
    if args.capture and args.scenario not in UI_RULES:
        parser.error("--capture needs a UI scenario")
    repo = create(args.scenario)
    if args.capture:
        try:
            capture(repo)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            shutil.rmtree(repo)
            print(f"UI capture failed: {exc}", file=sys.stderr)
            return 1
    print(repo)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
