import json
import os
import signal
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

SCRIPT = Path(__file__).resolve().parents[1] / "skills/pr-review-and-feedback/scripts/workspace.py"
INIT = ("init", "--target", "github.com/example/project", "--user", "alex")


class ReviewWorkspaceTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.repo = self.root / "示例 project"
        subprocess.run(["git", "init", "-q", self.repo], env=fixture_env(), check=True)
        fixture_git(self.repo, "-c", "user.name=test", "-c", "user.email=test@example.org",
                    "commit", "-qm", "start", "--allow-empty")
        self.linked = self.root / "linked"
        fixture_git(self.repo, "worktree", "add", "-q", "--detach", str(self.linked))
        self.common = self.repo / ".git"
        self.notes = self.common / "review-workspace"
        self.tracker = self.notes / "PR-FOLLOWUPS.md"

    def run_helper(self, *args, cwd=None, success=True, **env):
        result = subprocess.run(
            [sys.executable, "-B", SCRIPT, *args], cwd=cwd or self.repo,
            capture_output=True, encoding="utf-8", env=fixture_env(**env),
        )
        self.assertEqual(result.returncode == 0, success, result)
        return result.stdout

    def files(self):
        return {p.relative_to(self.root): p.read_bytes() if p.is_file() else None
                for p in self.root.rglob("*")}

    def test_preview_does_not_write_and_mute_is_explicit(self):
        before = self.files()
        self.assertIn(str(self.tracker), self.run_helper("status", cwd=self.linked))
        self.assertEqual(self.files(), before)
        self.run_helper("mute", cwd=self.linked)
        marker = self.common / "review-workspace.skip"
        self.assertEqual(self.files(), {**before, marker.relative_to(self.root): b""})
        self.assertIn(str(marker), self.run_helper("status"))
        self.run_helper("mute")
        self.assertFalse(self.notes.exists())
        self.run_helper(*INIT)
        self.assertIn(str(self.tracker), self.run_helper("status"))

    def test_shared_across_worktrees_outlives_checkout_and_preserves_notes(self):
        before = self.files()
        self.run_helper(*INIT, cwd=self.linked, GIT_DIR=str(self.root / "other"))
        self.assertEqual(set(self.files()) - set(before), {
            p.relative_to(self.root) for p in
            (self.notes, self.tracker, self.notes / "prs", self.notes / "issues")
        })
        self.assertIn("github.com/example/project", self.tracker.read_text())
        self.assertIn("@alex", self.tracker.read_text())
        self.tracker.write_text("human notes", encoding="utf-8")
        fixture_git(self.repo, "worktree", "remove", str(self.linked))
        before = self.files()
        self.run_helper(*INIT)
        self.assertEqual(self.files(), before)
        fixture_git(self.repo, "add", "-A")
        self.assertEqual(fixture_git(self.repo, "diff", "--cached", "--name-only"), b"")

    def test_detect_existing_tracker_in_main_or_legacy_metadata(self):
        old = next((self.common / "worktrees").iterdir())
        for location in (self.common, self.repo, old):
            with self.subTest(location=location):
                tracker = location / "PR-FOLLOWUPS.md"
                tracker.write_text("private", encoding="utf-8")
                before = self.files()
                self.assertIn(str(tracker), self.run_helper("status", cwd=self.linked))
                self.run_helper(*INIT, cwd=self.linked, success=False)
                self.assertEqual(self.files(), before)
                tracker.unlink()

    def test_main_finds_ignored_tracker_in_another_linked_tree(self):
        existing = self.linked / "PR-FOLLOWUPS.md"
        (self.common / "info/exclude").write_text("/PR-FOLLOWUPS.md\n")
        existing.write_text("keep my note")
        before = self.files()
        self.assertIn(str(existing), self.run_helper("startup"))
        self.run_helper(*INIT, success=False)
        self.assertEqual(before, self.files())

    def test_invalid_context_cannot_initialize_enclosing_checkout(self):
        # TMPDIR itself may be in a real checkout. Model that with our own
        # outer repository and stop Git discovery at a missing gitdir.
        invalid = self.repo / "invalid checkout"
        invalid.mkdir()
        (invalid / ".git").write_text("gitdir: missing-metadata\n", encoding="utf-8")
        probe = subprocess.run(
            ["git", "rev-parse", "--git-dir"], cwd=invalid, env=fixture_env(), capture_output=True,
        )
        self.assertNotEqual(probe.returncode, 0)
        before = self.files()
        self.run_helper(*INIT, cwd=invalid, success=False)
        self.assertEqual(self.files(), before)

    def test_no_write_on_ambiguous_directory_or_invalid_identity(self):
        self.run_helper(*INIT[:-1], "a\nb", success=False)
        self.notes.mkdir()
        before = self.files()
        self.run_helper(*INIT, success=False)
        self.assertEqual(self.files(), before)

    def test_redirected_git_file_cannot_initialize_a_different_clone(self):
        other = self.root / "unexpected"
        other.mkdir()
        (other / ".git").write_text(f"gitdir: {self.common}\n", encoding="utf-8")
        self.run_helper(*INIT, cwd=other, success=False)
        self.assertFalse(self.notes.exists())

    def test_full_layout_shared_from_linked_checkout(self):
        root = self.root / "private workspace"
        root.mkdir()
        repo = root / "project"
        subprocess.run(["git", "clone", "-q", "--local", self.repo, repo],
                       env=fixture_env(), check=True)
        linked = self.root / "second checkout"
        fixture_git(repo, "worktree", "add", "-q", "--detach", str(linked))
        before = self.files()
        self.assertIn(str(root), self.run_helper("status", cwd=linked))
        self.assertEqual(self.files(), before)
        full = (*INIT, "--layout", "full", "--root", str(root))
        self.run_helper(*full, cwd=linked)
        tracker = root / "PR-FOLLOWUPS.md"
        self.assertIn("@alex", tracker.read_text())
        self.assertIn(str(tracker), self.run_helper("status", cwd=repo))
        self.assertTrue((root / "AGENTS.md").is_file())
        records = root / "maintenance"
        self.assertTrue((records / "decisions/README.md").is_file())
        self.assertEqual((records / "templates/adr.md").read_bytes(),
                         (SCRIPT.parents[1] / "assets/templates/adr.md").read_bytes())
        for folder in ("prs", "issues/drafts", "topics", "decisions/adr", "reports"):
            self.assertEqual(list((records / folder).iterdir()), [])
        for folder in ("worktrees/review", "worktrees/development", "worktrees/integration",
                       ".cache/github/issues", ".cache/github/pulls", ".dtmp/logs",
                       ".dtmp/builds", ".dtmp/environments", ".dtmp/scratch"):
            self.assertEqual(list((root / folder).iterdir()), [])
        self.assertEqual(fixture_git(repo, "status", "--porcelain"), b"")
        tracker.write_text("human note")
        before = self.files()
        self.run_helper(*full, cwd=repo, success=False)
        self.run_helper(*INIT, cwd=linked, success=False)
        self.assertEqual(self.files(), before)

    def test_full_requires_dedicated_confirmed_parent(self):
        (self.root / "AGENTS.md").write_text("personal instructions")
        before = self.files()
        for extra in ([], ["--root", str(self.repo)], ["--root", str(self.root)]):
            self.run_helper(*INIT, "--layout", "full", *extra, success=False)
        self.assertEqual(self.files(), before)

    def test_full_clone_named_maintenance_cannot_collect_private_records(self):
        root = self.root / "dedicated"
        root.mkdir()
        clone = root / "maintenance"
        subprocess.run(["git", "init", "-q", clone], check=True, env=fixture_env())
        before = self.files()
        self.assertIn("Full unavailable", self.run_helper("startup", cwd=clone))
        self.run_helper(*INIT, "--layout", "full", "--root", str(root), cwd=clone,
                        success=False)
        self.assertEqual(self.files(), before)
        self.assertFalse(fixture_git(clone, "add", "-A", "--dry-run"))

    def test_full_rejects_clean_parent_inside_an_outer_checkout(self):
        root = self.repo / "nested"
        root.mkdir()
        inner = root / "inner"
        subprocess.run(["git", "init", "-q", inner], env=fixture_env(), check=True)
        before = self.files()
        self.run_helper(*INIT, "--layout", "full", "--root", str(root),
                        cwd=inner, success=False)
        self.assertEqual(self.files(), before)

    def test_parent_tracker_blocks_duplicate_in_linked_checkout(self):
        existing = self.root / "PR-FOLLOWUPS.md"
        existing.write_text("private")
        before = self.files()
        self.assertIn(str(existing), self.run_helper("status", cwd=self.linked))
        self.run_helper(*INIT, cwd=self.linked, success=False)
        self.assertEqual(self.files(), before)

    def test_never_populate_a_redirected_workspace(self):
        destination = self.root / "elsewhere"
        destination.mkdir()
        try:
            self.notes.symlink_to(destination, target_is_directory=True)
        except OSError as exc:
            self.skipTest(str(exc))
        self.run_helper(*INIT, success=False)
        self.assertEqual(list(destination.iterdir()), [])

    def adopt(self):
        (self.root / "AGENTS.md").write_text("private workflow")
        (self.root / "PR-FOLLOWUPS.md").write_text(
            "[alex](https://github.com/alex) [project](https://github.com/example/project)")
        (self.root / ".dtmp").mkdir()
        (self.root / ".dtmp/report.md").write_text("old review")
        return ("adopt", *INIT[1:], "--root", str(self.root))

    def test_adoption_is_additive_and_repeatable(self):
        args = self.adopt()
        before = self.files()
        self.run_helper("startup", cwd=self.linked)
        self.assertEqual(before, self.files())
        self.run_helper(*args, cwd=self.linked)
        full = self.files()
        for path, data in before.items():
            self.assertEqual(data, full[path])
        self.assertEqual(len(list((self.root / "maintenance/templates").glob("*.md"))), 9)
        self.run_helper(*args)
        self.assertEqual(self.run_helper("check", "--json", cwd=self.linked).strip(), "[]")
        self.assertEqual(full, self.files())

    def test_no_adoption_on_wrong_account(self):
        args = self.adopt()
        wrong = tuple("steve" if s == "alex" else s for s in args)
        before = self.files()
        self.run_helper(*wrong, success=False)
        self.assertEqual(before, self.files())

    def test_no_adoption_on_redirect(self):
        args = self.adopt()
        try:
            (self.root / "maintenance").symlink_to(self.repo, target_is_directory=True)
        except OSError as exc:
            if getattr(exc, "winerror", None) != 1314:  # Missing symlink privilege.
                raise
            self.skipTest(str(exc))
        self.run_helper(*args, success=False)
        self.assertFalse((self.repo / "issues").exists())

    def test_redirected_output_preserves_unicode_paths_with_legacy_encoding(self):
        encoding = {"PYTHONUTF8": "0", "PYTHONIOENCODING": "cp1252"}
        self.assertIn(str(self.tracker), self.run_helper(*INIT, **encoding))
        self.assertTrue(self.tracker.is_file())
        self.tracker.unlink()
        failed = subprocess.run(
            [sys.executable, "-B", SCRIPT, "status"], cwd=self.repo,
            env=fixture_env(**encoding), capture_output=True, encoding="utf-8",
        )
        self.assertEqual(failed.returncode, 2)
        self.assertIn(str(self.notes), failed.stderr)

    def test_adopt_preserves_decision_index_line_endings(self):
        args = self.adopt()
        template = self.root / "maintenance/templates/decision-index.md"
        template.parent.mkdir(parents=True)
        data = "# 本地决策\r\n\r\nPrivate record\r\n".encode("utf-8")
        template.write_bytes(data)
        self.run_helper(*args, cwd=self.linked)
        self.assertEqual((self.root / "maintenance/decisions/README.md").read_bytes(), data)

    def test_owner_and_reviewers_cannot_substitute_for_tracker_identity(self):
        args = ("adopt", "--root", str(self.root), "--target", "github.com/alex/project",
                "--user", "alex")
        tracker = self.root / "PR-FOLLOWUPS.md"
        for heading in ("`github.com/alex/project` · @steve",
                        "[alex](https://github.com/steve) [p](https://github.com/alex/project)",
                        "`github.com/alex/project-2` · @alex", "Legacy personal notes"):
            tracker.write_text(f"# PR follow-ups\n\n{heading}\n\nReviewed by alex")
            before = self.files()
            self.run_helper(*args, success=False)
            self.assertEqual(before, self.files())
        tracker.write_text("# PR follow-ups\n\n`github.com/alex/project` · @alex\n")
        self.run_helper(*args)

    def test_target_is_upstream_not_fork_or_worktree(self):
        fixture_git(self.repo, "remote", "add", "origin", "git@github.com:alex/project.git")
        fixture_git(self.repo, "remote", "add", "upstream", "https://github.com/example/project")
        self.run_helper(*INIT, cwd=self.linked)
        scope = INIT[1:]
        args = ("upgrade", "--json", "--only", "pr.md")
        preview = json.loads(self.run_helper(*args, *scope))["preview"]
        before = self.files()
        for target, user in [("github.com/alex/project", "alex"),
                             ("other.example/example/project", "alex"),
                             ("github.com/example/project", "bob")]:
            wrong = ("--target", target, "--user", user)
            self.run_helper("init", *wrong, success=False)
            self.run_helper("check", *wrong, success=False)
            self.run_helper(*args, *wrong, "--apply", preview, cwd=self.linked, success=False)
        self.assertEqual(before, self.files())
        self.assertEqual(json.loads(self.run_helper("check", "--json", *scope)), [])
        self.run_helper(*args, *scope, "--apply", preview, cwd=self.linked)
        self.assertTrue((self.notes / "templates/pr.md").is_file())

    def test_preview_follows_identity_without_hashing_review_notes(self):
        self.run_helper(*INIT)
        args = ("upgrade", "--json", "--only", "pr.md")
        preview = json.loads(self.run_helper(*args, cwd=self.linked))["preview"]
        orig = self.tracker.read_text()
        for new in [orig.replace("/example/", "/alex/"), orig.replace("@alex", "@bob")]:
            self.tracker.write_text(new)
            before = self.files()
            self.run_helper(*args, "--apply", preview, success=False)
            self.assertEqual(before, self.files())
        self.tracker.write_text(orig + "\n## PR #12\nReviewed by @bob in another project\n")
        self.run_helper(*args, "--apply", preview)
        self.assertTrue((self.notes / "templates/pr.md").is_file())

    def test_conflicting_identity_headers_block_adoption_and_upgrade(self):
        args = self.adopt()
        tracker = self.root / "PR-FOLLOWUPS.md"
        header = tracker.read_text()
        for other in ("`github.com/example/other` · @alex", "`github.com/example/project` · @bob"):
            tracker.write_text(f"{header}\n\n{other}\n")
            before = self.files()
            self.run_helper(*args, success=False)
            self.assertEqual(before, self.files())
        tracker.write_text(header + "\n\n## PR #9\n`github.com/alex/other` · @bob\n")
        self.run_helper(*args)
        tracker.write_text(header + "\n`github.com/alex/other` · @bob\n")
        before = self.files()
        self.run_helper("upgrade", success=False)
        self.assertEqual(before, self.files())

    def test_local_instructions_and_tracker_must_agree_before_writes(self):
        adopt = self.adopt()
        self.run_helper(*adopt)
        templates = self.root / "maintenance/templates"
        (templates / "pr.md").unlink()
        rules = self.root / "AGENTS.md"
        rules.write_text("# Private review workspace\n\n`github.com/Example/Project` · @Alex\n")
        args = ("upgrade", "--json", *INIT[1:])
        token = json.loads(self.run_helper(*args))["preview"]
        rules.write_text(rules.read_text().replace("Example/Project", "Other/Project"))
        before = self.files()
        self.run_helper(*args, "--apply", token, cwd=self.linked, success=False)
        self.run_helper(*adopt, success=False)
        self.assertEqual(before, self.files())

    def test_distinct_host_names_and_project_paths_remain_separate(self):
        self.run_helper("init", "--target", "maße.example/team/App", "--user", "lee")
        args = ("upgrade", "--json", "--only", "pr.md")
        token = json.loads(self.run_helper(*args))["preview"]
        before = self.files()
        for other in ("masse.example/team/App", "maße.example/team/app"):
            self.run_helper(*args, "--target", other, "--apply", token, success=False)
        self.assertEqual(before, self.files())

    def test_light_workspace_root_cannot_be_another_checkout(self):
        self.run_helper(*INIT)
        args = ("upgrade", "--only", "pr.md", "--json")
        token = json.loads(self.run_helper(*args))["preview"]
        subprocess.run(["git", "init", "-q", self.notes], env=fixture_env(), check=True)
        before = self.files()
        self.run_helper("check", cwd=self.linked, success=False)
        self.run_helper(*args, "--apply", token, success=False)
        self.assertEqual(before, self.files())

    @unittest.skipUnless(os.name == "posix" and os.geteuid() != 0, "requires Unix permissions")
    def test_inaccessible_git_boundary_or_old_tracker_stops_setup(self):
        outer = self.root / "outer"
        outer.mkdir()
        subprocess.run(["git", "init", "-q", outer], env=fixture_env(), check=True)
        parent = outer / "private"
        repo = parent / "main"
        repo.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", repo], env=fixture_env(), check=True)
        (self.linked / "PR-FOLLOWUPS.md").write_text("private")
        for path, checkout, extra in [(outer / ".git", repo, ("--layout", "full", "--root", parent)),
                                      (self.linked, self.repo, ())]:
            mode = path.stat().st_mode
            try:
                path.chmod(0)
                self.run_helper(*INIT, *extra, cwd=checkout, success=False)
            finally:
                path.chmod(mode)
        self.assertEqual(list(parent.iterdir()), [repo])
        self.assertFalse(self.notes.exists())

    def test_nested_checkout_blocks_adoption_check_and_upgrade_before_writes(self):
        adopt = self.adopt()
        for name in ("maintenance", "maintenance/templates"):
            root = self.root / name
            root.mkdir(exist_ok=True)
            with self.subTest(path=name):
                mark = root / ".git"
                mark.write_text("gitdir: elsewhere\n")
                before = self.files()
                for cmd in (adopt, ("check",), ("upgrade", "--only", "issue.md")):
                    self.run_helper(*cmd, success=False)
                self.assertEqual(before, self.files())
                mark.unlink()

    def test_registered_review_slot_remains_usable(self):
        self.run_helper(*self.adopt())
        slot = self.root / "worktrees/review"
        fixture_git(self.repo, "worktree", "add", "-q", "--detach", str(slot))
        before = self.files()
        for cwd in (self.repo, slot):
            self.assertEqual(json.loads(self.run_helper("check", "--json", cwd=cwd)), [])
            preview = self.run_helper("upgrade", "--only", "pr.md", "--json", cwd=cwd)
            self.assertEqual(json.loads(preview)["templates"][0]["status"], "current")
        self.assertEqual(before, self.files())

    def test_standalone_tracker_does_not_enable_upgrades(self):
        self.adopt()
        (self.root / "maintenance").mkdir()
        before = self.files()
        rows = json.loads(self.run_helper("check", "--json"))
        self.assertEqual([r["code"] for r in rows], ["tracker-only"])
        self.run_helper("upgrade", success=False)
        self.assertEqual(before, self.files())

    def test_single_common_tracker_remains_read_only_across_worktrees(self):
        (self.common / "PR-FOLLOWUPS.md").write_text("# Private review")
        before = self.files()
        rows = json.loads(self.run_helper("check", "--json", cwd=self.linked))
        self.assertEqual([r["code"] for r in rows], ["tracker-only"])
        self.run_helper("upgrade", success=False)
        self.assertEqual(before, self.files())

    def test_partial_restore_checks_surviving_archives_before_upgrade(self):
        self.run_helper(*self.adopt())
        notes = self.root / "maintenance"
        page = notes / "prs/73/README.md"
        page.parent.mkdir()
        page.write_text("[prior review](reviews/01.md)")
        (notes / "templates").rename(self.root / "saved-templates")
        index = notes / "decisions/README.md"
        index.rename(self.root / "saved-index")
        before = self.files()
        rows = json.loads(self.run_helper("check", "--json", cwd=self.linked, success=False))
        self.assertIn("incomplete-layout", {r["code"] for r in rows})
        self.assertIn(("broken-link", str(page.relative_to(self.root))),
                      {(r["code"], r["path"]) for r in rows})
        self.run_helper("upgrade", "--only", "pr.md", success=False)
        self.assertEqual(before, self.files())
        (self.root / "saved-index").rename(index)
        draft = self.run_helper("upgrade", "--only", "pr.md", "--json")
        self.assertEqual(json.loads(draft)["templates"][0]["status"], "missing")

    def test_empty_template_folder_is_not_a_full_workspace(self):
        self.adopt()
        (self.root / "maintenance/templates").mkdir(parents=True)
        before = self.files()
        self.run_helper("upgrade", "--only", "pr.md", success=False)
        self.assertEqual(before, self.files())

    def test_missing_root_tracker_does_not_start_a_second_workspace(self):
        self.run_helper(*self.adopt())
        page = self.root / "maintenance/prs/73/README.md"
        page.parent.mkdir()
        page.write_text("[evidence](missing.md)")
        tracker = self.root / "PR-FOLLOWUPS.md"
        saved = tracker.rename(self.root / "saved-tracker")
        before = self.files()
        self.run_helper(*INIT, cwd=self.linked, success=False)
        self.assertIn(str(tracker), self.run_helper("startup"))
        self.assertEqual(before, self.files())
        saved.rename(tracker)
        rows = json.loads(self.run_helper("check", "--json", cwd=self.linked))
        self.assertIn("broken-link", {r["code"] for r in rows})
        self.assertFalse(self.notes.exists())

    def test_partial_restore_with_only_decision_index_and_prs_blocks_setup(self):
        self.run_helper(*self.adopt())
        notes = self.root / "maintenance"
        page = notes / "prs/71/README.md"
        page.parent.mkdir()
        page.write_text("Pending check at H2")
        tracker = self.root / "PR-FOLLOWUPS.md"
        tracker.rename(self.root / "saved-tracker")
        for name in ("templates", "issues", "reports", "topics"):
            (notes / name).rename(self.root / ("saved-" + name))
        before = self.files()
        self.run_helper(*INIT, cwd=self.linked, success=False)
        self.assertIn(str(tracker), self.run_helper("startup", cwd=self.repo))
        self.assertEqual(before, self.files())

    def test_unrelated_decisions_checkout_is_not_a_workspace_marker(self):
        other = self.root / "maintenance/decisions"
        subprocess.run(["git", "init", "-q", other], env=fixture_env(), check=True)
        (other / "README.md").write_text("Independent repository")
        self.run_helper(*INIT, cwd=self.linked)
        self.assertTrue(self.tracker.is_file())
        self.assertEqual((other / "README.md").read_text(), "Independent repository")

    @unittest.skipUnless(os.name == "posix", "POSIX rename API")
    def test_unsupported_atomic_api_before_init_writes(self):
        root = self.root / "private"
        repo = root / "clone"
        subprocess.run(["git", "init", "-q", repo], check=True, env=fixture_env())
        before = self.files()
        driver = """
import sys, ctypes
sys.path.insert(0, sys.argv.pop(1))
import workspace
ctypes.CDLL = lambda *a, **kw: object()
workspace.main()
"""
        result = subprocess.run(
            [sys.executable, "-B", "-c", driver, SCRIPT.parent, *INIT, "--layout", "full",
             "--root", root], cwd=repo, capture_output=True, env=fixture_env(),
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn(b"No safe atomic", result.stderr)
        self.assertEqual(before, self.files())

    def test_check_reports_legacy_lock_and_retained_copy_without_removing_them(self):
        self.run_helper(*self.adopt())
        folder = self.root / "maintenance/templates"
        (folder / ".review-templates.lock").mkdir()
        (folder / ".review-stage-previous").write_text("kept")
        before = self.files()
        rows = json.loads(self.run_helper("check", "--json", success=False))
        self.assertEqual({r["code"] for r in rows}, {"legacy-lock", "interrupted-write"})
        self.assertEqual(before, self.files())

    def test_killed_upgrade_can_resume_after_partial_publication(self):
        package = self.root / "installed"
        shutil.copytree(SCRIPT.parents[1], package)
        script = package / "scripts/workspace.py"
        self.run_helper(*self.adopt())
        for name in ("pr.md", "issue.md"):
            (package / "assets/templates" / name).write_text("next release\n")

        def preview():
            output = subprocess.check_output(
                [sys.executable, "-B", script, "upgrade", "--json"], cwd=self.repo,
                env=fixture_env(),
            )
            return json.loads(output)["preview"]

        # Kill a separate process after its first committed template. No finally runs.
        driver = """
import os, signal, sys
sys.path.insert(0, sys.argv.pop(1))
import workspace, workspace_templates
publish = workspace_templates._publish
def interrupt(*args):
    publish(*args)
    os.kill(os.getpid(), signal.SIGTERM)
workspace_templates._publish = interrupt
workspace.main()
"""
        first = subprocess.run(
            [sys.executable, "-B", "-c", driver, script.parent, "upgrade", "--apply", preview()],
            env=fixture_env(), cwd=self.repo, capture_output=True,
        )
        # Windows calls TerminateProcess with the signal number as the exit code.
        expected = signal.SIGTERM if os.name == "nt" else -signal.SIGTERM
        self.assertEqual(first.returncode, expected, first.stderr)
        templates = self.root / "maintenance/templates"
        self.assertEqual((templates / "pr.md").read_text(), "next release\n")
        self.assertNotEqual((templates / "issue.md").read_text(), "next release\n")
        subprocess.run(
            [sys.executable, "-B", script, "upgrade", "--apply", preview()],
            cwd=self.repo, env=fixture_env(), check=True, capture_output=True,
        )
        self.assertEqual((templates / "issue.md").read_text(), "next release\n")

    def test_upgrade_preserves_records_and_invalidates_stale_preview(self):
        self.run_helper(*self.adopt())
        base = self.root / "maintenance"
        templates = base / "templates"
        for f in ("decisions/README.md", "decisions/adr/01-example.md",
                  "issues/8/README.md", "prs/9/README.md"):
            path = base / f
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"history of {f}")
        (templates / "pr.md").unlink()
        args = ("upgrade", "--json")
        before = self.files()
        preview = json.loads(self.run_helper(*args))["preview"]
        self.assertEqual(self.files(), before)
        (templates / "issue.md").write_text("custom")
        self.run_helper(*args, "--apply", preview, success=False)
        self.assertFalse((templates / "pr.md").exists())
        before = self.files()
        preview = json.loads(self.run_helper(*args))["preview"]
        self.run_helper(*args, "--apply", preview, cwd=self.linked)
        self.assertTrue((templates / "pr.md").is_file())
        for path, data in before.items():
            self.assertEqual(self.files()[path], data, path)

    def test_light_builtin_and_explicit_override(self):
        self.run_helper(*INIT)
        before = self.files()
        self.assertEqual(self.run_helper("check", "--json").strip(), "[]")
        preview = json.loads(self.run_helper("upgrade", "--json"))
        self.run_helper("upgrade", "--apply", preview["preview"])
        self.assertEqual(before, self.files())
        args = ("upgrade", "--only", "pr.md", "--json")
        preview = json.loads(self.run_helper(*args))
        self.run_helper(*args, "--apply", preview["preview"])
        self.assertEqual([p.name for p in (self.notes / "templates").glob("*.md")], ["pr.md"])
