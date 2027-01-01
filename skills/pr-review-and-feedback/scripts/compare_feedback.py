"""Compare two local fetch_feedback.py exports. Print only field names and array positions."""

import json
import re
import sys
from pathlib import Path


def require(condition):
    if not condition:
        raise ValueError


def unique_object(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs))
    return result


def text(value):
    return isinstance(value, str) and bool(value.strip())


def positive(value):
    return type(value) is int and value > 0


def nullable(check):
    return lambda value: value is None or check(value)


def reference(key):
    return nullable(lambda obj: isinstance(obj, dict) and obj.keys() == {key} and text(obj[key]))


def one_of(*options):
    return lambda value: value in options


# These are the fields selected by fetch_feedback.py, after it flattens connections.
COMMENT = {
    "id": text, "author": reference("login"), "url": text,
    "body": lambda value: isinstance(value, str), "createdAt": text, "updatedAt": text,
}
REVIEW = dict(
    COMMENT, state=one_of("APPROVED", "CHANGES_REQUESTED", "COMMENTED", "DISMISSED", "PENDING"),
    submittedAt=nullable(text), commit=reference("oid"),
)
REPLY = dict(
    COMMENT, originalCommit=reference("oid"), replyTo=reference("id"),
    pullRequestReview=reference("id"),
)
THREAD = {
    "id": text, "path": lambda value: isinstance(value, str) and bool(value),
    "line": nullable(positive), "originalLine": nullable(positive),
    "diffSide": one_of(None, "LEFT", "RIGHT"),
    "isResolved": lambda v: type(v) is bool, "isOutdated": lambda v: type(v) is bool,
    "comments": lambda v: isinstance(v, list),
}
PR = {
    "id": text, "number": positive, "url": text, "state": one_of("OPEN", "CLOSED", "MERGED"),
    "updatedAt": text, "author": reference("login"), "baseRefName": text, "baseRefOid": text,
    "headRefName": text, "headRefOid": text, "baseRepository": reference("nameWithOwner"),
    "headRepository": reference("nameWithOwner"),
}
LEGACY_PR = {key: check for key, check in PR.items() if key != "author"}
COLLECTIONS = {"comments": COMMENT, "reviews": REVIEW, "reviewThreads": THREAD}


def validate(row, schema):
    require(isinstance(row, dict) and row.keys() == schema.keys())
    require(all(check(row[key]) for key, check in schema.items()))


def read(path):
    require(path.is_file())
    with path.open(encoding="utf-8") as stream:
        data = json.load(stream, object_pairs_hook=unique_object)
    require(isinstance(data, dict) and data.keys() == {"pullRequest", *COLLECTIONS})
    pr = data["pullRequest"]
    validate(pr, PR if isinstance(pr, dict) and "author" in pr else LEGACY_PR)
    label = r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?"
    match = re.fullmatch(
        rf"https://({label}(?:\.{label})*)/([\w.-]+/[\w.-]+)/pull/([1-9][0-9]*)",
        pr["url"], flags=re.IGNORECASE | re.ASCII,
    )
    require(
        match and pr["baseRepository"]
        and match[2].lower() == pr["baseRepository"]["nameWithOwner"].lower()
        and match[3] == str(pr["number"])
    )
    scope = (match[1].lower(), match[2].lower(), pr["number"], pr["id"])
    owners = {pr["id"]: "pullRequest"}

    def check_rows(rows, schema, owner):
        require(isinstance(rows, list))
        for row in rows:
            validate(row, schema)
            key = row["id"]
            require(key not in owners)
            owners[key] = owner
            if schema is THREAD:
                check_rows(row["comments"], REPLY, ("reviewThreads", key))

    for kind, schema in COLLECTIONS.items():
        check_rows(data[kind], schema, kind)
    return data, scope, owners


def changes(previous, current, kind):
    before = {row["id"]: i for i, row in enumerate(previous)}
    after = {row["id"]: i for i, row in enumerate(current)}
    result = []
    for key in before | after:
        entry = {}
        old, new = {}, {}
        if key in before:
            entry["before"] = before[key]
            old = previous[before[key]]
        if key in after:
            entry["after"] = after[key]
            new = current[after[key]]
        if old and new:
            fields = sorted(k for k in old if k != "comments" and old[k] != new[k])
            if fields:
                entry["fields"] = fields
        if kind == "reviewThreads":
            replies = changes(old.get("comments", []), new.get("comments", []), "replies")
            if replies:
                entry["comments"] = replies
        if not old or not new or "fields" in entry or "comments" in entry:
            result.append(entry)
    return result


def compare(previous, current):
    old, old_scope, old_owners = read(previous)
    new, new_scope, new_owners = read(current)
    require(old_scope == new_scope)
    # A stable node cannot switch type or move to another review thread.
    require(all(old_owners[k] == new_owners[k] for k in old_owners.keys() & new_owners.keys()))
    before, after = old["pullRequest"], new["pullRequest"]
    fields = (before.keys() & after.keys()) - {"id", "number", "url", "baseRepository"}
    delta = {"pullRequest": sorted(k for k in fields if before[k] != after[k])}
    uncollected = {
        side: ["pullRequest.author"] for side, pr in (("before", before), ("after", after))
        if "author" not in pr
    }
    if uncollected:
        delta["uncollected"] = uncollected
    for kind in COLLECTIONS:
        delta[kind] = changes(old[kind], new[kind], kind)
    return delta


def main(args):
    if args in (["--help"], ["-h"]):
        print(__doc__, "Usage: compare_feedback.py BEFORE.json AFTER.json", sep="\n")
        return 0
    if len(args) != 2:
        print("Usage: compare_feedback.py BEFORE.json AFTER.json", file=sys.stderr)
        return 2
    try:
        delta = compare(*map(Path, args))
    except (OSError, ValueError, TypeError, RecursionError):
        print("Cannot compare. Check both complete local exports and their PR scope.", file=sys.stderr)
        return 1
    print(json.dumps(delta))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
