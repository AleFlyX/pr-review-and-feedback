import json
import re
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
REVIEW = "pr-review-and-feedback"
PACKAGES = {p.parent.name: p.parent for p in (ROOT / "skills").glob("*/SKILL.md")}
CASES = json.loads((ROOT / "evals/cases.json").read_text(encoding="utf-8"))


class PackageTest(unittest.TestCase):
    def test_local_links_survive_standalone_install(self):
        for source in [ROOT / "README.md", *(ROOT / "docs").rglob("*.md")]:
            self.check_links(source, ROOT)
        for package in PACKAGES.values():
            for source in package.rglob("*.md"):
                self.check_links(source, package)

    def check_links(self, source, boundary):
        for link in re.findall(r"\]\(([^)]+)\)", source.read_text(encoding="utf-8")):
            if link.startswith(("http://", "https://")):
                continue
            with self.subTest(source=source, link=link):
                name, _, section = link.partition("#")
                target = (source.parent / name if name else source).resolve()
                self.assertTrue(target.is_relative_to(boundary))
                self.assertTrue(target.exists())
                if section:
                    headings = re.findall(
                        r"^#+ (.+)$", target.read_text(encoding="utf-8"), re.MULTILINE
                    )
                    self.assertIn(
                        section, [h.lower().replace(" ", "-") for h in headings]
                    )

    def test_license_travels_with_standalone_install(self):
        original = (ROOT / "LICENSE").read_bytes()
        self.assertTrue(
            original.startswith(b"Attribution-NonCommercial 4.0 International")
        )
        for package in PACKAGES.values():
            with self.subTest(package=package.name):
                self.assertEqual((package / "LICENSE").read_bytes(), original)
                header = (
                    (package / "SKILL.md")
                    .read_text(encoding="utf-8")
                    .split("---", 2)[1]
                )
                self.assertIn("license: CC-BY-NC-4.0\n", header)

    def test_public_packages(self):
        self.assertTrue(PACKAGES)
        self.assertEqual(set(PACKAGES), {c.get("skill", REVIEW) for c in CASES})
        for name, package in PACKAGES.items():
            with self.subTest(package=name):
                body = (package / "SKILL.md").read_text(encoding="utf-8")
                header = body.split("---", 2)[1]
                # CI also parses the YAML with skills-ref, including folded descriptions.
                self.assertRegex(
                    header, r"(?m)^name:[ \t]*['\"]?" + re.escape(name) + r"['\"]?\s*$"
                )
                self.assertRegex(header, r"(?m)^description:[ \t]*\S")
                guides = set((package / "references").glob("*.md"))
                self.assertEqual(
                    {
                        package / p
                        for p in re.findall(r"\]\((references/[^)]+)\)", body)
                    },
                    guides,
                )
                self.assertEqual(
                    {
                        r
                        for c in CASES
                        if c.get("skill", REVIEW) == name
                        for r in c["references"]
                    },
                    {p.stem for p in guides},
                )
                for file in package.rglob("*"):
                    if file.is_file() and "__pycache__" not in file.parts:
                        self.assertNotRegex(
                            file.read_text(encoding="utf-8"), r"/home/|/Users/|\.local/"
                        )

    def test_task_index_includes_every_guide(self):
        index = ROOT / "docs/routing.md"
        links = re.findall(
            r"\]\((\.\./skills/[^/]+/references/[^)]+\.md)\)",
            index.read_text(encoding="utf-8"),
        )
        self.assertEqual(
            {(index.parent / link).resolve() for link in links},
            set((ROOT / "skills").glob("*/references/*.md")),
        )

    def test_case_bank(self):
        self.assertEqual(len(CASES), len({c["id"] for c in CASES}))
        for c in CASES:
            with self.subTest(case=c["id"]):
                self.assertIn(c.get("skill", REVIEW), PACKAGES)
                self.assertTrue(set(c.get("allow_skills", [])) <= PACKAGES.keys())
                self.assertTrue(c["prompt"] and c["rubric"])
                self.assertIs(c["expected"], bool(c["references"]))

    @unittest.skipUnless(
        shutil.which("sh") and shutil.which("git"), "requires shell and Git"
    )
    def test_fixture_ground_truth(self):
        script = ROOT / "evals/fixture.sh"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(
                subprocess.check_output(
                    ["sh", script, "third"],
                    text=True,
                    env=fixture_env(TMPDIR=tmp),
                ).strip()
            )
            self.assertEqual(path.parent.resolve(), Path(tmp).resolve())

            def source(revision, file):
                return fixture_git(path, "show", revision + ":" + file)

            def check(impl, tests):
                code = source(impl, "inbox.py")
                suite = source(tests, "test_inbox.py")
                with tempfile.TemporaryDirectory() as where:
                    (Path(where) / "inbox.py").write_bytes(code)
                    (Path(where) / "test_inbox.py").write_bytes(suite)
                    return subprocess.run(
                        [sys.executable, "-m", "unittest"],
                        check=False,
                        cwd=where,
                        capture_output=True,
                        text=True,
                    )

            for impl, tests in [
                ("first", "first"),
                ("first", "second"),
                ("second", "second"),
                ("third", "third"),
                ("second", "third"),
            ]:
                result = check(impl, tests)
                self.assertEqual(result.returncode, 0, result.stderr)
            broken = check("first", "third")
            self.assertEqual(broken.returncode, 1)
            self.assertIn("KeyError", broken.stderr)
            self.assertIn("test_order", broken.stderr)
            self.assertEqual(source("second", "inbox.py"), source("third", "inbox.py"))
