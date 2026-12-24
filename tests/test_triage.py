"""Exercise the installed triage helper with the documented snapshot format."""

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1] / "skills" / "maintainer-triage"


class TriageTest(unittest.TestCase):
    def setUp(self):
        guide = (PACKAGE / "references/snapshot.md").read_text(encoding="utf-8")
        self.old = json.loads(guide.split("```json\n", 1)[1].split("```", 1)[0])
        self.new = copy.deepcopy(self.old)
        self.new["captured_at"] = "2026-06-03T10:00:00+08:00"

    def compare(self, *, reject=False, raw=None):
        with tempfile.TemporaryDirectory() as folder:
            inputs = {
                "before.json": json.dumps(self.old),
                "after.json": raw or json.dumps(self.new),
            }
            for name, body in inputs.items():
                (Path(folder) / name).write_text(body, encoding="utf-8")
            proc = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    PACKAGE / "scripts/compare_snapshots.py",
                    *inputs,
                ],
                cwd=folder,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(
                {p.name: p.read_text(encoding="utf-8") for p in Path(folder).iterdir()},
                inputs,
            )
        self.assertNotIn("private-value", proc.stdout + proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        if reject:
            self.assertEqual(proc.returncode, 2)
            self.assertFalse(proc.stdout)
            return
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def test_matching_head_does_not_hide_changed_integration_target(self):
        self.new["items"][0]["base_tip"] = "next"
        self.assertEqual(self.compare()["changed"], {"pr#12": ["base_tip"]})
        self.new["items"][0].update(base="dev", ci_revision="merge", review="approved")
        self.assertEqual(
            self.compare()["changed"]["pr#12"],
            ["base", "base_tip", "ci_revision", "review"],
        )

    def test_mixed_kinds_and_unconfirmed_absence(self):
        self.old["items"].append({"kind": "issue", "number": 12, "state": "open"})
        self.new["items"][0].update(state="merged", head="next", ci="passed")
        self.new["items"].append({"kind": "pr", "number": 24, "state": "open"})
        self.assertEqual(
            self.compare(),
            {
                "complete": True,
                "only_before": ["issue#12"],
                "only_after": ["pr#24"],
                "changed": {"pr#12": ["ci", "head", "state"]},
                "became_unknown": {},
                "became_known": {},
                "no_observed_change": [],
            },
        )

    def test_partial_coverage_on_either_side(self):
        self.old["items"].append({"kind": "pr", "number": 34, "state": "open"})
        self.new["items"][0].update(draft=True)
        for old_flag in (False, True):
            self.old["complete"] = old_flag
            self.new["complete"] = not old_flag
            report = self.compare()
            self.assertFalse(report["complete"])
            self.assertEqual(report["only_before"], ["pr#34"])
            self.assertEqual(report["changed"], {"pr#12": ["draft"]})

    def test_role_order_and_unknowns(self):
        self.old["items"][0]["reviewers"] = ["lee", "kai"]
        row = self.new["items"][0]
        row["reviewers"] = ["kai", "lee"]
        del row["merge"]
        self.assertEqual(self.compare()["no_observed_change"], ["pr#12"])
        row.update(teams=None, assignees=["private-value"])
        report = self.compare()
        self.assertEqual(report["changed"], {"pr#12": ["assignees"]})
        self.assertEqual(report["became_unknown"], {"pr#12": ["teams"]})

    def test_unknown_is_not_removal_and_restoring_access_is_not_assignment(self):
        row = self.new["items"][0]
        row["reviewers"] = None
        row["merge"] = "blocked"
        report = self.compare()
        self.assertEqual(report["changed"], {})
        self.assertEqual(report["no_observed_change"], [])
        self.assertEqual(report["became_unknown"], {"pr#12": ["reviewers"]})
        self.assertEqual(report["became_known"], {"pr#12": ["merge"]})
        row["reviewers"] = []
        self.assertEqual(self.compare()["changed"], {"pr#12": ["reviewers"]})

    def test_stable_ids_custom_states_and_labels(self):
        for data, state in [(self.old, "in progress"), (self.new, "abandoned")]:
            data["items"].append({"kind": "issue", "id": "OPS-42", "state": state})
            data["items"].append(
                {"kind": "pr", "id": "12", "state": state, "labels": ["a", "b"]}
            )
        self.new["items"][-1]["labels"].reverse()
        self.assertEqual(
            self.compare()["changed"], {"issue:OPS-42": ["state"], "pr:12": ["state"]}
        )

    def test_scope_and_timestamp_must_match_the_comparison(self):
        for key in ("repository", "target", "viewer", "maintainer", "scope"):
            with self.subTest(key=key):
                self.new[key] = "private-value"
                self.compare(reject=True)
                self.new[key] = self.old[key]
        for stamp in (
            "2026-06-02T10:00:00+08:00",
            "2026-06-03T09:00:00",
            "private-value",
        ):
            self.new["captured_at"] = stamp
            self.compare(reject=True)

    def test_invalid_identity_state_and_coverage(self):
        current = self.new["items"][0]
        for patch in [
            {"number": True},
            {"number": 0},
            {"id": "also-numbered"},
            {"reviewers": "private-value"},
            {"kind": "issue", "state": "merged"},
            {"draft": 1},
            {"body": "private-value"},
        ]:
            self.new["items"] = [{**current, **patch}]
            self.compare(reject=True)
        self.new["items"] = [current, current]
        self.compare(reject=True)
        self.new["items"] = [current]
        self.new["complete"] = "false"
        self.compare(reject=True)
        del self.new["complete"]
        self.compare(reject=True)

    def test_invalid_json_and_duplicate_keys(self):
        self.compare(reject=True, raw='{"private-value":')
        self.compare(
            reject=True, raw='{"viewer":"private-value",' + json.dumps(self.new)[1:]
        )


if __name__ == "__main__":
    unittest.main()
