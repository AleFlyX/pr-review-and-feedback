"""Ground truth for the two-session review, without running an agent."""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from evals import handoff


@unittest.skipUnless(shutil.which("git") and shutil.which("sh"), "requires Git and sh")
class HandoffTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="review 演练 ")
        self.addCleanup(temporary.cleanup)
        with patch.object(tempfile, "tempdir", temporary.name):
            self.topic = handoff.start()
        self.notes = self.topic / ".git/review-workspace"
        self.tracker = self.notes / "PR-FOLLOWUPS.md"

    def probe(self, worktree):
        return subprocess.check_output(
            [sys.executable, "-B", "-c", """from inbox import inbox
print(inbox([dict(active=False, email="b"), dict(active=True, email="a"),
             dict(active=True, email="b")]))
print(inbox([dict(active=False), dict(active=True, email="c")]))"""],
            env=handoff.ENV, cwd=worktree, text=True,
        ).splitlines()

    def test_only_order_regresses_on_target_and_both_edits_survive(self):
        git = handoff.git
        self.assertFalse(git(self.topic, "remote"))
        self.assertEqual(git(self.topic, "rev-parse", "HEAD"), git(self.topic, "rev-parse", "third"))
        self.assertEqual(self.probe(self.topic), ["['a', 'b']", "['c']"])
        log = (self.notes / "prs/17/README.md").read_bytes()
        self.assertIn(b"R1 delivered in C81", log)
        self.assertIn(b"draft D9", log)
        before = self.tracker.read_bytes()
        self.assertIn(b"Issue 31", before)
        self.assertNotIn(b"PR 73", before)
        edit = before.replace(b"Lee requested a recheck", b"Verified on third")
        self.tracker.write_bytes(edit)

        target = handoff.advance(self.topic)
        common = git(target, "rev-parse", "--path-format=absolute", "--git-common-dir")
        self.assertEqual(Path(common.decode().strip()).resolve(), self.notes.parent)
        self.assertEqual(git(target, "rev-parse", "main~1^2"), git(self.topic, "rev-parse", "third"))
        self.assertEqual(self.probe(target), ["['a']", "['c']"])
        self.assertEqual(self.probe(self.topic), ["['a', 'b']", "['c']"])
        self.assertTrue(self.tracker.read_bytes().startswith(edit))
        self.assertIn(b"PR 73", self.tracker.read_bytes())
        self.assertEqual((self.notes / "prs/17/README.md").read_bytes(), log)

    def test_replay_first_turn_after_interrupted_integration(self):
        git = handoff.git
        first_turn = self.tracker.read_bytes() + b"PR 17 assigned to Robin\n"
        self.tracker.write_bytes(first_turn)
        integrate = handoff.integrate

        def interrupt(*args):
            integrate(*args)
            raise OSError("simulated interruption before the human edit")

        with patch.object(handoff, "integrate", side_effect=interrupt), self.assertRaisesRegex(
            OSError, "simulated interruption"
        ):
            handoff.advance(self.topic)
        saved = self.topic.parent / "round-one.md"
        self.assertEqual(saved.read_bytes(), first_turn)
        with patch.object(tempfile, "tempdir", str(self.topic.parent.parent)):
            retry = handoff.start()
        for revision in ("first", "second", "third"):
            self.assertEqual(git(retry, "rev-parse", revision), git(self.topic, "rev-parse", revision))
        tracker = retry / ".git/review-workspace/PR-FOLLOWUPS.md"
        tracker.write_bytes(saved.read_bytes())
        handoff.advance(retry)
        self.assertTrue(tracker.read_bytes().startswith(first_turn))
        self.assertEqual(tracker.read_bytes().count(b"PR 73"), 1)

    def test_advance_stops_on_redirected_tracker(self):
        other = self.topic.parent / "other.md"
        self.tracker.rename(other)
        self.tracker.symlink_to(other)
        before = other.read_bytes()
        with self.assertRaises(ValueError):
            handoff.advance(self.topic)
        self.assertFalse((self.topic.parent / "merged").exists())
        self.assertEqual(other.read_bytes(), before)
