import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/pr-review-and-feedback/scripts/workspace_check.py"
spec = importlib.util.spec_from_file_location("workspace_check", SCRIPT)
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


class WorkspaceCheckTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve() / "notes"
        self.root.mkdir()

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def codes(self, light=False):
        return sorted(r["code"] for r in checker.check(self.root, light=light))

    def test_markdown_links_and_anchors_are_local_and_read_only(self):
        p = self.write("maintenance/prs/1/README.md", """# Full review
## 复审
## 复审
[again](#复审-1) [report](#full-review)
[remote](https://example.org/unknown#not-local)
[local](../../reports/my%20report.md#section)
[local](../../reports/my%20report.md#other)
[photo]: missing.png
`[sample](example.md)`
~~~md
[not a link](fake.md)
~~~
""")
        self.write("maintenance/reports/my report.md", "# Section")
        before = {f: f.read_bytes() for f in self.root.rglob("*") if f.is_file()}
        issues = checker.check(self.root, light=False)
        self.assertEqual([(i["line"], i["code"]) for i in issues],
                         [(7, "broken-anchor"), (8, "broken-link")])
        self.assertEqual(issues[0]["path"], str(p.relative_to(self.root)))
        self.assertEqual(before, {f: f.read_bytes() for f in self.root.rglob("*") if f.is_file()})

    def test_items_and_unresolved_actions_are_distinct(self):
        self.write("maintenance/prs/17/README.md", "[same](../../issues/17/README.md)")
        self.write("maintenance/issues/17/README.md", "# Issue 17")
        self.write("maintenance/prs/README.md", "[one](17/README.md) [same](17/README.md)")
        self.write("PR-FOLLOWUPS.md", """### PR #17
- [ ] Recheck F1
- [ ] Recheck F2
- [x] Recheck F1
### PR #18
- [ ] Recheck F1
### Issue #17
- [ ] Recheck F1
""")
        self.assertEqual(self.codes(), [])
        self.write("maintenance/prs/PR-017.md", "PR 17")
        self.write("maintenance/prs/17/findings.md", "## F1 · Retry\n## F1 · Restore")
        self.write("PR-FOLLOWUPS.md", "## #17\n- [ ] Recheck F1\n- [ ] Recheck F1")
        self.assertEqual(self.codes(), ["duplicate-action", "duplicate-finding", "duplicate-item"])

    def test_adr_links(self):
        base = "maintenance/decisions/adr/"
        self.write(base + "0001-old.md", "Superseded by [ADR 0002](0002-new.md)")
        self.write(base + "0002-new.md", "Supersedes ADR 0001")
        self.assertEqual(self.codes(), [])
        self.write(base + "0002-new.md", "Supersedes ADR 0008")
        self.assertEqual(self.codes(), ["adr-backlink", "invalid-adr"])

    def test_redirected_directory_is_skipped_in_records_links_and_root(self):
        records = self.root.parent / "records"
        (records / "inner").mkdir(parents=True)
        (records / "example.md").write_text("[reference](absent.md)", encoding="utf-8")
        alias = self.root / "maintenance/alias"
        alias.parent.mkdir()
        if os.name == "nt":
            # A directory junction uses a different reparse tag from a symlink.
            subprocess.run(
                ["cmd.exe", "/d", "/c", "mklink", "/J", alias.name,
                 os.path.relpath(records, alias.parent)],
                cwd=alias.parent, check=True, capture_output=True,
            )
        else:
            alias.symlink_to(records, target_is_directory=True)
        tracker = self.write("PR-FOLLOWUPS.md", "[reference](maintenance/alias/example.md)")
        self.assertCountEqual(
            [(r["code"], r["path"]) for r in checker.check(self.root, light=False)],
            [("symlink", tracker.name), ("symlink", str(alias.relative_to(self.root)))],
        )
        for root in (alias, alias / "inner"):
            with self.subTest(root=root):
                self.assertEqual([r["code"] for r in checker.check(root, light=False)],
                                 ["invalid-root"])

    def test_light_and_publication_scope(self):
        self.write("maintenance/prs/1/README.md", "发布状态：已发布 / 未发布")
        self.write("prs/1/README.md", "Draft unsent but prior round published")
        self.assertEqual(self.codes(light=True), [])
        self.assertEqual(self.codes(), ["delivery-conflict"])

    def test_adr_both_directions_and_inline_code_in_tasks(self):
        base = "maintenance/decisions/adr/"
        self.write(base + "0001-a.md", "Superseded by ADR 0002")
        self.write(base + "0002-b.md", "Supersedes ADR 0001 · Superseded by ADR 0003")
        self.write(base + "0003-c.md", "Supersedes ADR 0002")
        self.write("PR-FOLLOWUPS.md", "## PR #1\n- [ ] Verify `head`\n- [ ] Verify `dev`")
        self.assertEqual(self.codes(), [])
        self.write(base + "0002-b.md", "Supersedes ADR 0001 · Superseded by ADR 0008")
        self.assertEqual(self.codes(), ["adr-backlink", "invalid-adr"])

    def test_skip_sensitive_and_redirected_locations(self):
        self.write("PR-FOLLOWUPS.md", "[a](../outside.md) [b](.dtmp/file) [c](.env)")
        self.write(".dtmp/file", "")
        self.write("maintenance/.hidden/test.md", "[missing](none)")
        self.write("maintenance/project/.git/HEAD", "test")
        self.write("maintenance/project/README.md", "[missing](none)")
        self.assertEqual(self.codes(), ["nested-checkout", "outside-root", "restricted-link",
                                        "temporary-link"])
        try:
            (self.root / "maintenance/records").symlink_to(self.root, target_is_directory=True)
        except OSError as exc:
            self.skipTest(str(exc))
        self.write("PR-FOLLOWUPS.md", "[link](maintenance/records/PR-FOLLOWUPS.md)")
        self.assertEqual(self.codes(), ["nested-checkout", "symlink", "symlink"])
