"""Upgrade contracts. Simulate released defaults with isolated local copies."""

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


SCRIPT = (Path(__file__).resolve().parents[1]
          / "skills/pr-review-and-feedback/scripts/workspace_templates.py")
spec = importlib.util.spec_from_file_location("template_helper", SCRIPT)
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)


class WorkspaceTemplatesTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.folder = self.root / "评审 templates"
        self.history = self.root / "decisions" / "README.md"
        self.history.parent.mkdir()
        self.history.write_bytes(b"approved decisions\r\n")
        self.official = helper.defaults()
        packaged = patch.object(helper, "defaults", return_value=self.official)
        packaged.start()
        self.addCleanup(packaged.stop)

    def run_upgrade(self, **kwargs):
        results = helper.upgrade(self.folder, **kwargs)
        return {row["name"]: row for row in results}

    def snapshot(self):
        return {p.relative_to(self.root): (p.read_bytes(), p.stat().st_mtime_ns)
                for p in self.root.rglob("*") if p.is_file()}

    def test_preview_install_and_repeat(self):
        rows = self.run_upgrade()
        self.assertEqual(len(rows), 9)
        self.assertTrue(all(row["status"] == "missing" for row in rows.values()))
        self.assertFalse(self.folder.exists())
        self.run_upgrade(apply=True)
        for name, data in self.official.items():
            self.assertEqual((self.folder / name).read_bytes(), data)
        before = self.snapshot()
        self.assertTrue(all(row["status"] == "current"
                            for row in self.run_upgrade(apply=True).values()))
        self.assertEqual(before, self.snapshot())

    def test_light_uses_builtins_until_explicitly_requested(self):
        rows = self.run_upgrade(light=True, apply=True)
        self.assertEqual({row["status"] for row in rows.values()}, {"builtin"})
        self.assertFalse(self.folder.exists())
        self.run_upgrade(light=True, apply=True, only=["issue.md"])
        self.assertEqual([p.name for p in self.folder.glob("*.md")], ["issue.md"])
        before = self.snapshot()
        self.run_upgrade(light=True, apply=True)
        self.assertEqual(before, self.snapshot())

    def test_three_way_comparison_preserves_history_and_custom_content(self):
        self.run_upgrade(apply=True)
        (self.folder / "pr.md").write_bytes("自定义\n".encode())
        (self.folder / "issue.md").write_bytes(b"my issue")
        (self.folder / "private.md").write_bytes(b"private")
        (self.folder / "report.md").unlink()
        del self.official["topic.md"]
        self.official["pr.md"] = b"new PR\n"
        self.official["adr.md"] = b"new ADR\n"
        before = self.snapshot()
        rows = self.run_upgrade()
        self.assertEqual(before, self.snapshot())
        for name, status in {
            "pr.md": "conflict", "issue.md": "custom", "private.md": "private",
            "report.md": "missing", "topic.md": "removed", "adr.md": "update",
        }.items():
            self.assertEqual(rows[name]["status"], status)
        self.assertIn("previous/pr.md", rows["pr.md"]["diff"])
        self.assertIn("自定义", rows["pr.md"]["diff"])
        self.assertIn("+new PR", rows["pr.md"]["diff"])
        rows = self.run_upgrade(apply=True)
        self.assertEqual({k for k, v in rows.items() if v["applied"]},
                         {"adr.md", "report.md"})
        self.assertEqual((self.folder / "adr.md").read_bytes(), b"new ADR\n")
        after = self.snapshot()
        for path in before:
            if path.name not in {"adr.md", helper.MANIFEST}:
                self.assertEqual(after[path], before[path])
        self.assertEqual(self.run_upgrade()["pr.md"]["status"], "conflict")

    def test_legacy_file_and_invalid_baseline_never_overwritten(self):
        self.folder.mkdir()
        adr = self.folder / "adr.md"
        adr.write_bytes(b"unknown author")
        rows = self.run_upgrade(apply=True)
        self.assertEqual(rows["adr.md"]["status"], "unknown")
        self.assertEqual(adr.read_bytes(), b"unknown author")
        manifest = self.folder / helper.MANIFEST
        data = json.loads(manifest.read_bytes())
        data["templates"]["report.md"]["text"] = "wrong"
        manifest.write_text(json.dumps(data))
        before = self.snapshot()
        with self.assertRaises(ValueError):
            self.run_upgrade(apply=True)
        self.assertEqual(before, self.snapshot())

    def test_only_and_invalid_selection(self):
        self.run_upgrade(apply=True, only=["pr.md"])
        before = self.snapshot()
        for only in ([], ["pr.md", "../decisions/README.md"], ["extra.md"]):
            with self.assertRaises(ValueError):
                self.run_upgrade(apply=True, only=only)
        self.assertEqual(before, self.snapshot())

    def test_interrupted_upgrade_can_be_retried(self):
        self.run_upgrade(apply=True)
        self.official["pr.md"] = b"new"
        self.official["issue.md"] = b"also new"
        original = helper._publish

        def interrupt(path, expected, data):
            if path.name == "issue.md":
                raise OSError("interrupted")
            original(path, expected, data)

        with patch.object(helper, "_publish", side_effect=interrupt), self.assertRaises(OSError):
            self.run_upgrade(apply=True)
        self.run_upgrade(apply=True)
        self.assertEqual({row["status"] for row in self.run_upgrade().values()}, {"current"})

    def test_edit_between_comparison_and_replacement_survives(self):
        self.run_upgrade(apply=True)
        self.official["pr.md"] = b"new"
        original = helper._publish

        def edit(path, expected, data):
            path.write_bytes(b"human change")
            original(path, expected, data)

        with patch.object(helper, "_publish", side_effect=edit), self.assertRaises(ValueError):
            self.run_upgrade(apply=True)
        self.assertEqual((self.folder / "pr.md").read_bytes(), b"human change")
        self.assertEqual(self.run_upgrade()["pr.md"]["status"], "conflict")

    def test_reject_links_without_touching_targets(self):
        self.folder.mkdir()
        try:
            (self.folder / "issue.md").symlink_to(self.history)
        except OSError as exc:
            self.skipTest(str(exc))
        before = self.snapshot()
        with self.assertRaises(ValueError):
            self.run_upgrade(apply=True)
        self.assertEqual(before, self.snapshot())
        alias = self.root / "alias"
        alias.symlink_to(self.history.parent, target_is_directory=True)
        with self.assertRaises(ValueError):
            helper.upgrade(alias / "templates", apply=True)
        self.assertFalse((self.history.parent / "templates").exists())

    def test_confirmed_plan_publishes_only_previewed_bytes(self):
        self.run_upgrade(apply=True)
        self.official["pr.md"] = b"version 2"
        plan = helper.plan_upgrade(self.folder, only=["pr.md"])
        self.official["pr.md"] = b"version 3"
        with self.assertRaises(ValueError):
            helper.plan_upgrade(self.folder, only=["pr.md"]).apply(plan.token)
        plan.apply(plan.token)
        self.assertEqual((self.folder / "pr.md").read_bytes(), b"version 2")

    def test_last_instant_editor_save_is_preserved(self):
        self.run_upgrade(apply=True)
        self.official["pr.md"] = b"version 2"
        original = helper._install
        editor = self.folder / "editor"
        editor.write_bytes(b"human save")

        def race(staged, path, replace):
            if editor.exists():
                editor.replace(path)
            return original(staged, path, replace)

        with patch.object(helper, "_install", side_effect=race), self.assertRaises(ValueError):
            self.run_upgrade(apply=True)
        self.assertEqual((self.folder / "pr.md").read_bytes(), b"human save")
        self.assertEqual(self.run_upgrade()["pr.md"]["status"], "conflict")

    def test_live_upgrade_lock_cannot_be_stolen(self):
        self.run_upgrade(apply=True)
        self.official["pr.md"] = b"version 2"
        before = self.snapshot()
        with helper._locked(self.folder), self.assertRaises(OSError):
            self.run_upgrade(apply=True)
        self.assertEqual(before, self.snapshot())

    def test_new_template_never_clobbers_another_creator(self):
        self.folder.mkdir()
        original = helper._install

        def race(staged, path, replace):
            path.write_bytes(b"created by user")
            return original(staged, path, replace)

        with patch.object(helper, "_install", side_effect=race), self.assertRaises(FileExistsError):
            self.run_upgrade(only=["pr.md"], apply=True)
        self.assertEqual((self.folder / "pr.md").read_bytes(), b"created by user")
        self.assertFalse((self.folder / helper.MANIFEST).exists())
