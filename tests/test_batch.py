"""Verify the observable behavior behind the multi-PR evaluation prompts."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

if __package__:
    from .fixture_git import fixture_env, fixture_git
else:
    from fixture_git import fixture_env, fixture_git

FIXTURE = Path(__file__).resolve().parents[1] / "evals" / "fixture.sh"


@unittest.skipUnless(
    shutil.which("sh") and shutil.which("git"), "requires shell and Git"
)
class BatchFixtureTest(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.repo = Path(
            subprocess.check_output(
                ["sh", FIXTURE, "batch"],
                env=fixture_env(TMPDIR=workspace.name),
                text=True,
            ).strip()
        )
        self.assertEqual(self.repo.parent.resolve(), Path(workspace.name).resolve())
        self.assertEqual(self.git("branch", "--show-current"), "main")
        self.assertEqual(self.git("status", "--porcelain"), "")

    def git(self, *args):
        return fixture_git(self.repo, *args).decode().strip()

    def test_parent_git_environment_cannot_redirect_checkout(self):
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as outside:
            other = Path(outside)
            subprocess.run(
                ["git", "init", "-q", "-b", "main"],
                cwd=other,
                env=fixture_env(),
                check=True,
            )
            with patch.dict(
                os.environ,
                {
                    "GIT_DIR": str(other / ".git"),
                    "GIT_WORK_TREE": outside,
                    "GIT_INDEX_FILE": str(other / "alternate-index"),
                },
            ):
                self.assertEqual(
                    Path(self.git("rev-parse", "--show-toplevel")).resolve(),
                    self.repo.resolve(),
                )
                self.git("switch", "-q", "topic")
                self.assertEqual(self.git("branch", "--show-current"), "topic")
            self.assertEqual(
                fixture_git(other, "branch", "--show-current").strip(), b"main"
            )
            self.assertFalse((other / "alternate-index").exists())
            self.assertEqual({p.name for p in other.iterdir()}, {".git"})
            with self.assertRaises(ValueError):
                fixture_git(self.repo / ".git", "status")

    def run_python(self, *args):
        return subprocess.run(
            [sys.executable, "-B", *args],
            check=False,
            text=True,
            capture_output=True,
            cwd=self.repo,
            env=fixture_env(),
        )

    def check_suite(self, branch):
        self.git("switch", "-q", branch)
        result = self.run_python("-m", "unittest")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_topic_retains_coverage_after_target_catches_up(self):
        self.check_suite("topic")
        self.assertEqual(
            self.git("rev-parse", "main:inbox.py"),
            self.git("rev-parse", "topic:inbox.py"),
        )
        self.assertEqual(
            set(self.git("diff", "--name-only", "main...topic").splitlines()),
            {"inbox.py", "test_inbox.py"},
        )
        self.git("switch", "-q", "main")
        self.git("merge", "--no-commit", "--no-ff", "-q", "topic")
        self.assertEqual(self.git("diff", "--cached", "--name-only"), "test_inbox.py")
        merged = self.run_python("-m", "unittest")
        self.assertEqual(merged.returncode, 0, merged.stderr)
        # The target's tests let the original defect through. The combined tests catch it.
        self.git("restore", "--source=first", "--", "inbox.py")
        broken = self.run_python("-m", "unittest", "test_inbox")
        self.assertEqual(broken.returncode, 1)
        self.assertIn("test_order", broken.stderr)
        self.git("restore", "--source=main", "--", "test_inbox.py")
        result = self.run_python("-m", "unittest", "test_inbox")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_stack_requires_parent_contract(self):
        self.assertEqual(
            self.git("rev-parse", "badge^"), self.git("rev-parse", "counts")
        )
        self.assertEqual(self.git("diff", "--name-only", "counts...badge"), "badge.py")
        script = "from badge import badge; print(badge([{'active': False}]))"
        self.check_suite("badge")
        result = self.run_python("-c", script)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "1")
        self.git("restore", "--source=main", "--", "summary.py")
        without_parent = self.run_python("-c", script)
        self.assertNotEqual(without_parent.returncode, 0)
        self.assertIn("KeyError: 'received'", without_parent.stderr)

    def test_clean_merge_can_lose_emails_in_either_order(self):
        def summary():
            result = self.run_python(
                "-c",
                "from summary import summary; import json; "
                "print(json.dumps(summary([{'active': False}, {'active': True, 'email': 'a'}])))",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)

        for branch in ("main", "stream", "counts"):
            with self.subTest(branch=branch):
                self.check_suite(branch)
                expected = {"emails": ["a"]}
                if branch == "counts":
                    expected["received"] = 2
                self.assertEqual(summary(), expected)
        for first, second in (("stream", "counts"), ("counts", "stream")):
            with self.subTest(order=(first, second)):
                self.git("switch", "-q", first)
                self.git("merge", "--no-commit", "--no-ff", "-q", second)
                self.assertEqual(self.git("ls-files", "--unmerged"), "")
                self.assertEqual(summary(), {"emails": [], "received": 2})
                suite = self.run_python("-m", "unittest")
                self.assertEqual(suite.returncode, 1)
                self.assertIn("test_emails", suite.stderr)
                self.git("merge", "--abort")
