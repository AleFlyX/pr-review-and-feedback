"""Use the same cases with the package files available to each arm."""

import tempfile
import unittest
from pathlib import Path

if __package__:
    from .test_audit import NAME, audit, call, evaluate, output, session
else:
    from test_audit import NAME, audit, call, evaluate, output, session


import acceptance


class VersionTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        self.old = self.install("previous", "# PR Review and Feedback")
        self.new = self.install("candidate", "# PR review and feedback")
        self.peer = self.install("previous", "# Older peer", "older-peer")
        self.catalogs = {
            arm: audit.catalog(self.base / arm) for arm in ("previous", "candidate")
        }

    def install(self, arm, title, name=NAME):
        package = self.base / arm / name
        (package / "references").mkdir(parents=True)
        main = f"---\nname: {name}\n---\n{title}\n\nBody for {arm}\n"
        guide = f"# Review guide for {arm}\n"
        (package / "SKILL.md").write_text(main, encoding="utf-8")
        (package / "references/review.md").write_text(guide, encoding="utf-8")
        return main + guide

    def row(self, arm, text, *events):
        log = self.base / f"{arm}.jsonl"
        cmd = f"cd /installed/{NAME} && cat SKILL.md references/review.md"
        log.write_text(session(call(cmd), output(text), *events), encoding="utf-8")
        return dict(arm=arm, case="short-clean", mode="implicit", log=log.name)

    def score(self, *rows):
        return evaluate.evaluate(
            list(rows), self.base, catalogs=self.catalogs, require_current=True
        )["implicit"]

    def test_each_arm_uses_its_own_body_and_guide(self):
        old = self.row("previous", self.old)
        new = self.row("candidate", self.new)
        for rows in ((old, new), (new, old)):
            group = self.score(*rows)
            self.assertEqual(group["routes_ok"], 2)
            self.assertEqual([r["body_match"] for r in group["cases"]], ["current"] * 2)
        default = evaluate.evaluate([old], self.base, require_current=True)
        self.assertEqual(default["implicit"]["tp"], 0)

    def test_wrong_title_body_guide_or_paths_alone_do_not_pass(self):
        wrong_body = self.old.replace("Body for previous", "Other")
        wrong_guide = self.old.replace("guide for previous", "guide for candidate")
        paths = f"/{NAME}/SKILL.md\n/{NAME}/references/review.md"
        for arm, text, match, conflicts, missing in [
            ("candidate", self.old, None, 1, ["review"]),
            ("previous", self.new, None, 1, ["review"]),
            ("previous", wrong_body, "title", 0, []),
            ("previous", wrong_guide, "current", 0, ["review"]),
            ("previous", paths, None, 0, ["review"]),
        ]:
            with self.subTest(arm=arm, match=match, conflicts=conflicts):
                group = self.score(self.row(arm, text))
                case = group["cases"][0]
                self.assertEqual(group["routes_ok"], 0)
                self.assertEqual(case["body_match"], match)
                self.assertEqual(case["title_mismatches"], conflicts)
                self.assertEqual(case["missing"], missing)

    def test_paired_snapshot_union_and_same_title_conflicts(self):
        roots = {arm: self.base / arm for arm in self.catalogs}
        old = self.old.replace("# PR Review and Feedback", "# PR review and feedback")
        package = roots["previous"] / NAME
        (package / "SKILL.md").write_text(old.split("# Review guide")[0])
        (package / "references/removed.md").write_text("# Removed\n")
        self.catalogs = acceptance.comparison_catalogs({"short-clean": {}}, roots)
        self.assertNotIn("removed", self.catalogs["candidate"][NAME].headings)
        event = call(f"cat /installed/{NAME}/references/removed.md")
        log = self.base / "off.jsonl"
        log.write_text(session(event, output("# Removed\n")))
        row = dict(arm="disabled", mode="disabled", log=log.name, case="short-clean")
        result = evaluate.evaluate([row], self.base, catalogs=self.catalogs)
        self.assertEqual(result["disabled"]["uncertain"], 1)
        for mixed in (old + self.new, self.new + old):
            self.assertEqual(self.score(self.row("candidate", mixed))["uncertain"], 1)
        self.assertEqual(self.score(self.row("candidate", self.new))["tp"], 1)

    def test_only_installed_peers_are_scored(self):
        extra = call("cat /installed/older-peer/SKILL.md", "p"), output(self.peer, "p")
        old, new = self.score(
            self.row("previous", self.old, *extra),
            self.row("candidate", self.new, *extra),
        )["cases"]
        self.assertEqual(old["unexpected_skills"], ["older-peer"])
        self.assertEqual(new["unexpected_skills"], [])

    def test_reject_reused_log_and_missing_catalog_or_target(self):
        old = self.row("previous", self.old)
        with self.assertRaisesRegex(ValueError, "fresh log"):
            self.score(old, dict(old, arm="candidate"))
        with self.assertRaisesRegex(ValueError, "catalog"):
            self.score(dict(old, arm="unknown"))
        del self.catalogs["previous"][NAME]
        with self.assertRaisesRegex(ValueError, "target"):
            self.score(old)
