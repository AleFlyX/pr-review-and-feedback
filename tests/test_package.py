import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "pr-review-and-feedback"


class PackageTest(unittest.TestCase):
    def test_local_links_survive_standalone_install(self):
        docs = [ROOT / "README.md", *(ROOT / "docs").glob("*.md")]
        for source in [*docs, *SKILL.rglob("*.md")]:
            boundary = SKILL if source.is_relative_to(SKILL) else ROOT
            for link in re.findall(
                r"\]\(([^)]+)\)", source.read_text(encoding="utf-8")
            ):
                if link.startswith(("http://", "https://")):
                    continue
                with self.subTest(source=source.name, link=link):
                    name, _, section = link.partition("#")
                    target = (source.parent / name if name else source).resolve()
                    self.assertTrue(target.is_relative_to(boundary))
                    self.assertTrue(target.exists())
                    if section:
                        headings = re.findall(
                            r"^#+ (.+)$",
                            target.read_text(encoding="utf-8"),
                            re.MULTILINE,
                        )
                        self.assertIn(
                            section, [h.lower().replace(" ", "-") for h in headings]
                        )

    def test_license_travels_with_standalone_install(self):
        root_license = (ROOT / "LICENSE").read_bytes()
        self.assertTrue(
            root_license.startswith(b"Attribution-NonCommercial 4.0 International")
        )
        self.assertEqual((SKILL / "LICENSE").read_bytes(), root_license)
        header = (SKILL / "SKILL.md").read_text(encoding="utf-8").split("---", 2)[1]
        self.assertIn("license: CC-BY-NC-4.0\n", header)

    def test_public_package(self):
        body = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        header = body.split("---", 2)[1]
        self.assertIn("name: " + SKILL.name + "\n", header)
        description = json.loads(header.split("description: ", 1)[1].splitlines()[0])
        self.assertTrue(1 <= len(description) <= 1024)
        references = set((SKILL / "references").glob("*.md"))
        self.assertEqual(
            {SKILL / p for p in re.findall(r"\]\((references/[^)]+)\)", body)},
            references,
        )
        cases = json.loads((ROOT / "evals/cases.json").read_text(encoding="utf-8"))
        self.assertEqual(len(cases), len({c["id"] for c in cases}))
        self.assertEqual(
            {r for c in cases for r in c["references"]}, {p.stem for p in references}
        )
        for c in cases:
            self.assertTrue(c["prompt"] and c["rubric"])
            self.assertEqual(c["expected"], bool(c["references"]))
        for file in SKILL.rglob("*"):
            if file.is_file():
                self.assertNotRegex(
                    file.read_text(encoding="utf-8"), r"/home/|/Users/|\.local/"
                )

    @unittest.skipUnless(
        shutil.which("sh") and shutil.which("git"), "requires shell and Git"
    )
    def test_fixture_ground_truth(self):
        script = ROOT / "evals/fixture.sh"
        with tempfile.TemporaryDirectory() as tmp:
            import os

            path = Path(
                subprocess.check_output(
                    ["sh", script, "third"],
                    text=True,
                    env={**os.environ, "TMPDIR": tmp},
                ).strip()
            )
            self.assertEqual(path.parent.resolve(), Path(tmp).resolve())

            def source(revision, file):
                return subprocess.check_output(
                    ["git", "show", revision + ":" + file], cwd=path
                )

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
