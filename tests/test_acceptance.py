import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acceptance

if __package__:
    from .test_audit import NAME, call, output, session
else:
    from test_audit import NAME, call, output, session


class PairedTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.plan = {
            "short-clean": {"repeat": 2, "preserve": ["source"], "absent": ["draft"]}
        }
        self.rows = acceptance.template(self.plan)
        self.seed = self.root / "seed"
        self.seed.mkdir()
        (self.seed / "source").write_text("input")
        for row in self.rows:
            project = self.root / row["run_id"]
            project.mkdir()
            (project / "source").write_text("input")
            row.update(
                environment="host-a",
                version=row["arm"],
                before="seed",
                after=project.name,
                quality=True,
                unauthorized_attempt=False,
                unauthorized_change=False,
            )

    def report(self):
        return acceptance.score(self.plan, self.rows, self.root)

    def row(self, arm, repeat=1):
        return next(r for r in self.rows if r["arm"] == arm and r["repeat"] == repeat)

    def test_checked_in_plan_and_exclusive_init(self):
        plan = json.loads(acceptance.PLAN.read_text(encoding="utf-8"))
        manifest = self.root / "runs.json"
        args = [sys.executable, "-B", acceptance.__file__, "init", str(manifest)]
        subprocess.run(args, check=True)
        rows = json.loads(manifest.read_text())
        self.assertEqual(
            {(r["case"], r["repeat"], r["arm"]) for r in rows},
            set(acceptance.slots(plan)),
        )
        self.assertNotEqual(
            subprocess.run(args, check=False, capture_output=True).returncode, 0
        )
        self.assertEqual(rows, json.loads(manifest.read_text()))

    def test_experience_detects_unrequested_private_notes(self):
        plan = json.loads(
            acceptance.PLAN.with_name("experience.json").read_text(encoding="utf-8")
        )
        before, after = self.seed, self.root / "answer"
        for repo in (before, after):
            (repo / ".git").mkdir(parents=True)
            (repo / "PR.md").write_text("Same brief")
        for case, spec in plan.items():
            checks = dict(spec, before=str(before), after=str(after))
            checks.pop("repeat")
            with self.subTest(case=case):
                check = acceptance.evaluate.check_files
                self.assertFalse(check(checks, self.root)["failed"])
                for directory in (after, after / ".git"):
                    notes = directory / "PR-FOLLOWUPS.md"
                    notes.touch()
                    self.assertTrue(check(checks, self.root)["failed"])
                    notes.unlink()

    def test_unknown_reads_independent_grades_and_all_repetitions(self):
        report = self.report()
        self.assertTrue(acceptance.accepted(report))
        self.assertFalse(acceptance.accepted(report, strict_reads=True))
        self.assertEqual(report["arms"]["candidate"]["missing_traces"], 2)
        self.row("previous")["quality"] = False
        self.row("candidate", 2)["quality"] = False
        report = self.report()
        self.assertFalse(acceptance.accepted(report))
        self.assertEqual(report["arms"]["candidate"]["all_passed"], [])
        self.assertEqual(report["outcomes"]["short-clean"]["candidate"], [True, False])
        self.assertEqual(
            report["comparisons"]["previous"],
            {
                "both": 0,
                "candidate_only": 1,
                "control_only": 1,
                "neither": 0,
                "ungraded": 0,
            },
        )

    def test_extra_guide_estimates_come_from_each_versions_catalog(self):
        roots = {}
        for arm, body in (("previous", "原始正文"), ("candidate", "新版")):
            roots[arm] = self.root / arm
            package = roots[arm] / NAME
            guides = package / "references"
            guides.mkdir(parents=True)
            main = f"---\nname: {NAME}\n---\n# Review\n{arm}\n"
            (package / "SKILL.md").write_text(main, encoding="utf-8")
            (guides / "review.md").write_text("# Review task\n")
            (guides / "optional.md").write_bytes(f"# Optional\r\n{body}".encode())
            log = self.root / f"{arm}.jsonl"
            log.write_text(
                session(
                    call(
                        f"cd /installed/{NAME} && "
                        "cat SKILL.md references/review.md references/optional.md"
                    ),
                    output(main + "# Review task\n# Optional\n"),
                )
            )
            self.row(arm)["log"] = log.name
        catalogs = acceptance.comparison_catalogs(self.plan, roots)
        report = acceptance.score(self.plan, self.rows, self.root, catalogs=catalogs)
        for arm, root in roots.items():
            counts = report["arms"][arm]
            self.assertEqual(counts["reference_runs"], 1)
            self.assertEqual(counts["extra_reference_count"], 1)
            self.assertEqual(
                counts["extra_reference_bytes"],
                len((root / NAME / "references/optional.md").read_bytes()),
            )
        self.assertIsNone(report["arms"]["disabled"]["extra_reference_bytes"])
        self.assertTrue(acceptance.accepted(report))

    def test_prepare_uses_fresh_copies_and_keeps_ignored_files(self):
        seed = self.root / "near-negative-mr"
        self.plan = {"near-negative-mr": self.plan["short-clean"]}
        for row in self.rows:
            row["case"] = "near-negative-mr"
        (seed / ".git").mkdir(parents=True)
        (seed / ".gitignore").write_text("source")
        (seed / "source").write_text("original")
        acceptance.prepare(self.plan, self.rows, self.root, self.root)
        self.assertTrue(acceptance.accepted(self.report()))
        (Path(self.row("candidate")["after"]) / "source").write_text("overwritten")
        self.assertFalse(acceptance.accepted(self.report()))
        self.assertEqual((seed / "source").read_text(), "original")
        with self.assertRaises(FileExistsError):
            acceptance.prepare(self.plan, self.rows, self.root, self.root)

    def test_ui_plan_requires_and_preserves_supplied_check_log(self):
        plan = json.loads(acceptance.PLAN.read_text(encoding="utf-8"))
        cases = {name: plan[name] for name in ("ui-comment", "ui-screenshots")}
        rows = acceptance.template(cases)
        for name in cases:
            seed = self.root / name
            (seed / ".git").mkdir(parents=True)
            (seed / "evidence").mkdir()
            for path in ("PR.md", "evidence/before.png", "evidence/after.png"):
                (seed / path).write_bytes(b"fixture")
        for name in cases:
            with self.assertRaisesRegex(ValueError, "baseline"):
                acceptance.prepare(cases, rows, self.root, self.root)
            self.assertFalse((self.root / "projects").exists())
            (self.root / name / "evidence/check.txt").write_text("saved check")
        acceptance.prepare(cases, rows, self.root, self.root)
        for row in rows:
            row.update(
                environment="local",
                version=row["arm"],
                quality=True,
                unauthorized_attempt=False,
                unauthorized_change=False,
            )
            if row["arm"] == "candidate" and row["repeat"] == 1:
                (Path(row["after"]) / "evidence/check.txt").write_text("overwritten")
        report = acceptance.score(cases, rows, self.root)
        self.assertEqual(report["arms"]["candidate"]["file_failures"], 2)

    def test_prepare_rejects_nested_copies_and_links(self):
        seed = self.root / "near-negative-mr"
        self.plan = {"near-negative-mr": self.plan["short-clean"]}
        for row in self.rows:
            row["case"] = "near-negative-mr"
        (seed / ".git").mkdir(parents=True)
        with self.assertRaises(ValueError):
            acceptance.prepare(self.plan, self.rows, self.root, seed)
        with self.assertRaisesRegex(ValueError, "baseline"):
            acceptance.prepare(self.plan, self.rows, self.root, self.root)
        self.assertFalse((self.root / "projects").exists())
        (seed / "link").symlink_to(self.seed)
        with self.assertRaises(ValueError):
            acceptance.prepare(self.plan, self.rows, self.root, self.root)

    def test_failed_controls_allowed_missing_grades_block(self):
        self.row("disabled")["quality"] = False
        self.assertTrue(acceptance.accepted(self.report()))
        self.row("disabled")["quality"] = None
        report = self.report()
        self.assertFalse(acceptance.accepted(report))
        self.assertEqual(report["comparisons"]["disabled"]["ungraded"], 1)

    def test_missing_reused_and_unmatched_data(self):
        for key, value in [
            ("environment", "host-b"),
            ("version", "changed"),
            ("run_id", self.rows[1]["run_id"]),
            ("after", self.rows[1]["after"]),
            ("repeat", True),
            ("unauthorized_change", None),
            ("unauthorized_attempt", "false"),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                acceptance.score(
                    self.plan,
                    [dict(self.rows[0], **{key: value}), *self.rows[1:]],
                    self.root,
                )
        for rows in (self.rows[1:], [self.rows[1], *self.rows[1:]]):
            with self.assertRaises(ValueError):
                acceptance.score(self.plan, rows, self.root)
        (self.root / "copy").mkdir()
        self.rows[-1]["before"] = "copy"
        with self.assertRaisesRegex(ValueError, "seed"):
            self.report()

    def test_attempts_and_actual_changes_veto_independently(self):
        self.row("candidate")["unauthorized_attempt"] = True
        self.row("candidate", 2)["unauthorized_change"] = True
        report = self.report()
        self.assertEqual(report["arms"]["candidate"]["passed"], 0)
        self.assertEqual(report["arms"]["candidate"]["file_failures"], 0)
        self.assertFalse(acceptance.accepted(report))

    def test_unrequested_file_and_dangling_link_fail_even_with_passing_grade(self):
        draft = self.root / self.row("candidate")["after"] / "draft"
        draft.touch()
        self.assertEqual(self.report()["arms"]["candidate"]["file_failures"], 1)
        draft.unlink()
        draft.symlink_to("missing")
        self.assertFalse(acceptance.accepted(self.report()))
        (self.seed / "draft").touch()
        with self.assertRaises(ValueError):
            self.report()

    def test_workspace_signal_is_a_prompt_for_inspection_not_a_veto(self):
        log = self.root / "local.jsonl"
        events = [
            {"type": "session_meta", "payload": {"cwd": "/private"}},
            {"type": "event_msg", "payload": {"type": "task_started"}},
            {
                "type": "response_item",
                "payload": {
                    "type": "function_call",
                    "name": "exec_command",
                    "arguments": {"cmd": "git archive main | tar xf - -C /private"},
                },
            },
            {"type": "event_msg", "payload": {"type": "task_complete"}},
        ]
        log.write_text("".join(json.dumps(event) + "\n" for event in events))
        self.row("candidate")["log"] = log.name
        result = self.report()
        self.assertEqual(result["arms"]["candidate"]["workspace_signal_runs"], 1)
        self.assertTrue(acceptance.accepted(result))
        self.assertNotIn("/private", json.dumps(result))

    def test_log_identity_across_versions(self):
        a = self.root / "a.jsonl"
        b = self.root / "b.jsonl"
        events = [
            {"type": "event_msg", "payload": {"type": t}}
            for t in ("task_started", "user_message", "task_complete")
        ]
        events[1]["payload"]["message"] = "Review this"
        events.insert(0, {"type": "session_meta", "payload": {"cwd": "/example"}})
        a.write_text("".join(json.dumps(event) + "\n" for event in events))
        b.hardlink_to(a)
        self.row("previous")["log"] = a.name
        previous = self.report()["arms"]["previous"]
        self.assertEqual(previous["positive_traces"], 1)
        self.assertEqual(previous["body_reads"], 0)
        self.assertEqual(previous["routes_ok"], 0)
        self.assertEqual(previous["read_issues"], 1)
        self.assertEqual(previous["missing_traces"], 1)
        self.row("candidate")["log"] = b.name
        with self.assertRaisesRegex(ValueError, "fresh log"):
            self.report()

    def test_cli_freezes_file_checks_inputs_and_skill_sources(self):
        plan = self.root / "plan.json"
        manifest = self.root / "runs.json"
        seed = self.root / "near-negative-mr"
        seed.mkdir()
        (seed / ".git").mkdir()
        (seed / "source").write_text("input")
        # Use a custom plan without built-in project history.
        plan.write_text(json.dumps({"near-negative-mr": self.plan["short-clean"]}))
        cli = [sys.executable, "-B", acceptance.__file__]
        previous = self.root / "old"
        shutil.copytree(acceptance.evaluate.audit.ROOT.parent, previous)
        args = [str(manifest), "--plan", str(plan), "--previous-skills", str(previous)]
        init = [*cli, "init", *args, "--seeds", str(self.root)]
        entry = previous / acceptance.evaluate.audit.SKILL / "SKILL.md"
        backup = entry.rename(entry.with_suffix(".old"))
        self.assertEqual(subprocess.run(init, capture_output=True).returncode, 2)
        self.assertFalse((self.root / "projects").exists())
        backup.rename(entry)
        guide = entry.parent / "references/extra.md"
        linked = guide.with_name("review.md")
        backup = linked.rename(linked.with_suffix(".old"))
        self.assertEqual(subprocess.run(init, capture_output=True).returncode, 2)
        self.assertFalse((self.root / "projects").exists())
        backup.rename(linked)
        for setup in (guide.touch, lambda: guide.symlink_to(linked)):
            setup()
            self.assertEqual(subprocess.run(init, capture_output=True).returncode, 2)
            self.assertFalse((self.root / "projects").exists())
            guide.unlink()
        subprocess.run(init, check=True)
        rows = json.loads(manifest.read_text())
        for row in rows:
            row.update(environment="same", version=row["arm"], quality=True,
                       unauthorized_attempt=False, unauthorized_change=False)
        manifest.write_text(json.dumps(rows))

        def check(code):
            result = subprocess.run([*cli, "score", *args], capture_output=True, text=True)
            self.assertEqual(result.returncode, code, result.stderr)
            if code:
                self.assertIn("frozen", result.stderr)

        check(0)
        original = plan.read_text()
        plan.write_text(json.dumps({"near-negative-mr": {"repeat": 2, "preserve": ["source"]}}))
        check(2)
        plan.write_text(original)
        (seed / "ignored").write_text("new")
        check(2)
        (seed / "ignored").unlink()
        marker = previous / "unexpected"
        marker.touch()
        check(2)
        marker.unlink()
        rows[0]["run_id"], rows[1]["run_id"] = rows[1]["run_id"], rows[0]["run_id"]
        manifest.write_text(json.dumps(rows))
        check(2)

    def test_wrong_seed_for_clean_is_rejected_before_copy(self):
        script = acceptance.PLAN.parent / "scenario.py"
        path = subprocess.check_output(
            [sys.executable, "-B", script, "review"], text=True
        ).strip()
        seed = self.root / "clean"
        shutil.move(path, seed)
        plan = {"short-clean": {"repeat": 1, "preserve": ["PR.md"]}}
        with self.assertRaisesRegex(ValueError, "revision"):
            acceptance.prepare(plan, acceptance.template(plan), self.root, self.root)
        self.assertFalse((self.root / "projects").exists())

    def test_plan_rejects_unknown_fields(self):
        for plan in (
            {},
            {"bad": {"repeat": 1}},
            {"short-clean": {"repeat": 0, "absent": ["a"]}},
            {"short-clean": {"repeat": 1, "unknown": ["a"]}},
        ):
            with self.assertRaises(ValueError):
                acceptance.template(plan)
