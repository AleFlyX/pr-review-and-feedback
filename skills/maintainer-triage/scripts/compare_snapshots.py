"""Compare two local maintainer snapshots without inferring missing items' states."""

import argparse
import json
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


def compare(previous, current):
    old_scope, first, old_complete, old = read_snapshot(previous)
    new_scope, last, new_complete, new = read_snapshot(current)
    if old_scope != new_scope:
        raise ValueError("Scope or identity changed")
    if last <= first:
        raise ValueError("Expected a strictly newer second capture")

    changed, lost, gained, same = {}, {}, {}, []
    for key in sorted(old.keys() & new.keys()):
        before, after = old[key], new[key]
        fields = sorted(
            k for k in before.keys() & after.keys() if before[k] != after[k]
        )
        if fields:
            changed[key] = fields
        if missing := before.keys() - after.keys():
            lost[key] = sorted(missing)
        if visible := after.keys() - before.keys():
            gained[key] = sorted(visible)
        if not (fields or missing or visible):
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
    args = parser.parse_args()
    try:
        report = compare(args.previous, args.current)
    except (OSError, UnicodeError, json.JSONDecodeError):
        parser.error("Unable to read a UTF-8 JSON snapshot")
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
