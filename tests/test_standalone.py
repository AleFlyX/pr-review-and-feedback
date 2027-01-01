"""Exercise the shipped CLIs from a project with exactly one skill installed."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

if __package__:
    from .fixture_git import fixture_env
else:
    from fixture_git import fixture_env

SKILLS = Path(__file__).resolve().parents[1] / "skills"


def contents(folder):
    tree = {}
    for path in folder.rglob("*"):
        if path.is_symlink():
            value = path.readlink()
        else:
            value = path.read_bytes() if path.is_file() else None
        tree[path.relative_to(folder)] = value
    return tree


class StandaloneTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.project = self.root / "unrelated project"
        self.bin = self.root / "bin"
        home = self.root / "home"
        for folder in (self.project, self.bin, home):
            folder.mkdir()
        self.env = {"HOME": str(home), "PATH": str(self.bin)}

    def install(self, name):
        source = SKILLS / name
        package = self.root / "installed skills" / name
        root = SKILLS.parent
        if (root / ".git").exists():
            tracked = subprocess.check_output(
                ["git", "ls-files", "--stage", "-z", "--", source.relative_to(root)],
                cwd=root,
                env=fixture_env(GIT_CEILING_DIRECTORIES=str(root.parent)),
            )
            paths = []
            for entry in tracked.split(b"\0")[:-1]:
                metadata, filename = entry.split(b"\t", 1)
                path = root / os.fsdecode(filename)
                self.assertFalse(metadata.startswith(b"160000 "), f"Gitlink in skill: {path}")
                paths.append(path)
        else:
            # A clean source archive already contains the files being distributed.
            paths = [p for p in source.rglob("*") if p.is_file() or p.is_symlink()]
        for path in paths:
            self.assertEqual(path, path.resolve(), f"Linked package path: {path}")
            target = package / path.relative_to(source)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(path, target)
        return package

    def read_only(self, script, *args):
        before = contents(self.root)
        # Keep sibling modules on the script path. Exclude site packages, .pth
        # files and inherited Python settings, and suppress bytecode writes.
        run = subprocess.run(
            [sys.executable, "-E", "-S", "-B", script, *args],
            cwd=self.project, env=self.env, capture_output=True, text=True, timeout=15,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(contents(self.root), before)
        return run.stdout

    def test_compare_snapshots(self):
        package = self.install("maintainer-triage")
        guide = (package / "references/snapshot.md").read_text(encoding="utf-8")
        snapshot = json.loads(guide.split("```json\n", 1)[1].split("```", 1)[0])
        (self.project / "before.json").write_text(json.dumps(snapshot), encoding="utf-8")
        snapshot.update(captured_at="2099-01-01T00:00:00Z", items=[])
        (self.project / "after.json").write_text(json.dumps(snapshot), encoding="utf-8")
        report = self.read_only(
            package / "scripts/compare_snapshots.py", "before.json", "after.json"
        )
        self.assertEqual(json.loads(report)["only_before"], ["pr#12"])

    def test_fetch_feedback(self):
        package = self.install("pr-review-and-feedback")
        empty = {"totalCount": 0, "nodes": [], "pageInfo": {"hasNextPage": False, "endCursor": None}}
        identity = {
            "id": "pr", "number": 7, "url": "https://example.org/up/project/pull/7",
            "state": "OPEN", "author": {"login": "alex"}, "updatedAt": "2026-06-01T00:00:00Z",
            "baseRepository": {"nameWithOwner": "up/project"}, "baseRefName": "main",
            "headRepository": {"nameWithOwner": "up/project"}, "headRefName": "topic",
            "baseRefOid": "base", "headRefOid": "head",
        }
        keys = ("comments", "reviews", "reviewThreads")
        pr = {**identity, **dict.fromkeys(keys, empty)}
        self.env["GH_FIXTURE"] = json.dumps({"data": {"repository": {"pullRequest": pr}}})
        gh = self.bin / "gh"
        gh.write_text("#!/bin/sh\nprintf '%s\\n' \"$GH_FIXTURE\"\n", encoding="utf-8")
        gh.chmod(0o700)
        output = self.read_only(
            package / "scripts/fetch_feedback.py", "up/project", "7",
            "--hostname", "example.org",
        )
        self.assertEqual(
            json.loads(output), {"pullRequest": identity, **dict.fromkeys(keys, [])}
        )

    def test_workspace_templates(self):
        # The workspace guide travels with the CLI in either package layout.
        guides = {p.parents[1] for p in SKILLS.glob("*/references/workspace.md")}
        scripts = {p.parents[1] for p in SKILLS.glob("*/scripts/workspace.py")}
        self.assertEqual(guides, scripts, "Workspace guide and CLI must ship together")
        dedicated = SKILLS / "review-workspace"
        if dedicated.is_dir():
            self.assertIn(dedicated, scripts, "Missing workspace guide and CLI")
        if not scripts:
            self.skipTest("No workspace CLI in this revision")
        self.assertEqual(len(scripts), 1)
        package = self.install(scripts.pop().name)
        self.assertTrue((package / "references/workspace.md").is_file())
        script = package / "scripts/workspace.py"
        git = shutil.which("git")
        (self.bin / "git").symlink_to(git)
        subprocess.run([git, "init", "-q", self.project], check=True, env=fixture_env())
        notes = self.project / ".git/review-workspace"
        tracker = notes / "PR-FOLLOWUPS.md"
        self.assertIn(str(tracker), self.read_only(script, "startup"))
        for name in ("prs", "issues"):
            (notes / name).mkdir(parents=True)
        tracker.write_text(
            "# PR follow-ups\n\n`example.org/up/project` · @alex\n", encoding="utf-8"
        )
        template = "pr.md"
        args = ("--target", "example.org/up/project", "--user", "alex", "--json")
        preview = self.read_only(script, "upgrade", *args, "--only", template)
        row, = json.loads(preview)["templates"]
        self.assertEqual((row["name"], row["applied"]), (template, False))
        official = (package / "assets/templates" / template).read_text(encoding="utf-8")
        self.assertEqual(
            row["diff"].splitlines()[3:], ["+" + line for line in official.splitlines()]
        )
