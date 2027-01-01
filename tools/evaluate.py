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


def reference_summary(trials):
    """Count distinct beyond-minimum guides per run, independent of grading."""
    measured = [r for r in trials if r["extra_references"] is not None]
    counts = [len(r["extra_references"]) for r in measured]
    return {
        "reference_runs": len(measured),
        "extra_reference_runs": sum(map(bool, counts)),
        "extra_reference_count": sum(counts) if measured else None,
        "extra_reference_bytes": (
            sum(r["extra_reference_bytes"] for r in measured) if measured else None
        ),
    }


def same_bytes(first, second):
    with first.open("rb") as left, second.open("rb") as right:
        while True:
            block = left.read(65536)
            if block != right.read(65536):
                return False
            if not block:
                return True


def direct_path(path):
    # Older Python versions include the private path in a symlink-loop exception.
    try:
        return not path.is_symlink() and path.resolve() == path
    except (OSError, RuntimeError):
        return False


def absent(path):
    try:
        path.lstat()
    except FileNotFoundError:
        return True
    return False


def file_matches(action, old, new):
    if action == "absent":
        return direct_path(new) and absent(new)
    if not direct_path(new) or not new.is_file():
        return False
    if action == "create":
        return new.stat().st_size > 0
    if old.samefile(new):
        raise ValueError("Use independent copies of the fixture files")
    if action == "preserve":
        return same_bytes(old, new)
    return new.stat().st_size > 0 and not same_bytes(old, new)


def fixture_roots(spec, base):
    roots = []
    for field in ("before", "after"):
        if not isinstance(spec.get(field), str) or not spec[field].strip():
            raise ValueError("Expected before and after directories")
        root = base / spec[field]
        if root.is_symlink() or not root.is_dir():
            raise ValueError("Expected plain fixture directories")
        roots.append(root.resolve())
    before, after = roots
    if before.samefile(after):
        raise ValueError("Keep a separate baseline directory")
    return before, after


FILE_ACTIONS = ("preserve", "rewrite", "create", "absent")


def fixture_checks(spec, before=None):
    """Validate the plan and, when supplied, the seed before spending a model run."""
    seen, checks = set(), []
    for action in FILE_ACTIONS:
        paths = spec.get(action, [])
        if not isinstance(paths, list):
            raise TypeError("Expected a list of fixture paths")
        for number, raw in enumerate(paths, 1):
            if not isinstance(raw, str):
                raise TypeError("Expected a fixture path")
            name = Path(raw)
            if not name.parts or name.anchor or ".." in name.parts or name in seen:
                raise ValueError("Expected distinct, relative fixture paths")
            seen.add(name)
            if before is not None:
                old = before / name
                missing = action in ("create", "absent")
                if not direct_path(old) or not (
                    absent(old) if missing else old.is_file()
                ):
                    raise ValueError("Fixture baseline conflicts with file expectation")
            checks.append((action, number, name))
    if not seen:
        raise ValueError("Expected at least one file check")
    return checks


def check_files(spec, base):
    """Check only explicitly listed files in two separate, trusted fixture roots."""
    if not isinstance(spec, dict) or set(spec) - {"before", "after", *FILE_ACTIONS}:
        raise ValueError("Invalid files specification")
    before, after = fixture_roots(spec, base)
    checks = fixture_checks(spec, before)
    failed = [
        {"action": action, "index": number}
        for action, number, name in checks
        if not file_matches(action, before / name, after / name)
    ]
    return {"checked": len(checks), "failed": failed}


