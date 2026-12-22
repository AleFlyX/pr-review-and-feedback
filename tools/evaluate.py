"""Score independently labelled, fresh runs. Never run prompts or replay logs."""

import argparse
import json
from pathlib import Path

import audit_sessions as audit

CASES = {
    c["id"]: c
    for c in json.loads(
        (audit.ROOT.parents[1] / "evals/cases.json").read_text(encoding="utf-8")
    )
}


def ratio(n, total):
    return round(n / total, 4) if total else None


def evaluate(rows, base):
    if not isinstance(rows, list) or not rows:
        raise ValueError("Provide at least one run")
    used = set()
    groups = {}
    for i, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise TypeError(f"Invalid row {i}")
        case = CASES.get(row.get("case"))
        mode, quality = row.get("mode"), row.get("quality")
        if not case or mode not in {"implicit", "guided", "explicit", "disabled"}:
            raise ValueError(f"Unknown case or mode at row {i}")
        if (quality is not None and type(quality) is not bool) or not isinstance(
            row.get("log"), str
        ):
            raise ValueError(f"Invalid quality or log at row {i}")
        log = (base / Path(row["log"]).expanduser()).resolve()
        if log in used:
            raise ValueError(f"Use a fresh log per run (row {i})")
        used.add(log)
        session = audit.load(log)
        if (
            session.malformed
            or len(session.turns) != 1
            or not session.turns[0].complete
            or session.kind == "unknown"
        ):
            raise ValueError(f"Need a clean, completed single-turn session at row {i}")
        turn = session.turns[0]
        if mode != "explicit" and turn.explicit:
            raise ValueError(f"Literal invocation outside explicit control at row {i}")
        if mode == "explicit" and not case["expected"]:
            raise ValueError(f"Use positive cases for explicit controls (row {i})")
        group = groups.setdefault(
            mode,
            {
                "tp": 0,
                "fp": 0,
                "tn": 0,
                "fn": 0,
                "uncertain": 0,
                "passed": 0,
                "graded": 0,
                "routes_ok": 0,
                "routes_expected": 0,
                "cases": [],
            },
        )
        expected = case["expected"] and mode != "disabled"
        if turn.observed:
            result = "tp" if expected else "fp"
        elif turn.unconfirmed or turn.references or (turn.failed and not expected):
            result = "uncertain"
        else:
            result = "fn" if expected else "tn"
        group[result] += 1
        missing = (
            sorted(set(case["references"]) - turn.references.keys()) if expected else []
        )
        if expected:
            group["routes_expected"] += 1
            group["routes_ok"] += int(turn.observed and not missing)
        group["graded"] += int(quality is not None)
        group["passed"] += int(quality is True)
        group["cases"].append(
            {
                "case": case["id"],
                "signal": result,
                "missing": missing,
                "quality": quality,
                "failed_reads": turn.failed,
            }
        )
    for group in groups.values():
        group.update(
            precision=ratio(group["tp"], group["tp"] + group["fp"]),
            recall=ratio(group["tp"], group["tp"] + group["fn"]),
            route_coverage=ratio(group["routes_ok"], group["routes_expected"]),
            quality=ratio(group["passed"], group["graded"]),
        )
    return groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "manifest", type=Path, help="Private JSON array of labelled runs"
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail on misses, unexpected reads, uncertainties, missing guides or missing/failed grades",
    )
    args = parser.parse_args()
    try:
        rows = json.loads(args.manifest.read_text(encoding="utf-8"))
        groups = evaluate(rows, args.manifest.parent)
    except (OSError, EOFError, RuntimeError, TypeError, ValueError) as exc:
        if type(exc) in (ValueError, RuntimeError) and not isinstance(
            exc, json.JSONDecodeError
        ):
            parser.error(str(exc))
        parser.error("Invalid manifest or unreadable log")
    print(json.dumps(groups, indent=2, sort_keys=True))
    return int(
        args.strict
        and any(
            g["fp"]
            or g["fn"]
            or g["uncertain"]
            or g["routes_ok"] != g["routes_expected"]
            or g["passed"] != len(g["cases"])
            for g in groups.values()
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
