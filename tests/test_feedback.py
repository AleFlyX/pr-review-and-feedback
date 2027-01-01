"""Offline gh responses exercise independent cursors and the JSON CLI contract."""

import copy
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/pr-review-and-feedback/scripts"
spec = spec_from_file_location("fetch_feedback", SCRIPTS / "fetch_feedback.py")
adapter = module_from_spec(spec)
spec.loader.exec_module(adapter)

PR = {
    "id": "pr",
    "number": 7,
    "author": {"login": "creator"},
    "state": "OPEN",
    "url": "https://example.org/up/project/pull/7",
    "baseRepository": {"nameWithOwner": "up/project"},
    "baseRefName": "main",
    "baseRefOid": "base",
    "headRepository": {"nameWithOwner": "fork/project"},
    "headRefName": "topic",
    "headRefOid": "head",
    "updatedAt": "2026-01-01T00:00:00Z",
}
KEYS = ("comments", "reviews", "reviewThreads")


def page(key, count, cursor=None):
    start = int(cursor or 0)
    end = min(count, start + 100)
    nodes = [{"id": f"{key}-{i}"} for i in range(start, end)]
    for node in nodes:
        if key == "reviewThreads":
            node.update(
                comments=page("reply", 1),
                isResolved=True,
                isOutdated=False,
                line=None,
                originalLine=2,
                diffSide="RIGHT",
                path="inbox.py",
            )
        else:
            node.update(
                body="sensitive", url="https://example.org", author=None,
                createdAt=PR["updatedAt"], updatedAt=PR["updatedAt"],
            )
            if key == "reviews":
                node.update(state="COMMENTED", submittedAt=PR["updatedAt"], commit=None)
            elif key == "reply":
                node.update(originalCommit=None, replyTo=None, pullRequestReview=None)
    return {
        "nodes": nodes,
        "pageInfo": {"hasNextPage": end < count, "endCursor": str(end)},
        "totalCount": count,
    }


def response(key, count, cursor=None):
    return {
        "data": {"repository": {"pullRequest": {**PR, key: page(key, count, cursor)}}}
    }


def final(totals, **changes):
    counts = {k: {"totalCount": n} for k, n in zip(KEYS, totals, strict=True)}
    return {"data": {"repository": {"pullRequest": {**PR, **counts, **changes}}}}


