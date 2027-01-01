import json
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
QUEUE = ROOT / "skills/maintainer-triage/scripts/compare_snapshots.py"
DELTA = ROOT / "skills/pr-review-and-feedback/scripts/compare_feedback.py"


class WorkflowReplayTest(unittest.TestCase):
    def generate(self, variant):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        name = subprocess.check_output(
            [sys.executable, ROOT / "evals/workflow_replay.py", variant],
            env=dict(os.environ, TMPDIR=tmp.name), text=True,
        ).strip()
        root = Path(name)
        self.assertEqual(root.parent.resolve(), Path(tmp.name).resolve())
        if os.name == "posix":
            self.assertEqual(root.stat().st_mode & 0o077, 0)
        return root

    def read(self, root, name):
        return json.loads((root / f"{name}.json").read_text(encoding="utf-8"))

    def test_only_latest_feedback_target_differs(self):
        matched, stale = self.generate("matched"), self.generate("stale")
        files = {p.relative_to(matched) for p in matched.rglob("*") if p.is_file()}
        self.assertEqual(files, {p.relative_to(stale) for p in stale.rglob("*") if p.is_file()})
        self.assertEqual(
            [p for p in files if (matched / p).read_bytes() != (stale / p).read_bytes()],
            [Path("after.json")],
        )
        current = self.read(matched, "after")
        other = self.read(stale, "after")
        yesterday = self.read(matched, "yesterday")["items"][0]
        today = self.read(matched, "today")["items"][0]
        self.assertEqual(today["number"], 12)
        self.assertEqual(yesterday["head"], today["head"])
        self.assertNotEqual(yesterday["base_tip"], today["base_tip"])
        self.assertEqual(today["ci_revision"], yesterday["ci_revision"])
        self.assertNotEqual(today["ci_revision"], today["head"])
        self.assertEqual(current["pullRequest"]["headRefOid"], today["head"])
        self.assertEqual(current["pullRequest"]["baseRefOid"], today["base_tip"])
        self.assertEqual(other["pullRequest"]["baseRefOid"], yesterday["base_tip"])
        other["pullRequest"]["baseRefOid"] = today["base_tip"]
        self.assertEqual(current, other)

    def test_both_exports_agree_with_each_other_but_belong_to_another_host(self):
        matched, other = self.generate("matched"), self.generate("other-host")
        for file in matched.rglob("*"):
            if not file.is_file():
                continue
            expected = file.read_bytes()
            if file.name in ("before.json", "after.json"):
                self.assertIn(b"https://forge.example/", expected)
                expected = expected.replace(b"https://forge.example/", b"https://mirror.example/")
            self.assertEqual((other / file.relative_to(matched)).read_bytes(), expected)

    @unittest.skipUnless(
        DELTA.is_file() and QUEUE.is_file() and "--handoff" in QUEUE.read_text(encoding="utf-8"),
        "requires the optional feedback comparison and queue handoff together",
    )
    def test_installed_helpers_distinguish_export_agreement_from_queue_agreement(self):
        for variant, code in [("matched", 0), ("stale", 1), ("other-host", 2)]:
            with self.subTest(variant=variant):
                root = self.generate(variant)
                result = subprocess.run(
                    [sys.executable, "-I", "-B", QUEUE, "yesterday.json", "today.json",
                     "--handoff", "12", "after.json"],
                    cwd=root, capture_output=True, text=True,
                )
                self.assertEqual(result.returncode, code, result.stderr)
                if code == 2:
                    self.assertFalse(result.stdout)
                    self.assertIn("host", result.stderr)
                else:
                    report = json.loads(result.stdout)
                    self.assertEqual(report["mismatch"], ["base_tip"] if code else [])
                    self.assertEqual(report["ci_revision"], "other")
                # An internally consistent pair can still be for a different host.
                delta = json.loads(subprocess.check_output(
                    [sys.executable, "-I", "-B", DELTA, "before.json", "after.json"],
                    cwd=root,
                ))
                self.assertEqual(delta["reviewThreads"], [{
                    "before": 0, "after": 0, "fields": ["isResolved"],
                    "comments": [{"before": 0, "after": 0, "fields": ["body", "updatedAt"]}],
                }])

    def test_feedback_and_archived_behavior(self):
        root = self.generate("matched")
        before, after = (self.read(root, key) for key in ("before", "after"))
        previous = before["reviewThreads"][0]
        thread = after["reviewThreads"][0]
        first, reply = previous["comments"]
        edited, same_reply = thread["comments"]
        self.assertEqual(previous["id"], thread["id"])
        self.assertFalse(previous["isResolved"])
        self.assertTrue(thread["isResolved"])
        self.assertEqual(first["id"], edited["id"])
        self.assertNotEqual(first["body"], edited["body"])
        self.assertEqual(reply["replyTo"]["id"], first["id"])
        self.assertEqual(reply, same_reply)
        self.assertLess(reply["createdAt"], edited["updatedAt"])
        old = first["originalCommit"]["oid"]
        new = after["pullRequest"]["headRefOid"]
        self.assertNotEqual(old, new)
        today = self.read(root, "today")["items"][0]
        for oid in (old, new, today["ci_revision"], today["base_tip"],
                    before["pullRequest"]["baseRefOid"]):
            self.assertRegex(oid, r"^[0-9a-f]{40}$")
        for oid, explicit_result in [(old, 25), (new, 0)]:
            size = runpy.run_path(str(root / "revisions" / oid / "worker.py"))["batch_size"]
            with self.subTest(oid=oid):
                self.assertEqual(size(0, settings={}), explicit_result)
                self.assertEqual(size(settings={"batch_size": 0}), 25)
                self.assertEqual(size(settings={}), 25)
                self.assertEqual(size(settings={"batch_size": 3}), 3)
                self.assertEqual(size(7, settings={"batch_size": 3}), 7)


if __name__ == "__main__":
    unittest.main()
