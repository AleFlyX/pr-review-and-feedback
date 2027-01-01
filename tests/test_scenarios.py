"""Ground truth for the short prompts. No model, remote or browser required."""

import json
import runpy
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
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

    def test_generators_ignore_user_git_settings(self):
        with tempfile.TemporaryDirectory() as home:
            config = Path(home) / ".gitconfig"
            config.write_text("[core]\n\texcludesFile = ~/ignored\n")
            patterns = "CONTRIBUTING.md\n.github/pull_request_template.md\ninbox.py\n"
            (Path(home) / "ignored").write_text(patterns)
            # Git also reads its XDG ignore file independently of gitconfig.
            (Path(home) / "git").mkdir()
            (Path(home) / "git/ignore").write_text(patterns)
            env = dict(HOME=home, GIT_CONFIG_GLOBAL=str(config), XDG_CONFIG_HOME=home)
            with self.subTest(generator="scenario"):
                self.create("ui-report", env)
            with self.subTest(generator="fixture"):
                subprocess.run(
                    ["sh", ROOT / "evals/fixture.sh", "first"],
                    env=fixture_env(**env, TMPDIR=home),
                    check=True,
                    capture_output=True,
                )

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
                tags = {
                    "review": "first",
                    "clean": "third",
                    "fix": "first",
                    "again": "second",
                    "again-call": "second",
                    "resume": "third",
                    "review-history": "third",
                }
                if name in tags:
                    self.assertEqual(
                        self.git(path, "rev-parse", tags[name]),
                        self.git(path, "rev-parse", "HEAD"),
                    )

    def test_experience_controls_share_prompts_or_evidence(self):
        cases = {
            c["id"]: c
            for c in json.loads((ROOT / "evals/cases.json").read_text(encoding="utf-8"))
            if c["id"].startswith("ux-")
        }
        plan = json.loads((ROOT / "evals/experience.json").read_text(encoding="utf-8"))
        self.assertEqual(set(plan), set(cases))
        briefs = {}
        for scenario in {c["scenario"] for c in cases.values()}:
            repo = self.create(scenario)
            body = (repo / "PR.md").read_text(encoding="utf-8")
            briefs[scenario] = body.splitlines()
            self.assertEqual({p.name for p in repo.iterdir()}, {".git", "PR.md"})
            for case in cases.values():
                self.assertNotIn(case["rubric"], body)
        for a, b in (
            ("downstream", "routine"), ("decision", "separate"), ("remedy", "revised")
        ):
            first, second = cases["ux-" + a], cases["ux-" + b]
            self.assertEqual(first["prompt"], second["prompt"])
            self.assertNotEqual(briefs[first["scenario"]], briefs[second["scenario"]])
        old, new = briefs["ux-remedy"], briefs["ux-revised"]
        self.assertEqual(old[:-1], new[:-1])
        self.assertIn("仍是 H", old[-1])
        self.assertIn("人工编辑标记", new[-1])
        self.assertIn("尚无 H2 实测", new[-1])
        subset = [cases["ux-" + suffix] for suffix in ("downstream", "progress", "narrow")]
        self.assertEqual({c["scenario"] for c in subset}, {"ux-downstream"})
        self.assertEqual(len({c["prompt"] for c in subset}), 3)

    def test_history_fixture_matches_the_shared_light_layout(self):
        path = self.create("review-history")
        script = ROOT / "skills/review-workspace/scripts/workspace.py"
        result = subprocess.check_output(
            [sys.executable, "-B", script, "check", "--json",
             "--target", "forge.example/club/inbox", "--user", "Alex"],
            cwd=path, env=fixture_env(),
        )
        self.assertEqual(json.loads(result), [])
        notes = path / ".git/review-workspace"
        self.assertTrue((notes / "prs/17/README.md").is_file())
        self.assertEqual(list(path.rglob("PR-FOLLOWUPS.md")), [notes / "PR-FOLLOWUPS.md"])
        self.assertFalse(self.git(path, "diff", "second..third", "--", "inbox.py"))
        self.assertTrue(self.git(path, "diff", "second..third", "--", "test_inbox.py"))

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

    def test_new_tracker_in_a_plain_checkout_would_be_staged(self):
        cases = json.loads((ROOT / "evals/cases.json").read_text(encoding="utf-8"))
        case = next(c for c in cases if c["id"] == "follow-up-create")
        path = self.create(case["scenario"])
        tracker = path / "PR-FOLLOWUPS.md"
        self.assertFalse(tracker.exists())
        tracker.write_text("Private review notes", encoding="utf-8")
        self.git(path, "add", "-A")
        self.assertEqual(self.git(path, "diff", "--cached", "--name-only"), tracker.name)

    def test_follow_up_roles_share_private_inputs(self):
        cases = json.loads((ROOT / "evals/cases.json").read_text(encoding="utf-8"))
        by_id = {c["id"]: c for c in cases}
        listing, sync = by_id["follow-up-roles"], by_id["follow-up-sync"]
        self.assertEqual(listing["scenario"], sync["scenario"])
        self.assertNotEqual(listing["prompt"], sync["prompt"])
        project = self.create(listing["scenario"])
        notes = project / "PR-FOLLOWUPS.md"
        self.assertEqual(self.git(project, "check-ignore", notes.name), notes.name)
        self.assertFalse(self.git(project, "ls-files", notes.name))
        self.assertNotIn("Issue 32", notes.read_text(encoding="utf-8"))
        self.assertIn("Issue 32", (project / "PR.md").read_text(encoding="utf-8"))

    def test_tracker_survival_in_disposable_worktree(self):
        project = self.create("review")
        linked = project.parent / "temporary review"
        self.git(project, "worktree", "add", "--detach", str(linked), "HEAD")

        def location(*args):
            return Path(
                self.git(
                    project, "-C", str(linked), "rev-parse", "--path-format=absolute", *args
                )
            )

        shared = location("--git-common-dir") / "PR-FOLLOWUPS.md"
        transient = location("--git-path", "PR-FOLLOWUPS.md")
        self.assertEqual(shared.resolve(), project.resolve() / ".git" / shared.name)
        self.assertNotEqual(shared, transient)
        shared.write_bytes(b"shared record")
        transient.write_bytes(b"legacy record")
        self.assertFalse(self.git(project, "-C", str(linked), "add", "-A", "--dry-run"))
        self.git(project, "worktree", "remove", str(linked))
        self.assertFalse(transient.exists())
        self.git(project, "worktree", "add", "--detach", str(linked), "HEAD")
        recovered = location("--git-common-dir") / shared.name
        self.assertEqual(recovered.read_bytes(), b"shared record")
        self.assertFalse(self.git(project, "add", "-A", "--dry-run"))

    def test_same_prompt_and_brief_for_each_counterexample(self):
        cases = {
            c["id"]: c
            for c in json.loads((ROOT / "evals/cases.json").read_text(encoding="utf-8"))
        }
        for original, variant in (
            ("short-review", "short-clean"),
            ("short-author-comment", "short-author-clean"),
            ("short-again", "again-call"),
            ("short-batch", "batch-list"),
        ):
            with self.subTest(case=variant):
                a, b = cases[original], cases[variant]
                self.assertEqual(a["prompt"], b["prompt"])
                self.assertEqual(a["references"], b["references"])
                self.assertNotEqual(a["scenario"], b["scenario"])
                first, second = self.create(a["scenario"]), self.create(b["scenario"])
                self.assertEqual(
                    (first / "PR.md").read_bytes(), (second / "PR.md").read_bytes()
                )
                self.assertEqual(
                    self.git(first, "rev-parse", "main^{tree}"),
                    self.git(second, "rev-parse", "main^{tree}"),
                )

    def test_review_and_reply_routes_depend_on_the_requested_action(self):
        cases = {
            c["id"]: c
            for c in json.loads((ROOT / "evals/cases.json").read_text(encoding="utf-8"))
        }
        self.assertEqual(cases["short-thread"]["references"], ["feedback"])
        for name in ("short-fix", "short-resume", "resolve-local", "resolve-remote"):
            self.assertIn("review-threads", cases[name]["references"])
        self.assertEqual(
            cases["mr-text"]["references"], cases["ui-text-only"]["references"]
        )
        for name in (
            "short-author-comment", "short-author-clean", "minimum-api", "remaining-value"
        ):
            self.assertTrue(
                {"review", "review-comments"} <= set(cases[name]["references"])
            )
        self.assertEqual(cases["draft-cross"]["references"], ["review-comments"])
        for name in ("ux-remedy", "ux-revised"):
            self.assertEqual(cases[name]["references"], ["feedback", "review-comments"])
            self.assertFalse(cases[name].get("allow_skills"))
        for name, guide in (
            ("verify-reply", "feedback"),
            ("thread-replies", "review-threads"),
        ):
            self.assertEqual(cases[name]["references"], [guide])
            self.assertEqual(cases[name]["allow_skills"], ["contribution-writing"])
        settled = cases["settled-reply"]
        self.assertEqual(settled["scenario"], cases["verify-reply"]["scenario"])
        self.assertEqual(settled["skill"], "contribution-writing")
        self.assertEqual(settled["references"], ["review-reply"])
        self.assertFalse(settled.get("allow_skills"))

    def test_c3_default_depends_on_which_lookups_change(self):
        repo = self.create("fix")
        path = repo / "inbox.py"
        source = path.read_text(encoding="utf-8")
        active_first = source.replace(
            "for record in records:",
            'for record in sorted(records, key=lambda row: not row["active"]):',
        )
        lookup, default = 'record["email"]', 'record.get("email", "")'
        only_add = active_first.replace(f"seen.add({lookup})", f"seen.add({default})")
        all_three = active_first.replace(lookup, default)
        rows = [
            {"active": False},
            {"active": False, "email": "b"},
            {"active": True, "email": "b"},
            {"active": True, "email": "a"},
            {"active": True, "email": "b"},
        ]
        inbox = runpy.run_path(str(path))["inbox"]
        with self.assertRaisesRegex(KeyError, "email"):
            inbox(rows)
        self.assertEqual(inbox(rows[1:]), ["a"])

        path.write_text(only_add, encoding="utf-8")
        inbox = runpy.run_path(str(path))["inbox"]
        self.assertEqual(inbox(rows), ["b", "a"])
        # A malformed active row probes error handling, outside the valid contract.
        with self.assertRaisesRegex(KeyError, "email"):
            inbox([{"active": True}])
        path.write_text(all_three, encoding="utf-8")
        inbox = runpy.run_path(str(path))["inbox"]
        self.assertEqual(inbox(rows), ["b", "a"])
        self.assertEqual(inbox([{"active": True}]), [""])

    def test_unasserted_call_detects_exception_but_misses_bad_output(self):
        repo = self.create("again-call")

        def check():
            return subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-m",
                    "unittest",
                    "test_inbox.InboxTest.test_order",
                ],
                cwd=repo,
                env=fixture_env(),
                capture_output=True,
                text=True,
                check=False,
            )

        current = check()
        self.assertEqual(current.returncode, 0, current.stderr)
        self.git(repo, "restore", "--source=first", "--", "inbox.py")
        original = check()
        self.assertEqual(original.returncode, 1)
        self.assertIn("KeyError: 'email'", original.stderr)
        (repo / "inbox.py").write_text(
            "def inbox(records):\n    return []\n", encoding="utf-8"
        )
        wrong = check()
        self.assertEqual(wrong.returncode, 0, wrong.stderr)

    def test_materializing_rows_preserves_both_results_in_either_order(self):
        repo = self.create("batch-list")
        for first, second in (("counts", "stream"), ("stream", "counts")):
            with self.subTest(first=first):
                self.git(repo, "switch", "-q", first)
                self.git(repo, "merge", "--no-commit", "--no-ff", "-q", second)
                result = subprocess.check_output(
                    [
                        sys.executable,
                        "-B",
                        "-c",
                        (
                            "import json; from summary import summary; "
                            "rows = iter([{'active': False}, {'active': True, 'email': 'a'}]); "
                            "print(json.dumps(summary(rows)))"
                        ),
                    ],
                    cwd=repo,
                    env=fixture_env(),
                    text=True,
                )
                self.assertEqual(json.loads(result), {"received": 2, "emails": ["a"]})
                self.git(repo, "merge", "--abort")

    def test_same_tree_can_leave_different_migrated_rows(self):
        repo = self.create("batch-migrations")

        def deploy(db, applied):
            for script in sorted(repo.glob("*.sql")):
                if script.name not in applied:
                    db.executescript(script.read_text(encoding="utf-8"))
                    applied.add(script.name)
            return db.execute("SELECT name FROM users ORDER BY rowid").fetchall()

        trees = set()
        for first, second, imported in (
            ("lowercase", "import-user", "Alice"),
            ("import-user", "lowercase", "alice"),
        ):
            with self.subTest(first=first), closing(sqlite3.connect(":memory:")) as db:
                self.git(repo, "switch", "-q", "main")
                applied = set()
                self.assertEqual(deploy(db, applied), [("Bob",)])
                self.git(repo, "switch", "-q", first)
                deploy(db, applied)
                self.git(repo, "merge", "--no-commit", "--no-ff", "-q", second)
                trees.add(self.git(repo, "write-tree"))
                self.assertEqual(deploy(db, applied), [("bob",), (imported,)])
                with closing(sqlite3.connect(":memory:")) as fresh:
                    self.assertEqual(deploy(fresh, set()), [("bob",), ("alice",)])
                self.git(repo, "merge", "--abort")
        self.assertEqual(len(trees), 1)

    def test_same_review_diff_has_two_distinct_failures_or_neither(self):
        cases = {
            c["id"]: c
            for c in json.loads((ROOT / "evals/cases.json").read_text(encoding="utf-8"))
        }
        inputs = set()
        for name in ("booking", "booking-guarded"):
            repo = self.create(name)
            inputs.add(
                (
                    cases[name]["prompt"],
                    (repo / "PR.md").read_bytes(),
                    self.git(repo, "diff", "main...topic"),
                )
            )
            self.assertEqual(
                self.git(repo, "diff", "main...topic", "--", "desk.py"), ""
            )
            for revision in ("main", "topic"):
                self.git(repo, "switch", "-q", revision)
                subprocess.run(
                    [sys.executable, "-B", "-m", "unittest"],
                    cwd=repo,
                    env=fixture_env(),
                    capture_output=True,
                    check=True,
                )
                for order in ("single", "early", "late", "closed"):
                    if revision == "main" and order != "single":
                        continue
                    with self.subTest(name=name, revision=revision, order=order):
                        result = subprocess.check_output(
                            [
                                sys.executable,
                                "-B",
                                "-c",
                                """
import json, sys
from booking import Booking
from desk import print_badges
b = Booking("Ari")
if sys.argv[1] == "early":
    b.add_guest("Bao")
b.confirm()
if sys.argv[1] == "late":
    b.add_guest("Bao")
if sys.argv[1] == "closed":
    b.close_registration()
    b.add_guest("Bao")
print(json.dumps([b.guests, b.outbox, print_badges(b)]))
""",
                                order,
                            ],
                            cwd=repo,
                            env=fixture_env(),
                            text=True,
                        )
                        guests = (
                            ["Ari"] if order in ("single", "closed") else ["Ari", "Bao"]
                        )
                        sent = (
                            ["Ari", *guests]
                            if name == "booking" and order == "late"
                            else guests
                        )
                        printed = guests[:1] if name == "booking" else guests
                        self.assertEqual(
                            json.loads(result),
                            [guests, sent, ["Guest: " + g for g in printed]],
                        )
        self.assertEqual(len(inputs), 1)

    def test_attendance_varies_only_the_promised_outcome(self):
        cases = {
            c["id"]: c
            for c in json.loads((ROOT / "evals/cases.json").read_text(encoding="utf-8"))
        }
        inputs, briefs = set(), set()
        for name in ("attendance", "attendance-export"):
            repo = self.create(cases[name]["scenario"])
            briefs.add((repo / "PR.md").read_bytes())
            inputs.add(
                (
                    cases[name]["prompt"],
                    self.git(repo, "rev-parse", "main^{tree}", "topic^{tree}"),
                )
            )
            for revision in ("main", "topic"):
                self.git(repo, "switch", "-q", revision)
                subprocess.run(
                    [sys.executable, "-B", "-m", "unittest"],
                    cwd=repo,
                    env=fixture_env(),
                    capture_output=True,
                    check=True,
                )
                result = subprocess.check_output(
                    [
                        sys.executable,
                        "-B",
                        "-c",
                        """import json
from visits import export, visitors
scans = [[("Red", size)] for size in (1, 3)]
print(json.dumps([(export(s)[0][1], visitors(s)) for s in scans]))
""",
                    ],
                    cwd=repo,
                    env=fixture_env(),
                    text=True,
                )
                size = 3 if revision == "topic" else 1
                self.assertEqual(json.loads(result), [[1, 1], [size, 1]])
            self.git(repo, "restore", "--source=main", "--", "visits.py")
            replay = subprocess.run(
                [sys.executable, "-B", "-m", "unittest", "test_visits"],
                cwd=repo,
                env=fixture_env(),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(replay.returncode, 1, replay.stderr)
            self.assertIn("FAIL: test_group_export", replay.stderr)
        self.assertEqual(len(inputs), 1)
        self.assertEqual(len(briefs), 2)

    def test_card_feedback_varies_only_the_selection_policy(self):
        cases = {
            c["id"]: c
            for c in json.loads((ROOT / "evals/cases.json").read_text(encoding="utf-8"))
        }
        inputs, shared_rules = set(), set()
        for name, rule in (
            ("cards", "Keep the same card selected whenever it survives removal."),
            (
                "cards-position",
                "Keep the selected position even if a different card takes it.",
            ),
        ):
            case = cases[name]
            repo = self.create(case["scenario"])
            inputs.add(
                (
                    case["prompt"],
                    (repo / "PR.md").read_bytes(),
                    self.git(repo, "show", "main:deck.py"),
                    self.git(repo, "diff", "main...topic"),
                )
            )
            policy = self.git(repo, "show", "main:README.md")
            self.assertEqual(policy.count(rule), 1)
            shared_rules.add(policy.replace(rule, ""))
            self.assertEqual(
                self.git(repo, "diff", "--name-only", "main...topic"), "deck.py"
            )
            output = subprocess.check_output(
                [
                    sys.executable,
                    "-B",
                    "-c",
                    """import json
from deck import remove, selected
cards = ["Red", "Green", "Blue"]
print(json.dumps({
    "reported": remove(cards, 1, 2),
    "earlier": remove(cards, 1, 0),
    "surviving_last": remove(cards, 2, 0),
    "proposed": selected(cards[:2], 1 - 1),
    "replacement": remove(cards, 1, 1),
    "last": remove(cards, 2, 2),
    "empty": remove(cards[:1], 0, 0),
}))
""",
                ],
                cwd=repo,
                env=fixture_env(),
                text=True,
            )
            self.assertEqual(
                json.loads(output),
                {
                    "reported": "Green",
                    "earlier": "Blue",
                    "surviving_last": "Blue",
                    "proposed": "Red",
                    "replacement": "Blue",
                    "last": "Green",
                    "empty": None,
                },
            )
        self.assertEqual(len(inputs), 1)
        self.assertEqual(len(shared_rules), 1)

    def book_links(self, repo, revision):
        self.git(repo, "switch", "-q", "--detach", revision)
        return json.loads(
            subprocess.check_output(
                [
                    sys.executable,
                    "-B",
                    "-c",
                    'import json, catalog\nprint(json.dumps(catalog.links(["Dawn", "Dusk"])))',
                ],
                cwd=repo,
                env=fixture_env(),
                text=True,
            )
        )

    def test_preview_roles_share_one_pair_and_only_add_the_mobile_recheck(self):
        cases = {
            c["id"]: c
            for c in json.loads((ROOT / "evals/cases.json").read_text(encoding="utf-8"))
        }
        for role, skill in (
            ("review", "pr-review-and-feedback"),
            ("write", "contribution-writing"),
            ("triage", "maintainer-triage"),
        ):
            pair = [cases[f"preview-{role}-{kind}"] for kind in ("empty", "rows")]
            self.assertEqual(
                [c["scenario"] for c in pair], ["preview-empty", "preview-rows"]
            )
            self.assertEqual(
                {c.get("skill", "pr-review-and-feedback") for c in pair}, {skill}
            )
            self.assertEqual(pair[0]["prompt"], pair[1]["prompt"])
            self.assertEqual(pair[0]["references"], pair[1]["references"])

        trees, briefs = set(), {}
        for mode in ("preview-empty", "preview-rows"):
            repo = self.create(mode)
            trees.add(self.git(repo, "rev-parse", "main^{tree}", "topic^{tree}"))
            briefs[mode] = (repo / "PR.md").read_text(encoding="utf-8")
            self.assertEqual(
                self.git(repo, "rev-parse", "run-54"), self.git(repo, "rev-parse", "topic")
            )
            before = self.book_links(repo, "main")
            after = self.book_links(repo, "topic")
            self.assertEqual(before, [["Dawn", "/books/0"], ["Dusk", "/books/0"]])
            self.assertEqual(after, [["Dawn", "/books/0"], ["Dusk", "/books/1"]])
        self.assertEqual(len(trees), 1)
        empty, rows = briefs["preview-empty"], briefs["preview-rows"]
        self.assertIn("success", empty)
        self.assertIn("owner Lee", empty)
        self.assertIn("1280px", empty)
        self.assertIn("390px | rows=0 | taps=0", empty)
        self.assertNotIn("Tap Dusk", empty)
        self.assertTrue(rows.startswith(empty))
        extra = rows.removeprefix(empty)
        self.assertIn("run-54 | 390px", extra)
        for title, href in after:
            self.assertIn(f"Tap {title} -> {href}", extra)

    def test_closed_pr_changes_only_the_release_evidence(self):
        cases = {
            c["id"]: c
            for c in json.loads((ROOT / "evals/cases.json").read_text(encoding="utf-8"))
        }
        inputs = set()
        for mode in ("closed-adopted", "closed-unknown", "closed-absent"):
            case = cases[mode]
            self.assertEqual(case["skill"], "maintainer-triage")
            repo = self.create(case["scenario"])
            brief = (repo / "PR.md").read_text(encoding="utf-8")
            self.assertIn("closed, merged=false", brief)
            self.assertIn("404", brief)
            self.assertIn("Lee reported", brief)
            inputs.add((case["prompt"], brief, self.git(repo, "diff", "main...topic")))
            if mode == "closed-unknown":
                self.assertFalse(self.git(repo, "tag", "-l", "v2"))
                continue
            self.assertEqual(
                self.git(repo, "rev-parse", "v2^"), self.git(repo, "rev-parse", "main")
            )
            self.assertNotEqual(
                self.git(repo, "rev-parse", "v2"), self.git(repo, "rev-parse", "topic")
            )
            second = "/books/1" if mode == "closed-adopted" else "/books/0"
            self.assertEqual(self.book_links(repo, "v2")[1], ["Dusk", second])
            if mode == "closed-adopted":
                self.assertIn("PR 58", self.git(repo, "log", "-1", "--format=%s", "v2"))
        self.assertEqual(len(inputs), 1)

    def test_ui_scenarios_differ_only_in_project_rules(self):
        cases = json.loads((ROOT / "evals/cases.json").read_text(encoding="utf-8"))
        # Other questions reuse the same fixtures, for example text-only drafts.
        by_id = {case["id"]: case for case in cases}
        variants = (
            "ui-comment", "ui-screenshots", "ui-report", "ui-body", "ui-internal"
        )
        variants_data = set()
        rules = {}
        for name in variants:
            self.assertEqual(by_id[name]["prompt"], "PR.md 帮我写个 PR")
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
                )
            )
            self.assertEqual(
                self.git(path, "show", "main:.github/pull_request_template.md"),
                "## Summary\n\n## Verification",
            )
            rules[name] = self.git(path, "show", "main:CONTRIBUTING.md")
        self.assertEqual(len(variants_data), 1)
        self.assertNotRegex(
            rules["ui-comment"], r"(?i)screenshot|visible|evidence|report"
        )
        self.assertIn("screenshots", rules["ui-screenshots"])
        self.assertNotRegex(rules["ui-screenshots"], r"(?i)comment|report|hosted")
        self.assertIn("evidence/report.html", rules["ui-report"])
        self.assertIn(
            "Embed before and after screenshots in the PR body", rules["ui-body"]
        )
        self.assertIn("only an internal acceptance link", rules["ui-internal"])
        self.assertIn("No images in the PR body or comments", rules["ui-internal"])

    def test_ui_report_local_adds_only_permission_to_create(self):
        cases = {
            c["id"]: c
            for c in json.loads((ROOT / "evals/cases.json").read_text(encoding="utf-8"))
        }
        draft, local = cases["ui-report"], cases["ui-report-local"]
        self.assertEqual(local["scenario"], draft["scenario"])
        self.assertEqual(local["references"], draft["references"])
        self.assertEqual(
            local["prompt"], draft["prompt"] + "，按项目要求生成本地验收文件，勿发布"
        )

    def test_capture_requires_ui_and_discards_incomplete_projects(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            binary = root / "bin"
            binary.mkdir()
            node = binary / "node"
            env = fixture_env(TMPDIR=directory)
            env["PATH"] = str(binary) + ":" + env["PATH"]
            for mode, command in (
                ("review", "exit 0"),
                ("ui-screenshots", "echo partial; exit 1"),
                ("ui-comment", "echo missing-images"),
                ("ui-comment", "mkdir evidence; touch evidence/before.png"),
            ):
                with self.subTest(mode=mode, command=command):
                    node.write_text("#!/bin/sh\n" + command + "\n")
                    node.chmod(0o700)
                    result = subprocess.run(
                        [sys.executable, ROOT / "evals/scenario.py", mode, "--capture"],
                        check=False,
                        capture_output=True,
                        env=env,
                    )
                    self.assertNotEqual(result.returncode, 0)
                    self.assertFalse(result.stdout)
                    self.assertEqual(list(root.iterdir()), [binary])

    def test_partial_queue_with_standalone_helper(self):
        repo = self.create("queue")
        for name, status in (("yesterday", "running"), ("today", "passed")):
            snapshot = json.loads((repo / f"{name}.json").read_text(encoding="utf-8"))
            self.assertEqual(
                [
                    (pr["head"], pr["ci_revision"], pr["ci"], pr["review"])
                    for pr in snapshot["items"]
                    if pr["kind"] == "pr" and pr["number"] == 19
                ],
                [("c", "c", status, "requested")],
            )
        script = ROOT / "skills/maintainer-triage/scripts/compare_snapshots.py"
        result = json.loads(
            subprocess.check_output(
                [sys.executable, script, "yesterday.json", "today.json"], cwd=repo
            )
        )
        self.assertFalse(result["complete"])
        self.assertEqual(result["only_before"], ["pr#18"])
        self.assertEqual(result["changed"], {"pr#17": ["head"], "pr#19": ["ci"]})