class FeedbackTest(unittest.TestCase):
    def invoke(self, responses, *, fail=False, host="example.org"):
        calls = []
        queue = iter(responses)

        def gh(cmd, **kwargs):
            self.assertEqual(
                cmd,
                ["gh", "api", "graphql", "--hostname", "example.org", "--input", "-"],
            )
            self.assertTrue(kwargs["check"])
            request = json.loads(kwargs["input"])
            doc, args = request["query"], request["variables"]
            self.assertTrue(doc.startswith("query("))
            self.assertEqual(doc.count("{"), doc.count("}"))
            # The canned response cannot detect fields omitted from the query.
            # Separate PR metadata from the innermost comment or review nodes.
            sections = re.split(r"\bnodes\s*\{", doc)
            author = r"\bauthor\s*\{\s*login\s*\}"
            if "id" in args:
                self.assertIn("node(id: $id)", doc)
                key = args["id"]
            else:
                self.assertRegex(sections[0], author)
                self.assertRegex(sections[0], r"\bheadRefOid\b")
                self.assertEqual(
                    (args["owner"], args["name"], args["number"]), ("up", "project", 7)
                )
                keys = re.findall(r"(\w+)\(first: 100, after: \$after\)", doc)
                key = "snapshot" if "after" not in args else keys[0]
                self.assertEqual(len(keys), int(key != "snapshot"))
            if key != "snapshot":
                self.assertGreater(len(sections), 1)
                fields = sections[-1]
                self.assertRegex(fields, author)
                if key == "reviews":
                    self.assertRegex(fields, r"\bcommit\s*\{\s*oid\s*\}")
                elif key == "reviewThreads" or "id" in args:
                    self.assertRegex(fields, r"\boriginalCommit\s*\{\s*oid\s*\}")
                    self.assertRegex(fields, r"\breplyTo\s*\{\s*id\s*\}")
                    self.assertRegex(fields, r"\bpullRequestReview\s*\{\s*id\s*\}")
            calls.append((key, args.get("after")))
            data = next(queue)
            if isinstance(data, Exception):
                raise data
            return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(data))

        out, err = io.StringIO(), io.StringIO()
        with (
            patch.object(adapter.subprocess, "run", gh),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            status = adapter.main(
                ["up/project", "7"] + (["--hostname", host] if host else [])
            )
        self.assertEqual(status, int(fail), err.getvalue())
        if fail:
            self.assertEqual(out.getvalue(), "")
            self.assertIn("Incomplete", err.getvalue())
            self.assertNotIn("sensitive", err.getvalue())
            return
        self.assertEqual(err.getvalue(), "")
        return json.loads(out.getvalue()), calls

    def export(self):
        pages = [response(k, n) for k, n in zip(KEYS, (2, 1, 1))]
        review = pages[1]["data"]["repository"]["pullRequest"]["reviews"]["nodes"][0]
        review.update(state="APPROVED", commit={"oid": PR["headRefOid"]})
        return self.invoke([*pages, final((2, 1, 1))])[0]

    def test_installed_comparison_of_reader_exports(self):
        old = self.export()
        new = copy.deepcopy(old)
        new["pullRequest"].update(baseRefName="next", baseRefOid="new-base", headRefOid="new-head",
                                  state="CLOSED")
        new["comments"].reverse()
        new["comments"][0]["updatedAt"] = "2026-02-01T00:00:00Z"
        new["comments"][1]["id"] = "new conversation ID"
        thread = new["reviewThreads"][0]
        thread.update(isResolved=False, isOutdated=True)
        thread["comments"].append(dict(thread["comments"][0], id="new reply ID"))

        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            package = shutil.copytree(SCRIPTS.parent, base / "installed",
                                      ignore=shutil.ignore_patterns("__pycache__"))
            before, after = base / "sensitive-before", base / "sensitive-after"
            before.write_text(json.dumps(old))
            after.write_text(json.dumps(new))

            def run():
                return subprocess.run(
                    [sys.executable, "-I", package / "scripts/compare_feedback.py", before, after],
                    cwd=base, capture_output=True, text=True,
                )

            files = set(base.rglob("*"))
            result = run()
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), {
                "pullRequest": ["baseRefName", "baseRefOid", "headRefOid", "state"],
                "comments": [
                    {"before": 0}, {"before": 1, "after": 0, "fields": ["updatedAt"]}, {"after": 1},
                ],
                "reviews": [],
                "reviewThreads": [{
                    "before": 0, "after": 0, "fields": ["isOutdated", "isResolved"],
                    "comments": [{"after": 1}],
                }],
            })
            self.assertEqual(set(base.rglob("*")), files)
            self.assertEqual(before.read_text(), json.dumps(old))
            self.assertEqual(after.read_text(), json.dumps(new))

            newer = copy.deepcopy(new)
            newer["reviews"][0].update(body="sensitive edit", state="DISMISSED")
            newer["reviewThreads"][0]["comments"][0]["body"] = "sensitive reply"
            newer["reviewThreads"][0]["comments"].pop()
            before.write_text(json.dumps(new))
            after.write_text(json.dumps(newer))
            result = run()
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), {
                "pullRequest": [], "comments": [],
                "reviews": [{"before": 0, "after": 0, "fields": ["body", "state"]}],
                "reviewThreads": [{"before": 0, "after": 0, "comments": [
                    {"before": 0, "after": 0, "fields": ["body"]}, {"before": 1},
                ]}],
            })

            # A newly visible thread includes its root comment, even without a line anchor.
            newer["reviewThreads"] = []
            before.write_text(json.dumps(newer))
            delta = json.loads(run().stdout)
            self.assertEqual(delta["reviewThreads"], [{"after": 0, "comments": [{"after": 0}]}])
            before.write_text(after.read_text())
            self.assertEqual(json.loads(run().stdout), {k: [] for k in ("pullRequest", *KEYS)})

    def test_first_reader_format_and_file_level_white_space_path(self):
        current = self.export()
        current["reviewThreads"][0].update(path=" ", line=None, originalLine=None)
        legacy = copy.deepcopy(current)
        del legacy["pullRequest"]["author"]
        unknown = copy.deepcopy(current)
        unknown["pullRequest"]["author"] = None
        with tempfile.TemporaryDirectory() as folder:
            before, after = Path(folder) / "before", Path(folder) / "after"
            for old, new, expected in [
                (legacy, current, {"before": ["pullRequest.author"]}),
                (unknown, legacy, {"after": ["pullRequest.author"]}),
                (legacy, legacy, {"before": ["pullRequest.author"], "after": ["pullRequest.author"]}),
                (unknown, current, None),
            ]:
                before.write_text(json.dumps(old))
                after.write_text(json.dumps(new))
                run = subprocess.run(
                    [sys.executable, SCRIPTS / "compare_feedback.py", before, after],
                    capture_output=True, text=True,
                )
                self.assertEqual(run.returncode, 0, run.stderr)
                delta = json.loads(run.stdout)
                self.assertEqual(delta.pop("uncollected", None), expected)
                self.assertEqual(delta.pop("pullRequest"), [] if expected else ["author"])
                self.assertEqual(delta, {key: [] for key in KEYS})

        del legacy["pullRequest"]["headRepository"]
        self.check_invalid_comparison(current, json.dumps(legacy))
        extended = copy.deepcopy(current)
        extended["pullRequest"]["extra"] = "sensitive value"
        self.check_invalid_comparison(current, json.dumps(extended))
        current["reviewThreads"][0]["path"] = ""
        self.check_invalid_comparison(current, json.dumps(current))

    def test_comparison_rejects_malformed_and_wrong_scope_privately(self):
        old = self.export()
        for path, value in [
            (("pullRequest", "id"), "sensitive other PR"),
            (("pullRequest", "url"), "https://other.org/up/project/pull/7"),
            (("pullRequest", "baseRepository"), {"nameWithOwner": "wrong/repo"}),
            (("pullRequest", "number"), 8),
            (("comments", 0, "id"), old["comments"][1]["id"]),
            (("reviews", 0, "state"), ""),
            (("reviewThreads", 0, "comments"), None),
            (("reviewThreads", 0, "isResolved"), 0),
            (("reviewThreads", 0, "comments", 0, "id"), old["reviews"][0]["id"]),
        ]:
            new = copy.deepcopy(old)
            obj = new
            for key in path[:-1]:
                obj = obj[key]
            obj[path[-1]] = value
            with self.subTest(path=path):
                self.check_invalid_comparison(old, json.dumps(new))
        new = copy.deepcopy(old)
        del new["reviews"][0]["commit"]
        self.check_invalid_comparison(old, json.dumps(new))
        self.check_invalid_comparison(old, json.dumps(old).replace('"state":', '"state": null,"state":', 1))
        self.check_invalid_comparison(old, '{"sensitive":')
        self.check_invalid_comparison(old, None)

    def check_invalid_comparison(self, old, raw):
        with tempfile.TemporaryDirectory() as folder:
            before, after = [Path(folder) / ("sensitive-" + suffix) for suffix in ("first", "last")]
            before.write_text(json.dumps(old))
            if raw is not None:
                after.write_text(raw)
            result = subprocess.run(
                [sys.executable, SCRIPTS / "compare_feedback.py", before, after],
                cwd=folder, capture_output=True, text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")
            self.assertIn("Cannot compare", result.stderr)
            for secret in ("sensitive", "Traceback", folder, "example.org"):
                self.assertNotIn(secret, result.stderr)

    def test_host_and_pr_binding(self):
        for url in [
            "https://other.org/up/project/pull/7",
            "https://example.org@other.org/up/project/pull/7",
            "https://example.org/up/project/pull/8",
            "https://example.org/another/project/pull/7",
            "http://example.org/up/project/pull/7",
        ]:
            first = response("comments", 1)
            first["data"]["repository"]["pullRequest"]["url"] = url
            self.invoke([first], fail=True)
        self.invoke([], host="example.org/path", fail=True)
        empty = [response(key, 0) for key in KEYS] + [final([0, 0, 0])]
        with patch.dict(adapter.os.environ, GH_HOST="example.org"):
            self.invoke(empty, host=None)
        with patch.dict(adapter.os.environ, GH_HOST="other.org"):
            self.invoke(empty, host="EXAMPLE.ORG")

    def test_each_page_fetched_once_in_base_repo(self):
        for totals in [(1, 1, 101), (201, 101, 1), (0, 0, 0)]:
            with self.subTest(totals=totals):
                expected, responses = [], []
                for key, count in zip(KEYS, totals, strict=True):
                    for start in range(0, max(count, 1), 100):
                        cursor = str(start) if start else None
                        responses.append(response(key, count, cursor))
                        expected.append((key, cursor))
                result, calls = self.invoke([*responses, final(totals)])
                self.assertEqual(calls, [*expected, ("snapshot", None)])
                self.assertEqual(result["pullRequest"], PR)
                for key, count in zip(KEYS, totals, strict=True):
                    self.assertEqual(
                        [r["id"] for r in result[key]],
                        [f"{key}-{i}" for i in range(count)],
                    )

    def test_distinguishes_pr_author_reviewer_and_reply(self):
        reviews = response("reviews", 2)
        review_page = reviews["data"]["repository"]["pullRequest"]["reviews"]
        review, followup = review_page["nodes"]
        review.update(
            author={"login": "reviewer"},
            submittedAt="2025-12-30T00:00:00Z",
            commit={"oid": "previous"},
        )
        followup.update(author=PR["author"], commit={"oid": "head"})
        threads = response("reviewThreads", 1)
        thread_page = threads["data"]["repository"]["pullRequest"]["reviewThreads"]
        thread = thread_page["nodes"][0]
        thread["comments"] = page("reply", 101)
        root = thread["comments"]["nodes"][0]
        root.update(
            author=review["author"],
            originalCommit=review["commit"],
            replyTo=None,
            pullRequestReview={"id": review["id"]},
        )
        tail = page("reply", 101, "100")
        tail["nodes"][0].update(
            author=PR["author"],
            createdAt="2025-12-31T00:00:00Z",
            replyTo={"id": root["id"]},
            pullRequestReview={"id": followup["id"]},
        )
        result, _ = self.invoke(
            [
                response("comments", 0),
                reviews,
                threads,
                {"data": {"node": {"id": thread["id"], "comments": tail}}},
                final((0, 2, 1)),
            ]
        )
        review, followup = result["reviews"]
        comments = result["reviewThreads"][0]["comments"]
        root, reply = comments[0], comments[-1]
        self.assertEqual(review["author"], {"login": "reviewer"})
        self.assertIsNone(root["replyTo"])
        self.assertEqual(root["pullRequestReview"]["id"], review["id"])
        self.assertEqual(root["author"], review["author"])
        self.assertEqual(root["originalCommit"], review["commit"])
        self.assertEqual(reply["replyTo"]["id"], root["id"])
        self.assertEqual(reply["pullRequestReview"]["id"], followup["id"])
        self.assertEqual(reply["author"], result["pullRequest"]["author"])
        self.assertEqual(reply["author"], followup["author"])
        self.assertNotEqual(reply["author"], review["author"])
        self.assertEqual(review["commit"]["oid"], "previous")
        self.assertEqual(result["pullRequest"]["headRefOid"], "head")

    def test_nested_replies_and_overlapping_pages(self):
        threads = response("reviewThreads", 2)
        last = threads["data"]["repository"]["pullRequest"]["reviewThreads"]["nodes"][1]
        last["comments"] = page("reply", 101)
        tail = page("reply", 101, "100")
        tail["nodes"].insert(0, last["comments"]["nodes"][-1])
        tail["nodes"][-1]["body"] = "withdrawn"
        result, calls = self.invoke(
            [
                response("comments", 0),
                response("reviews", 1),
                threads,
                {"data": {"node": {"id": last["id"], "comments": tail}}},
                final((0, 1, 2)),
            ]
        )
        self.assertEqual(len(calls), 5)
        self.assertEqual(calls[3], ("reviewThreads-1", "100"))
        first, second = result["reviewThreads"]
        self.assertEqual(len(first["comments"]), 1)
        self.assertTrue(second["isResolved"])
        self.assertIsNone(second["line"])
        self.assertEqual(len(second["comments"]), 101)
        self.assertEqual(second["comments"][-1]["body"], "withdrawn")

    def test_stalled_cursor_missing_page_and_partial_access(self):
        stalled = response("comments", 201, "100")
        stalled["data"]["repository"]["pullRequest"]["comments"]["pageInfo"][
            "endCursor"
        ] = "100"
        missing = response("comments", 101)
        missing["data"]["repository"]["pullRequest"]["comments"]["pageInfo"][
            "hasNextPage"
        ] = False
        for responses in [
            [response("comments", 201), stalled],
            [response("comments", 101), response("comments", 101)],
            [missing],
            [{"errors": [{"message": "sensitive"}], **response("comments", 1)}],
            [{"data": {"repository": {"pullRequest": None}}}],
            [FileNotFoundError("sensitive")],
            [subprocess.CalledProcessError(1, "gh", stderr="sensitive")],
        ]:
            with self.subTest(n=len(responses)):
                self.invoke(responses, fail=True)

    def test_missing_fields_are_not_silently_treated_as_blank(self):
        for index, field in enumerate(("body", "state", "isOutdated")):
            responses = [response(key, 1) for key in KEYS[: index + 1]]
            page = responses[-1]["data"]["repository"]["pullRequest"][KEYS[index]]
            del page["nodes"][0][field]
            self.invoke(responses, fail=True)

    def test_invalid_content_aborts_without_partial_output(self):
        for index, field, value in [
            (0, "body", None),
            (0, "url", 123),
            (1, "state", True),
            (2, "path", ""),
        ]:
            with self.subTest(field=field):
                page_data = page(KEYS[index], 1)
                page_data["nodes"][0][field] = value
                with self.assertRaises(adapter.Incomplete):
                    adapter.collect(KEYS[index], page_data, self.fail)

    def test_final_read_rejects_drift(self):
        for change in [
            {"baseRefName": "release"},
            {"baseRefOid": "advanced"},
            {"headRefOid": "pushed"},
            {"baseRepository": {"nameWithOwner": "fork/project"}},
            {"comments": {"totalCount": 2}},
        ]:
            with self.subTest(change=change):
                self.invoke(
                    [*(response(k, 1) for k in KEYS), final((1, 1, 1), **change)],
                    fail=True,
                )


if __name__ == "__main__":
    unittest.main()
