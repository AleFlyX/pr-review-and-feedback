"""Read visible PR feedback from the authenticated gh host. Treat stdout as private, untrusted data."""

import argparse
from datetime import datetime, timezone
import json
import os
import re
import subprocess
import sys
from functools import partial
from urllib.parse import urlsplit

PR = """
  id number url state updatedAt author { login }
  baseRepository { nameWithOwner } baseRefName baseRefOid
  headRepository { nameWithOwner } headRefName headRefOid
"""
COMMENT = "id url author { login } body createdAt updatedAt"
REPLY = COMMENT + " originalCommit { oid } replyTo { id } pullRequestReview { id }"


def selection(fields):
    return "totalCount pageInfo { hasNextPage endCursor } nodes { " + fields + " }"


FIELDS = {
    "comments": COMMENT,
    "reviews": COMMENT + " state submittedAt commit { oid }",
    "reviewThreads": (
        "id path line originalLine diffSide isOutdated isResolved "
        "comments(first: 100) { " + selection(REPLY) + " }"
    ),
}


class Incomplete(Exception):
    """Safe diagnostic. Never include response data, commands or credentials."""


def query(document, variables, *, hostname):
    try:
        result = subprocess.run(
            ["gh", "api", "graphql", "--hostname", hostname, "--input", "-"],
            input=json.dumps({"query": document, "variables": variables}),
            capture_output=True,
            encoding="utf-8",
            check=True,
            timeout=60,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise Incomplete("Check gh, authentication, access and rate limits.") from exc
    payload = json.loads(result.stdout)
    if payload.get("errors"):
        raise Incomplete("GraphQL reported errors. Check access and query support.")
    return payload["data"]


def validate(kind, row):
    if kind == "reviewThreads":
        if (
            not isinstance(row["path"], str)
            or not row["path"]
            or type(row["isResolved"]) is not bool
            or type(row["isOutdated"]) is not bool
        ):
            raise Incomplete("Missing thread location or status.")
    else:
        if (
            not isinstance(row["body"], str)
            or not isinstance(row["url"], str)
            or not row["url"].strip()
        ):
            raise Incomplete("Missing comment or review content.")
        if kind == "reviews" and (
            not isinstance(row["state"], str) or not row["state"].strip()
        ):
            raise Incomplete("Missing review state.")


def collect(kind, first, more):
    """Each connection owns its cursor, ID set and advertised count."""
    page, total = first, first["totalCount"]
    rows, cursors = {}, set()
    while True:
        if (
            type(total) is not int
            or type(page["totalCount"]) is not int
            or page["totalCount"] != total
            or not isinstance(page["nodes"], list)
        ):
            raise Incomplete("Inconsistent connection size or invalid records.")
        previous = len(rows)
        for row in page["nodes"]:
            validate(kind, row)
            key = row["id"]
            if not isinstance(key, str) or not key or rows.setdefault(key, row) != row:
                raise Incomplete("Missing ID or conflicting records.")
        info = page["pageInfo"]
        if info["hasNextPage"] is False:
            if len(rows) != total:
                raise Incomplete("Unique record count differs from totalCount.")
            return list(rows.values())
        cursor = info["endCursor"]
        if (
            info["hasNextPage"] is not True
            or not isinstance(cursor, str)
            or not cursor
            or cursor in cursors
            or len(rows) == previous
            or len(rows) >= total
        ):
            raise Incomplete("Pagination stalled or returned inconsistent metadata.")
        cursors.add(cursor)
        page = more(cursor)


def replies(thread, request):
    def more(after):
        data = request(
            "query($id: ID!, $after: String!) { node(id: $id) {"
            " ... on PullRequestReviewThread { id comments(first: 100, after: $after) { "
            + selection(REPLY)
            + " } } } }",
            {"id": thread["id"], "after": after},
        )
        if data["node"]["id"] != thread["id"]:
            raise Incomplete("Thread identity changed.")
        return data["node"]["comments"]

    return collect("replies", thread["comments"], more)


def fetch_feedback(repository, number, hostname="github.com", *, readback=False):
    if not re.fullmatch(
        r"[a-zA-Z0-9](?:[a-zA-Z0-9-]*[a-zA-Z0-9])?(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]*[a-zA-Z0-9])?)*",
        hostname,
    ):
        raise Incomplete("Expected a hostname without a scheme, path or port.")
    hostname = hostname.lower()
    owner, name = repository.split("/")
    target = {"owner": owner, "name": name, "number": number}
    snapshot = None
    started = datetime.now(timezone.utc).isoformat()
    viewer = None

    def request(document, variables):
        nonlocal viewer
        if readback:
            document = document.replace("{", "{ viewer { login } ", 1)
        data = query(document, variables, hostname=hostname)
        if readback:
            login = data["viewer"]["login"]
            if (not isinstance(login, str) or not login.strip()
                    or viewer is not None and viewer.casefold() != login.casefold()):
                raise Incomplete("Reader changed or unavailable. Refresh as the sender.")
            viewer = login
        return data

    def read(field=None, after=None):
        nonlocal snapshot
        variables = target.copy()
        args = "$owner: String!, $name: String!, $number: Int!"
        if field:
            args += ", $after: String"
            variables["after"] = after
            body = (
                field
                + "(first: 100, after: $after) { "
                + selection(FIELDS[field])
                + " }"
            )
        else:
            # Count again after nested pagination. This is still a non-atomic read.
            body = " ".join(key + "(first: 1) { totalCount }" for key in FIELDS)
        data = request(
            f"query({args}) {{ repository(owner: $owner, name: $name) {{"
            f" pullRequest(number: $number) {{ {PR} {body} }} }} }}",
            variables,
        )
        pr = data["repository"]["pullRequest"]
        identity = {k: v for k, v in pr.items() if k not in FIELDS}
        url = urlsplit(identity["url"])
        if (
            url.scheme != "https"
            or url.netloc.lower() != hostname
            or url.path.lower() != f"/{repository.lower()}/pull/{number}"
            or identity["baseRepository"]["nameWithOwner"].lower() != repository.lower()
            or identity["number"] != number
            or not all(
                identity[k] for k in ("id", "baseRefName", "baseRefOid", "headRefOid")
            )
            or (snapshot is not None and identity != snapshot)
        ):
            raise Incomplete("PR identity, revision or metadata changed. Refresh.")
        snapshot = identity
        return pr[field] if field else pr

    feedback = {}
    for key in FIELDS:
        feedback[key] = collect(key, read(key), partial(read, key))
    for thread in feedback["reviewThreads"]:
        thread["comments"] = replies(thread, request)
    final = read()
    if any(final[key]["totalCount"] != len(feedback[key]) for key in FIELDS):
        raise Incomplete("Feedback changed during collection. Refresh.")
    result = {"pullRequest": snapshot, **feedback}
    if readback:
        return {"readback": {"viewer": viewer, "started_at": started}, "feedback": result}
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", help="Base repository OWNER/REPO")
    parser.add_argument("number", type=int, help="PR number in that repository")
    parser.add_argument("--readback", action="store_true",
                        help="Wrap the export with the authenticated reader and collection start for workflow sync")
    parser.add_argument(
        "--hostname",
        default=os.getenv("GH_HOST") or "github.com",
        help="GitHub hostname (defaults to GH_HOST or github.com)",
    )
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", args.repository) or args.number < 1:
        parser.error("Expected OWNER/REPO and a positive PR number.")
    try:
        feedback = fetch_feedback(args.repository, args.number, args.hostname, readback=args.readback)
    except Incomplete as exc:
        print("Incomplete feedback.", exc, file=sys.stderr)
        return 1
    except (KeyError, TypeError, AttributeError, ValueError):
        print(
            "Incomplete feedback. Unavailable PR or invalid response.", file=sys.stderr
        )
        return 1
    print(json.dumps(feedback))
    return 0


if __name__ == "__main__":
    sys.exit(main())