def trial(row, i, base, target, used, skills):
    """A missing trace must be declared explicitly and has no read verdict."""
    if "log" in row and row["log"] is None:
        key = row.get("run_id")
        if not isinstance(key, str) or not key.strip() or key in used:
            raise ValueError(
                f"Need a unique run_id for a trial without a log at row {i}"
            )
        used.add(key)
        return None, {}
    if not isinstance(row.get("log"), str) or not row["log"].strip():
        raise ValueError(f"Invalid log at row {i}")
    log = (base / Path(row["log"]).expanduser()).resolve()
    identity = log.stat()
    key = (identity.st_dev, identity.st_ino)
    if key in used:
        raise ValueError(f"Use a fresh log per run (row {i})")
    used.add(key)
    session = audit.load(log, skill=target, skills=skills)
    if (
        session.malformed
        or len(session.turns) != 1
        or not session.turns[0].complete
        or session.kind == "unknown"
    ):
        raise ValueError(f"Need a clean, completed single-turn session at row {i}")
    return session.turns[0], {
        name: turns[0] for name, turns in session.by_skill.items() if name != target
    }


def other_reads(peers, allowed, mode):
    unexpected, uncertain = [], []
    for name, other in peers.items():
        if mode != "disabled" and name in allowed:
            continue
        if other.observed:
            unexpected.append(name)
        elif other.references or other.failed or other.unconfirmed:
            uncertain.append(name)
    return unexpected, uncertain


def read_verdict(turn, expected, require_current):
    if turn is None or (
        require_current
        and turn.observed
        and (turn.body_match != "current" or turn.title_mismatches or turn.alternate_seen)
    ):
        result = "uncertain"
    elif turn.observed:
        result = "tp" if expected else "fp"
    elif turn.unconfirmed or turn.references or (turn.failed and not expected):
        result = "uncertain"
    else:
        result = "fn" if expected else "tn"
    return result


def invocation_evidence(mode, turn, peers, case, i):
    if mode != "explicit" and any(t and t.explicit for t in (turn, *peers.values())):
        raise ValueError(f"Literal invocation outside explicit control at row {i}")
    if (
        mode == "explicit"
        and turn
        and not turn.explicit
        and any(t.explicit for t in peers.values())
    ):
        raise ValueError(f"Different skill named in explicit control at row {i}")
    if mode == "explicit" and not case["expected"]:
        raise ValueError(f"Use positive cases for explicit controls (row {i})")
    if mode != "explicit":
        return None
    if turn and turn.explicit:
        return "mention"
    if turn and turn.signals["injected"]:
        return "injection"
    return "unverified"


def quality_result(row, base, i):
    """File checks may disprove a pass, but cannot establish one."""
    label = row.get("quality")
    if label is not None and type(label) is not bool:
        raise ValueError(f"Invalid quality at row {i}")
    files = check_files(row["files"], base) if "files" in row else None
    if label and files and files["failed"]:
        return False, files
    return label, files


