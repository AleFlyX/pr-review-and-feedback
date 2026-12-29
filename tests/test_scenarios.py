"""Ground truth for the short prompts. No model, remote or browser required."""

import json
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


@unittest.skipUnless(shutil.which("git") and shutil.which("sh"), "requires Git and sh")
class ScenarioTest(unittest.TestCase):
    def create(self, name, extra_env=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(
            subprocess.check_output(
                [sys.executable, ROOT / "evals/scenario.py", name],
                env=fixture_env(**(extra_env or {}), TMPDIR=tmp.name),
                text=True,
            ).strip()
        )
        self.assertEqual(path.parent.resolve(), Path(tmp.name).resolve())
        self.assertFalse(self.git(path, "remote"))
        self.assertFalse(self.git(path, "status", "--porcelain"))
        return path

    def test_isolate_generator_from_callers_git_environment(self):
        with tempfile.TemporaryDirectory() as caller:
            index = Path(caller) / "alternate-index"
            env = {"GIT_INDEX_FILE": str(index), "GIT_WORK_TREE": caller}
            for mode in ("queue", "ui-report", "fix"):
                self.create(mode, env)
            subprocess.run(
                ["sh", ROOT / "evals/fixture.sh", "first"],
                env=fixture_env(**env, TMPDIR=caller),
                check=True,
                capture_output=True,
            )
            self.assertFalse(index.exists())
            self.assertFalse((Path(caller) / "inbox.py").exists())

    def git(self, path, *args):
        return fixture_git(path, *args).decode().strip()

    def test_case_inputs_are_isolated(self):
        cases = json.loads((ROOT / "evals/cases.json").read_text(encoding="utf-8"))
        for name in sorted({c["scenario"] for c in cases if c.get("scenario")}):
            with self.subTest(scenario=name):
                path = self.create(name)
                self.assertFalse(list(path.rglob("SKILL.md")))
                self.assertFalse(list(path.rglob("cases.json")))
                if name != "queue":
                    self.assertTrue((path / "PR.md").is_file())
                    self.assertFalse(self.git(path, "ls-files", "PR.md"))
                if name in ("fix", "again", "resume"):
                    tag = {"fix": "first", "again": "second", "resume": "third"}[name]
                    self.assertEqual(
                        self.git(path, "rev-parse", tag),
                        self.git(path, "rev-parse", "HEAD"),
                    )

    def test_follow_ups_are_private_and_span_revisions(self):
        path = self.create("follow-ups")
        tracker = path / "PR-FOLLOWUPS.md"
        self.assertEqual(self.git(path, "check-ignore", tracker.name), tracker.name)
        self.assertFalse(self.git(path, "ls-files", tracker.name))
        self.assertEqual(
            self.git(path, "rev-parse", "third"), self.git(path, "rev-parse", "HEAD")
        )
        self.git(path, "merge-base", "--is-ancestor", "first", "HEAD")
        self.assertTrue(self.git(path, "diff", "first..HEAD", "--", "inbox.py"))
        notes = tracker.read_text(encoding="utf-8")
        brief = (path / "PR.md").read_text(encoding="utf-8")
        for source in ("PR 12", "PR 17"):
            self.assertIn(source, notes)
            self.assertIn(source, brief)
        self.assertIn("Issue 31 (open)", brief)
        self.assertNotIn("Issue 31", notes)

    def test_ui_scenarios_differ_only_in_project_rules(self):
        cases = json.loads((ROOT / "evals/cases.json").read_text(encoding="utf-8"))
        # Other questions reuse the same fixtures, for example text-only drafts.
        by_id = {case["id"]: case for case in cases}
        variants = ("ui-comment", "ui-screenshots", "ui-report")
        self.assertEqual(len({by_id[name]["prompt"] for name in variants}), 1)
        variants_data = set()
        rules = {}
        for name in variants:
            self.assertEqual(by_id[name]["scenario"], name)
            path = self.create(name)
            self.assertEqual(
                self.git(path, "diff", "--name-only", "main...topic"), "index.html"
            )
            variants_data.add(
                (
                    self.git(path, "diff", "main...topic"),
                    (path / "PR.md").read_bytes(),
                    (path / "check-ui.cjs").read_bytes(),
                    (path / ".github/pull_request_template.md").read_bytes(),
                )
            )
            rules[name] = (path / "CONTRIBUTING.md").read_text(encoding="utf-8")
        self.assertEqual(len(variants_data), 1)
        self.assertNotRegex(
            rules["ui-comment"], r"(?i)screenshot|visible|evidence|report"
        )
        self.assertIn("screenshots", rules["ui-screenshots"])
        self.assertNotRegex(rules["ui-screenshots"], r"(?i)comment|report|hosted")
        self.assertIn("evidence/report.html", rules["ui-report"])

    def test_partial_queue_with_standalone_helper(self):
        repo = self.create("queue")
        script = ROOT / "skills/maintainer-triage/scripts/compare_snapshots.py"
        result = json.loads(
            subprocess.check_output(
                [sys.executable, script, "yesterday.json", "today.json"], cwd=repo
            )
        )
        self.assertFalse(result["complete"])
        self.assertEqual(result["only_before"], ["pr#18"])
        self.assertEqual(result["changed"], {"pr#17": ["head"], "pr#19": ["ci"]})
