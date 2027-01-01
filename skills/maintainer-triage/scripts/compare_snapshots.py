"""Compare two local maintainer snapshots without inferring missing items' states."""

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

SCOPE = {"repository", "target", "viewer", "maintainer", "scope"}
LISTS = {"assignees", "reviewers", "teams", "labels"}
FIELDS = LISTS | {
    "state",
    "head",
    "base",
    "base_tip",
    "draft",
    "review",
    "merge",
    "ci",
    "ci_revision",
}


def unique_keys(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError("Duplicate JSON field")
        fields[key] = value
    return fields


def text(value):
    return isinstance(value, str) and bool(value.strip())


def item_key(row):
    if not isinstance(row, dict) or set(row) - FIELDS - {"kind", "number", "id"}:
        raise ValueError("Invalid item fields")
    kind, number = row.get("kind"), row.get("number")
    if kind not in ("pr", "issue") or ("number" in row) == ("id" in row):
        raise ValueError("Expected a PR or issue with one identifier")
    if "number" in row and type(number) is int and number > 0:
        ident = f"{kind}#{number}"
    elif text(row.get("id")):
        ident = f"{kind}:{row['id']}"
    else:
        raise ValueError("Expected a positive number or a stable string ID")
    return ident


def observations(row):
    kind = row["kind"]
    if "state" not in row or (kind == "issue" and row["state"] == "merged"):
        raise ValueError("Missing or invalid state")

    observed = {}
    for key in FIELDS:
        value = row.get(key)
        if value is None:
            continue
        if key in LISTS:
            if not isinstance(value, list) or not all(map(text, value)):
                raise ValueError("Expected a list of strings")
            value = set(value)
        elif key == "draft":
            if type(value) is not bool:
                raise ValueError("Expected a boolean draft flag")
        elif not text(value):
            raise ValueError("Expected a nonempty observation")
        observed[key] = value
    return observed


def index(items):
    rows = {}
    for row in items:
        ident = item_key(row)
        if ident in rows:
            raise ValueError("Duplicate item identity")
        rows[ident] = observations(row)
    return rows


def read_snapshot(path):
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
    if not isinstance(data, dict) or set(data) != SCOPE | {
        "captured_at",
        "complete",
        "items",
    }:
        raise ValueError("Unexpected or missing snapshot fields")
    if not all(text(data[key]) for key in SCOPE):
        raise ValueError("Missing scope or identity")
    if type(data["complete"]) is not bool or not isinstance(data["items"], list):
        raise ValueError("Expected a coverage flag and an item list")
    stamp = data["captured_at"]
    if not text(stamp) or "T" not in stamp:
        raise ValueError("Expected an ISO timestamp")
    try:
        # Python 3.10 requires an explicit UTC offset.
        if stamp.endswith("Z"):
            stamp = stamp[:-1] + "+00:00"
        captured = datetime.fromisoformat(stamp)
    except ValueError:
        raise ValueError("Invalid timestamp") from None
    if captured.tzinfo is None:
        raise ValueError("Missing timestamp offset")
    return (
        {key: data[key] for key in SCOPE},
        captured,
        data["complete"],
        index(data["items"]),
    )


def feedback_metadata(path, repository, number):
    """Read just the identifying fields. This check cannot establish discussion coverage."""
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
    pr = data.get("pullRequest") if isinstance(data, dict) else None
    if not isinstance(pr, dict):
        raise ValueError("Expected a GitHub feedback export")
    base = pr.get("baseRepository")
    if not (
        re.fullmatch(r"[a-z0-9.-]+/[\w.-]+/[\w.-]+", repository, re.I | re.ASCII)
        and type(pr.get("number")) is int and pr["number"] == number
        and isinstance(base, dict) and text(base.get("nameWithOwner"))
        and base["nameWithOwner"].lower() == repository.split("/", 1)[1].lower()
        and text(pr.get("url"))
        and pr["url"].lower() == f"https://{repository.lower()}/pull/{number}"
        and text(pr.get("id"))
    ):
        raise ValueError("Check the feedback host, destination repository and PR number")
    return {
        "head": pr.get("headRefOid"), "base": pr.get("baseRefName"),
        "base_tip": pr.get("baseRefOid"), "state": pr.get("state"),
    }


def revision(value):
    return text(value) and re.fullmatch(r"[a-fA-F0-9]{40}(?:[a-fA-F0-9]{24})?", value)


def comparable(field, value):
    if not text(value):
        return None
    if field == "state":
        return value.lower() if value.lower() in ("open", "merged", "closed") else None
    if field in ("head", "base_tip", "ci_revision"):
        return value.lower() if revision(value) else None
    return value


def handoff(scope, complete, old, new, selection):
    raw_number, path = selection
    if not re.fullmatch("[1-9][0-9]*", raw_number):
        raise ValueError("Select a positive PR number")
    key = f"pr#{raw_number}"
    if key not in new:
        raise ValueError("PR absent from the second snapshot. Recheck it directly")
    now = new[key]
    feedback = feedback_metadata(Path(path), scope["repository"], int(raw_number))
    if scope["target"] != "*":
        for row in (old.get(key, {}), now):
            if "base" in row and row["base"] != scope["target"]:
                raise ValueError("Check the selected PR against the target filter")
    unknown, mismatch = [], []
    for field, value in feedback.items():
        observed = comparable(field, now.get(field))
        expected = comparable(field, value)
        if field == "base" and expected and scope["target"] not in ("*", expected):
            mismatch.append(field)
        elif observed is None or expected is None:
            unknown.append(field)
        elif expected != observed:
            mismatch.append(field)

    ci = "unknown"
    if "ci" in now and revision(now.get("ci_revision")) and revision(now.get("head")):
        ci = "head" if now["ci_revision"].lower() == now["head"].lower() else "other"
    result = {
        "pr": key, "complete": complete, "seen_before": key in old,
        "state": comparable("state", now.get("state")),
        "ci_revision": ci, "mismatch": mismatch, "unknown": unknown,
    }
    if key in old:
        def normalized(row):
            return {k: comparable(k, v) or v for k, v in row.items()}

        result.update(difference(normalized(old[key]), normalized(now)))
    return result


def difference(before, after):
    return {
        "changed": sorted(k for k in before.keys() & after.keys() if before[k] != after[k]),
        "became_unknown": sorted(before.keys() - after.keys()),
        "became_known": sorted(after.keys() - before.keys()),
    }


def compare(previous, current, selection=None):
    old_scope, first, old_complete, old = read_snapshot(previous)
    new_scope, last, new_complete, new = read_snapshot(current)
    if old_scope != new_scope:
        raise ValueError("Scope or identity changed")
    if last <= first:
        raise ValueError("Expected a strictly newer second capture")
    if selection:
        return handoff(new_scope, old_complete and new_complete, old, new, selection)

    changed, lost, gained, same = {}, {}, {}, []
    for key in sorted(old.keys() & new.keys()):
        delta = difference(old[key], new[key])
        if fields := delta["changed"]:
            changed[key] = fields
        if missing := delta["became_unknown"]:
            lost[key] = missing
        if visible := delta["became_known"]:
            gained[key] = visible
        if not any(delta.values()):
            same.append(key)
    return {
        "complete": old_complete and new_complete,
        "only_before": sorted(old.keys() - new.keys()),
        "only_after": sorted(new.keys() - old.keys()),
        "changed": changed,
        "became_unknown": lost,
        "became_known": gained,
        "no_observed_change": same,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("current", type=Path)
    parser.add_argument("--handoff", nargs=2, metavar=("PR_NUMBER", "FEEDBACK_JSON"),
                        help="Compare just this PR and check a GitHub export against the second capture")
    args = parser.parse_args()
    try:
        report = compare(args.previous, args.current, args.handoff)
    except (OSError, UnicodeError, json.JSONDecodeError, RecursionError):
        parser.error("Unable to read a UTF-8 JSON input")
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))
    return 1 if args.handoff and (report["mismatch"] or report["unknown"]) else 0


if __name__ == "__main__":
    sys.exit(main())
