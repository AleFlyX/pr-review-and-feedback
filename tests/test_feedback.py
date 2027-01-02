"""Offline gh responses exercise independent cursors and the JSON CLI contract."""

import io
import json
import re
import subprocess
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
                path="inbox.py",
            )
        else:
            node.update(body="sensitive", url="https://example.org", author=None)
            if key == "reviews":
                node.update(state="COMMENTED")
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
    def invoke(self, responses, *, fail=False, host="example.org", readback=False):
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
            self.assertEqual(bool(re.search(r"\bviewer\s*\{\s*login\s*\}", doc)), readback)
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
                + (["--readback"] if readback else [])
            )
        self.assertEqual(status, int(fail), err.getvalue())
        if fail:
            self.assertEqual(out.getvalue(), "")
            self.assertIn("Incomplete", err.getvalue())
            self.assertNotIn("sensitive", err.getvalue())
            return
        self.assertEqual(err.getvalue(), "")
        return json.loads(out.getvalue()), calls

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

    def test_opt_in_readback_checks_reader_even_on_nested_pages(self):
        threads = response("reviewThreads", 1)
        thread = threads["data"]["repository"]["pullRequest"]["reviewThreads"]["nodes"][0]
        thread["comments"] = page("reply", 101)
        nested = {"data": {"node": {"id": thread["id"], "comments": page("reply", 101, "100")}}}
        pages = [response("comments", 0), response("reviews", 0), threads, nested, final((0, 0, 1))]
        plain, _ = self.invoke(pages)
        for item in pages:
            item["data"]["viewer"] = {"login": "sam"}
        exported, _ = self.invoke(pages, readback=True)
        self.assertEqual(exported["feedback"], plain)
        self.assertEqual(exported["readback"]["viewer"], "sam")
        self.assertTrue(exported["readback"]["started_at"].endswith("+00:00"))
        for item in pages:
            with self.subTest(page=pages.index(item)):
                item["data"]["viewer"] = {"login": "another"}
                self.invoke(pages, readback=True, fail=True)
                item["data"]["viewer"] = {"login": "sam"}
        nested["data"].pop("viewer")
        self.invoke(pages, readback=True, fail=True)


if __name__ == "__main__":
    unittest.main()
