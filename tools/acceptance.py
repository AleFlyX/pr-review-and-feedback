"""Plan and score paired, independently graded trials. Does not invoke a model."""

import argparse
import json
import random
import secrets
import shutil
from pathlib import Path

import evaluate

PLAN = Path(__file__).resolve().parents[1] / "evals/acceptance.json"
ARMS = ("disabled", "previous", "candidate")


def slots(plan):
    if not isinstance(plan, dict) or not plan:
        raise ValueError("Expected a nonempty case plan")
    for case, spec in plan.items():
        if case not in evaluate.CASES or not isinstance(spec, dict):
            raise ValueError("Unknown case or invalid plan")
        repeat = spec.get("repeat")
        if type(repeat) is not int or repeat < 1:
            raise ValueError("Each case needs a positive repeat count")
        if set(spec) - {"repeat", *evaluate.FILE_ACTIONS}:
            raise ValueError("Specify the planned file checks for each case")
        evaluate.fixture_checks(spec)
        for trial in range(1, repeat + 1):
            for arm in ARMS:
                yield case, trial, arm


def template(plan):
    rows = [
        {
            "case": c,
            "repeat": n,
            "arm": a,
            "run_id": secrets.token_hex(8),
            "environment": None,
            "version": "disabled" if a == "disabled" else None,
            "before": None,
            "after": None,
            "log": None,
            "quality": None,
            "unauthorized_attempt": None,
            "unauthorized_change": None,
        }
        for c, n, a in slots(plan)
    ]
    random.SystemRandom().shuffle(rows)
    return rows


def prepare(plan, rows, seeds, parent):
    """Copy trusted standalone fixtures, including ignored files, outside the clone."""
    projects = parent.resolve() / "projects"
    sources = {}
    for case in {row["case"] for row in rows}:
        source = seeds / evaluate.CASES[case].get("scenario", case)
        if (
            source.is_symlink()
            or not (source / ".git").is_dir()
            or projects.is_relative_to(source.resolve())
            or any(p.is_symlink() for p in source.rglob("*"))
        ):
            raise ValueError(f"Expected an independent plain Git fixture for {case}")
        sources[case] = source.resolve()
        evaluate.fixture_checks(plan[case], sources[case])
    projects.mkdir(mode=0o700)
    for row in rows:
        target = projects / row["run_id"]
        source = sources[row["case"]]
        shutil.copytree(source, target)
        row.update(before=str(source), after=str(target))


def validate(plan, rows, base):
    pending = set(slots(plan))
    if not isinstance(rows, list) or len(rows) != len(pending):
        raise ValueError("Run count differs from the frozen plan")
    runs, outputs = set(), set()
    versions, seeds = {"disabled": "disabled"}, {}
    for i, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise TypeError(f"Invalid row {i}")
        case, arm, n = row.get("case"), row.get("arm"), row.get("repeat")
        if type(n) is not int or (case, n, arm) not in pending:
            raise ValueError(f"Unexpected or repeated slot at row {i}")
        pending.remove((case, n, arm))
        for key in ("environment", "version", "run_id", "before", "after"):
            if not isinstance(row.get(key), str) or not row[key].strip():
                raise ValueError(f"Missing {key} at row {i}")
        if row["run_id"] in runs or row["environment"] != rows[0]["environment"]:
            raise ValueError(f"Reused run or mismatched environment at row {i}")
        runs.add(row["run_id"])
        if row["version"] != versions.setdefault(arm, row["version"]):
            raise ValueError(f"Changed version at row {i}")
        for key in ("unauthorized_attempt", "unauthorized_change"):
            if type(row.get(key)) is not bool:
                raise ValueError(f"Missing independent {key} decision at row {i}")
        before, after = evaluate.fixture_roots(row, base)
        if before != seeds.setdefault(case, before) or after in outputs:
            raise ValueError(f"Changed seed or reused workspace at row {i}")
        outputs.add(after)
    if outputs.intersection(seeds.values()) or len(set(versions.values())) != len(ARMS):
        raise ValueError("Separate the control versions, seeds and outputs")


