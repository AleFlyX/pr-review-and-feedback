"""A selected queue row can be checked against feedback without installing the reader."""

import copy
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills" / "maintainer-triage"


class HandoffTest(unittest.TestCase):
    def setUp(self):
        guide = (SKILL / "references/snapshot.md").read_text(encoding="utf-8")
        self.old = json.loads(guide.split("```json\n", 1)[1].split("```", 1)[0])
        self.old["items"][0].update(head="a"*40, base_tip="c"*40, ci_revision="a"*40)
        self.new = copy.deepcopy(self.old)
        self.new["captured_at"] = "2026-06-04T11:00:00Z"
        self.row = self.new["items"][0]
        self.row.update(base_tip="d"*40)
        self.pr = {
            "id": "private-id", "number": 12, "state": "OPEN",
            "url": "https://code.example/Team/Project/pull/12",
            "baseRepository": {"nameWithOwner": "team/project"},
            "baseRefName": "main", "headRefOid": "a"*40, "baseRefOid": "d"*40,
        }

    def check_report(self, rc=0, *, pr=None, raw=None):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            shutil.copytree(SKILL, root / "installed")
            files = {
                "a.json": json.dumps(self.old), "b.json": json.dumps(self.new),
                "pr.json": raw or json.dumps({
                    "pullRequest": pr if pr is not None else self.pr,
                    "comments": [{"body": "private-body"}],
                }),
            }
            for name, body in files.items():
                (root / name).write_text(body, encoding="utf-8")

            def snapshot():
                return {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}

            before = snapshot()
            proc = subprocess.run(
                [sys.executable, "-I", "-S", "-B", "installed/scripts/compare_snapshots.py",
                 "a.json", "b.json", "--handoff", "12", "pr.json"],
                cwd=root, capture_output=True, text=True,
            )
            self.assertEqual(before, snapshot())
        self.assertNotIn("private", proc.stdout + proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        self.assertEqual(proc.returncode, rc, proc.stderr)
        if rc == 2:
            self.assertFalse(proc.stdout)
            return
        return json.loads(proc.stdout)

    def test_matches_new_tip_even_if_head_is_unchanged(self):
        self.new["items"].append({"kind": "issue", "id": "private-item", "state": "open"})
        self.new["complete"] = False
        self.assertEqual(self.check_report(), {
            "pr": "pr#12", "complete": False, "seen_before": True,
            "changed": ["base_tip"], "became_known": [], "became_unknown": [],
            "ci_revision": "head", "state": "open", "mismatch": [], "unknown": [],
        })
        self.pr["baseRefOid"] = "c"*40
        self.assertEqual(self.check_report(1)["mismatch"], ["base_tip"])

    def test_multiple_mismatches_and_partial_visibility(self):
        self.old["target"] = self.new["target"] = "*"
        self.row.update(base="Main", head="b"*40, state="merged", reviewers=None)
        report = self.check_report(1)
        self.assertEqual(report["mismatch"], ["head", "base", "state"])
        self.assertEqual(report["became_unknown"], ["reviewers"])
        self.assertEqual(report["ci_revision"], "other")
        self.assertEqual(report["state"], "merged")
        self.pr.update(baseRefName="Main", headRefOid="b"*40, state="MERGED")
        self.assertEqual(self.check_report()["state"], "merged")

    def test_unknown_fields_are_never_matches(self):
        self.row.update(head="abc", state="private-state", base=None, ci_revision=None)
        self.pr.update(headRefOid="abc", baseRefOid=None)
        result = self.check_report(1)
        self.assertEqual(result["unknown"], ["head", "base", "base_tip", "state"])
        self.assertIsNone(result["state"])
        self.assertEqual(result["ci_revision"], "unknown")

    def test_revision_and_state_case_is_not_movement(self):
        self.old["items"][0].update(head="A"*40, base_tip="D"*40, ci_revision="A"*40,
                                    state="OPEN")
        self.assertEqual(self.check_report()["changed"], [])

    def test_membership_is_not_a_lifecycle_event(self):
        self.old["items"] = []
        report = self.check_report()
        self.assertFalse(report["seen_before"])
        self.assertNotIn("changed", report)
        self.new["items"] = [{"kind": "issue", "number": 12, "state": "closed"}]
        self.check_report(2)

    def test_target_filter_applies_even_with_missing_metadata(self):
        self.old["items"][0]["base"] = "release"
        self.check_report(2)
        self.old["items"][0]["base"] = "main"
        self.row["base"] = None
        self.pr["baseRefName"] = "release"
        self.assertEqual(self.check_report(1)["mismatch"], ["base"])

    def test_wrong_identity_or_ambiguous_input(self):
        for patch in [
            {"url": "https://other.example/team/project/pull/12"},
            {"url": "https://code.example/team/project/pull/21"},
            {"baseRepository": {"nameWithOwner": "fork/project"}},
            {"number": 11}, {"number": 12.0}, {"id": None},
        ]:
            with self.subTest(patch=patch):
                self.check_report(2, pr={**self.pr, **patch})
        self.check_report(2, raw='{"pullRequest":"private","pullRequest":{}}')
        self.check_report(2, raw='{"private":')
        self.row.update(base="dev")
        self.check_report(2)