def evaluate(rows, base, *, skill=None, require_current=False, catalogs=None):
    """Score shared cases against this checkout or an explicit catalog per arm."""
    if not isinstance(rows, list) or not rows:
        raise ValueError("Provide at least one run")
    used = set()
    groups = {}
    for i, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise TypeError(f"Invalid row {i}")
        case = CASES.get(row.get("case"))
        mode = row.get("mode")
        if not case or mode not in {"implicit", "guided", "explicit", "disabled"}:
            raise ValueError(f"Unknown case or mode at row {i}")
        target = case.get("skill", audit.SKILL)
        if skill is not None and target != skill:
            continue
        skills = audit.SKILLS if catalogs is None else catalogs.get(row.get("arm"))
        if skills is None:
            raise ValueError(f"Missing package catalog for arm at row {i}")
        if target not in skills:
            raise ValueError(f"Missing target package in catalog at row {i}")
        allowed = case.get("allow_skills", [])
        if not isinstance(allowed, list) or any(
            name not in audit.SKILLS and name not in skills for name in allowed
        ):
            raise ValueError(f"Invalid package in case at row {i}")
        turn, peers = trial(row, i, base, target, used, skills)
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
                "unverified_explicit": 0,
                "unexpected_packages": 0,
                "uncertain_packages": 0,
                "cases": [],
            },
        )
        evidence = invocation_evidence(mode, turn, peers, case, i)
        group["unverified_explicit"] += int(evidence == "unverified")
        # Keep the target's confusion matrix separate from cross-package mistakes.
        # A disabled run is always a no-suite baseline.
        unexpected, uncertain = other_reads(peers, allowed, mode)
        group["unexpected_packages"] += int(bool(unexpected))
        group["uncertain_packages"] += int(bool(uncertain))
        expected = case["expected"] and mode != "disabled"
        result = read_verdict(turn, expected, require_current)
        group[result] += 1
        missing = []
        extras = extra_bytes = None
        if expected and turn:
            minimum = set(case["references"])
            missing = sorted(minimum - turn.references.keys())
            group["routes_expected"] += 1
            group["routes_ok"] += int(
                result == "tp" and not (missing or unexpected or uncertain)
            )
            # A confirmed heading identifies a guide, not how much text was read.
            if result == "tp" and not (
                turn.failed
                or turn.unconfirmed
                or turn.alternate_seen
                or turn.body_match == "legacy"
            ):
                extras = sorted(turn.references.keys() - minimum)
                sizes = skills[target].reference_bytes
                extra_bytes = sum(sizes[name] for name in extras)
        quality, files = quality_result(row, base, i)
        group["graded"] += int(quality is not None)
        group["passed"] += int(quality is True)
        group["cases"].append(
            {
                "case": case["id"],
                "skill": target,
                "explicit_evidence": evidence,
                "unexpected_skills": unexpected,
                "uncertain_skills": uncertain,
                "signal": result,
                "missing": missing,
                "extra_references": extras,
                "extra_reference_bytes": extra_bytes,
                "quality": quality,
                "label": row.get("quality"),
                "files": files,
                "failed_reads": turn.failed if turn else None,
                "edit_signals": turn.edit_signals if turn else None,
                "workspace_signals": dict(turn.workspace_signals) if turn else None,
                "trace_available": turn is not None,
                "body_match": turn.body_match if turn else None,
                "title_mismatches": turn.title_mismatches if turn else None,
                "alternate_seen": turn.alternate_seen if turn else None,
            }
        )
    if not groups:
        raise ValueError("No runs for the selected skill")
    for group in groups.values():
        group.update(
            precision=ratio(group["tp"], group["tp"] + group["fp"]),
            recall=ratio(group["tp"], group["tp"] + group["fn"]),
            route_coverage=ratio(group["routes_ok"], group["routes_expected"]),
            quality=ratio(group["passed"], group["graded"]),
            **reference_summary(group["cases"]),
        )
    return groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--strict-reads",
        action="store_true",
        help="Require all expected reads and no unexpected or uncertain reads",
    )
    parser.add_argument(
        "--strict-quality",
        action="store_true",
        help="Require a passing independent grade for every trial",
    )
    parser.add_argument(
        "--require-current",
        action="store_true",
        help="Treat title-only or historical target reads as uncertain",
    )
    parser.add_argument(
        "manifest", type=Path, help="Private JSON array of labelled runs"
    )
    parser.add_argument(
        "--skill",
        choices=sorted(audit.SKILLS),
        help="score cases for this package only",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail on misses, unexpected reads, uncertainties, missing guides or missing/failed grades",
    )
    args = parser.parse_args()
    try:
        rows = json.loads(args.manifest.read_text(encoding="utf-8"))
        groups = evaluate(
            rows,
            args.manifest.parent,
            skill=args.skill,
            require_current=args.require_current,
        )
    except (OSError, EOFError, RuntimeError, TypeError, ValueError) as exc:
        if type(exc) is ValueError:
            parser.error(str(exc))
        parser.error("Invalid manifest or unreadable trial data")
    print(json.dumps(groups, indent=2, sort_keys=True))
    for g in groups.values():
        if (args.strict or args.strict_quality) and g["passed"] != len(g["cases"]):
            return 1
        if (args.strict or args.strict_reads) and (
            g["fp"]
            or g["fn"]
            or g["uncertain"]
            or g["unverified_explicit"]
            or g["unexpected_packages"]
            or g["uncertain_packages"]
            or g["routes_ok"] != g["routes_expected"]
        ):
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