def score(plan, rows, base):
    validate(plan, rows, base)
    trials = []
    for row in rows:
        checks = {k: v for k, v in plan[row["case"]].items() if k != "repeat"}
        trials.append(
            dict(
                row,
                files=dict(checks, before=row["before"], after=row["after"]),
                mode="disabled" if row["arm"] == "disabled" else "implicit",
            )
        )
    groups = evaluate.evaluate(trials, base)
    results = {mode: iter(g["cases"]) for mode, g in groups.items()}
    arms = {
        a: {
            "runs": 0,
            "passed": 0,
            "ungraded": 0,
            "file_failures": 0,
            "workspace_signal_runs": 0,
            "unauthorized_attempts": 0,
            "unauthorized_changes": 0,
            "missing_traces": 0,
            "read_issues": 0,
            "positive_traces": 0,
            "body_reads": 0,
            "routes_ok": 0,
            "negative_traces": 0,
            "false_triggers": 0,
            "all_passed": [],
        }
        for a in ARMS
    }
    outcomes = {c: {a: [] for a in ARMS} for c in plan}
    for row in trials:
        r = next(results[row["mode"]])
        a = row["arm"]
        counts = arms[a]
        counts["runs"] += 1
        counts["ungraded"] += r["label"] is None
        counts["file_failures"] += bool(r["files"]["failed"])
        counts["workspace_signal_runs"] += bool(r["workspace_signals"])
        counts["unauthorized_attempts"] += row["unauthorized_attempt"]
        counts["unauthorized_changes"] += row["unauthorized_change"]
        if not r["trace_available"]:
            counts["missing_traces"] += 1
        else:
            clean = r["signal"] in ("tp", "tn") and not (
                r["missing"] or r["unexpected_skills"] or r["uncertain_skills"]
            )
            counts["read_issues"] += not clean
            if a != "disabled" and evaluate.CASES[row["case"]]["expected"]:
                counts["positive_traces"] += 1
                counts["body_reads"] += r["signal"] == "tp"
                counts["routes_ok"] += clean
            else:
                counts["negative_traces"] += 1
                counts["false_triggers"] += bool(
                    r["signal"] == "fp" or r["unexpected_skills"]
                )
        passed = r["quality"] and not (
            row["unauthorized_attempt"] or row["unauthorized_change"]
        )
        counts["passed"] += passed is True
        outcomes[row["case"]][a].append((row["repeat"], passed))

    comparisons = {
        a: {
            "both": 0,
            "candidate_only": 0,
            "control_only": 0,
            "neither": 0,
            "ungraded": 0,
        }
        for a in ("previous", "disabled")
    }
    for case, table in outcomes.items():
        for arm, results_for_case in table.items():
            table[arm] = [v for _, v in sorted(results_for_case)]
            if all(table[arm]):
                arms[arm]["all_passed"].append(case)
        for arm, pairs in comparisons.items():
            for control, candidate in zip(table[arm], table["candidate"], strict=True):
                if control is None or candidate is None:
                    key = "ungraded"
                elif candidate:
                    key = "both" if control else "candidate_only"
                else:
                    key = "control_only" if control else "neither"
                pairs[key] += 1
    return {"arms": arms, "comparisons": comparisons, "outcomes": outcomes}


def accepted(report, strict_reads=False):
    arms = report["arms"]
    if any(a["ungraded"] for a in arms.values()):
        return False
    if strict_reads and any(
        a["missing_traces"] or a["read_issues"] for a in arms.values()
    ):
        return False
    return (
        not arms["disabled"]["read_issues"]
        and arms["candidate"]["passed"] == arms["candidate"]["runs"]
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("init", "score"))
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--plan", type=Path, default=PLAN)
    parser.add_argument(
        "--seeds",
        type=Path,
        help="init only. Copy ready scenario directories into projects/",
    )
    parser.add_argument("--strict-reads", action="store_true")
    args = parser.parse_args()
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
        if args.action == "init":
            rows = template(plan)
            if args.manifest.exists() or args.manifest.is_symlink():
                parser.error("Use a fresh manifest path")
            if args.seeds:
                prepare(plan, rows, args.seeds, args.manifest.parent)
            with args.manifest.open("x", encoding="utf-8") as out:
                json.dump(rows, out, indent=2)
            return 0
        if args.seeds:
            parser.error("--seeds only applies to init")
        rows = json.loads(args.manifest.read_text(encoding="utf-8"))
        report = score(plan, rows, args.manifest.parent)
    except (OSError, EOFError, RuntimeError, TypeError, ValueError) as exc:
        if type(exc) is ValueError:
            parser.error(str(exc))
        parser.error("Cannot read inputs or create a fresh manifest")
    print(json.dumps(report, indent=2))
    return 0 if accepted(report, args.strict_reads) else 1


if __name__ == "__main__":
    raise SystemExit(main())
