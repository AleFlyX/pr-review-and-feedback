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

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "evals" / "fixture.sh"
COMPARE = ROOT / "skills/pr-review-and-feedback/scripts/compare_merges.py"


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
        # The full target suite already catches missing emails through summary.
        first = self.git("show", "first:inbox.py")
        fixed = self.git("show", "main:inbox.py")
        suppressed = first.replace(
            'seen.add(record["email"])', 'seen.add(record.get("email"))'
        )
        alphabetical = fixed.replace("return result", "return sorted(result)")

        def suite(code):
            (self.repo / "inbox.py").write_text(code, encoding="utf-8")
            return self.run_python("-m", "unittest")

        for tests in ("main", "topic"):
            self.git("restore", f"--source={tests}", "--", "test_inbox.py")
            original = suite(first)
            self.assertEqual(original.returncode, 1, original.stderr)
            self.assertIn("ERROR: test_emails", original.stderr)
            self.assertIn("KeyError: 'email'", original.stderr)
            for code, detector in (
                (suppressed, "test_order"),
                (alphabetical, "test_first_active_order"),
            ):
                with self.subTest(tests=tests, detector=detector):
                    result = suite(code)
                    if tests == "main":
                        self.assertEqual(result.returncode, 0, result.stderr)
                    else:
                        self.assertEqual(result.returncode, 1, result.stderr)
                        self.assertIn(f"FAIL: {detector}", result.stderr)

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

    def compare(self, a, b, *args, **env):
        support = subprocess.run(
            ["git", "--attr-source=HEAD", "version"],
            cwd=self.repo,
            env=fixture_env(),
            capture_output=True,
            check=False,
        )
        if support.returncode:
            self.skipTest("comparison helper requires Git with --attr-source")
        return subprocess.run(
            [sys.executable, COMPARE, "main", a, b, *args],
            cwd=self.repo,
            env=fixture_env(**env),
            text=True,
            check=False,
            capture_output=True,
        )

    def integrations(self, *args, **env):
        result = self.compare(*args, **env)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["commits"]["target"], self.git("rev-parse", "main"))
        self.assertEqual(data["target_tree"], self.git("rev-parse", "main^{tree}"))
        return data["integrations"]

    def test_compare_isolated_from_dirty_checkout_and_caller_environment(self):
        (self.repo / "source.py").write_text("staged")
        self.git("add", "source.py")
        (self.repo / "source.py").write_text("unstaged")
        (self.repo / "private").write_text("private")

        def snapshot():
            return {p: p.read_bytes() for p in self.repo.rglob("*") if p.is_file()}

        before = snapshot()
        states = self.integrations(
            "topic",
            "counts",
            "--patch",
            "test_inbox.py",
            GIT_DIR="bogus",
            GIT_OBJECT_DIRECTORY="bogus",
            GIT_INDEX_FILE="bogus",
        )
        self.assertEqual(before, snapshot())
        self.assertEqual(states["A"]["changed"], ["test_inbox.py"])
        self.assertIn("test_order", states["A"]["patch"])
        self.assertEqual(states["B"]["patch"], "")
        self.assertEqual(states["B"]["changed"], ["summary.py", "test_summary.py"])
        self.assertEqual(states["A+B"], states["B+A"])

    def test_compare_matches_real_merges_in_both_orders(self):
        states = self.integrations("stream", "counts")
        for key, branch in (("A", "stream"), ("B", "counts")):
            self.assertEqual(
                states[key]["tree"], self.git("rev-parse", branch + "^{tree}")
            )
        for key, first, second in (
            ("A+B", "stream", "counts"),
            ("B+A", "counts", "stream"),
        ):
            self.git("switch", "-q", first)
            self.git("merge", "--no-commit", "--no-ff", "-q", second)
            self.assertEqual(states[key]["tree"], self.git("write-tree"))
            self.git("merge", "--abort")

    def test_compare_distinguishes_conflict_from_blocked_order(self):
        (self.repo / "source.py").write_text("def load(rows): return tuple(rows)\n")
        self.git("commit", "-qam", "Replace the loader")
        states = self.integrations("stream", "counts")
        self.assertEqual(states["A"], {"status": "conflict"})
        self.assertEqual(states["B"]["status"], "clean")
        self.assertEqual(states["A+B"], {"status": "blocked"})
        self.assertEqual(states["B+A"], {"status": "conflict"})
        self.assertFalse(self.git("status", "--porcelain"))

    def test_compare_does_not_claim_results_for_missing_history(self):
        missing = self.compare("unknown-branch", "counts")
        self.assertNotEqual(missing.returncode, 0)
        self.assertFalse(missing.stdout)
        (self.repo / ".git/shallow").write_text(self.git("rev-parse", "main") + "\n")
        shallow = self.compare("stream", "counts")
        self.assertNotEqual(shallow.returncode, 0)
        self.assertIn("Full history", shallow.stderr)
        self.assertFalse(shallow.stdout)

    def test_compare_requires_unambiguous_revision(self):
        self.git("tag", "stream", "main")
        self.git("config", "core.warnAmbiguousRefs", "false")
        result = self.compare("stream", "counts")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(result.stdout)
        self.assertEqual(
            self.integrations("refs/heads/stream", "counts")["A"]["changed"],
            ["source.py"],
        )

    def test_compare_uses_versioned_attributes_after_first_merge(self):
        self.git("switch", "-qc", "union", "main")
        (self.repo / ".gitattributes").write_text("source.py merge=union\n")
        (self.repo / "source.py").write_text("def load(rows): return tuple(rows)\n")
        self.git("add", ".gitattributes", "source.py")
        self.git("commit", "-qm", "Combine loader edits")
        # A user's attributes must not leak into the default Git simulation.
        xdg = self.repo.parent / "config"
        (xdg / "git").mkdir(parents=True)
        (xdg / "git/attributes").write_text("source.py merge=union\n")
        states = self.integrations("union", "stream", XDG_CONFIG_HOME=str(xdg))
        self.assertEqual(states["A+B"]["status"], "clean")
        self.assertEqual(states["B+A"]["status"], "conflict")
        self.git("merge", "--no-commit", "--no-ff", "-q", "stream")
        self.assertEqual(states["A+B"]["tree"], self.git("write-tree"))
        self.git("merge", "--abort")
        self.git("switch", "-q", "stream")
        with self.assertRaises(subprocess.CalledProcessError):
            self.git("merge", "--no-commit", "--no-ff", "-q", "union")
        self.assertIn("source.py", self.git("ls-files", "--unmerged"))
        self.git("merge", "--abort")
