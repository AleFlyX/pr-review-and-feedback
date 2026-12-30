"""Inspect two local integrations in temporary Git storage. No checkout or test run."""

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path


def git(repo, *args, conflict_ok=False, reject_warnings=False):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_CONFIG_NOSYSTEM="1",
        GIT_ATTR_NOSYSTEM="1",
        GIT_NO_LAZY_FETCH="1",
        GIT_NO_REPLACE_OBJECTS="1",
        GIT_AUTHOR_NAME="Review",
        GIT_AUTHOR_EMAIL="review@example.invalid",
        GIT_COMMITTER_NAME="Review",
        GIT_COMMITTER_EMAIL="review@example.invalid",
    )
    result = subprocess.run(
        [
            "git",
            "--no-optional-locks",
            "-c",
            "core.attributesFile=" + os.devnull,
            "-c",
            "core.warnAmbiguousRefs=true",
            *args,
        ],
        cwd=repo,
        env=env,
        check=False,
        capture_output=True,
        stdin=subprocess.DEVNULL,
    )
    if conflict_ok and result.returncode == 1:
        return None
    result.check_returncode()
    if reject_warnings and result.stderr:
        raise ValueError(
            "Git warned while resolving a revision. Check full refs or commit IDs."
        )
    return result.stdout.decode("utf-8", "surrogateescape").removesuffix("\n")


def integrate(repo, base, tip):
    if base == tip:
        return base
    # An earlier integration may introduce new versioned merge attributes.
    result = git(
        repo,
        "--attr-source=" + base,
        "merge-tree",
        "--write-tree",
        base,
        tip,
        conflict_ok=True,
    )
    if result is None:
        return None
    return git(repo, "commit-tree", result, "-p", base, "-p", tip, "-m", "Probe")


def describe(repo, target, commit, paths):
    if commit is None:
        return {"status": "conflict"}
    diff = ["diff", "--no-ext-diff", "--no-textconv", "--no-renames"]
    names = git(repo, *diff, "--name-only", "-z", target, commit, "--")
    result = {
        "status": "clean",
        "tree": git(repo, "rev-parse", commit + "^{tree}"),
        "changed": names.split("\0")[:-1],
    }
    if paths:
        result["patch"] = git(
            repo,
            "--attr-source=" + commit,
            "--literal-pathspecs",
            *diff,
            target,
            commit,
            "--",
            *paths,
        )
    return result


def compare(source, refs, paths):
    if git(source, "rev-parse", "--is-shallow-repository") != "false":
        raise ValueError("Full history required")
    target, a, b = [
        git(
            source,
            "rev-parse",
            "--verify",
            "--end-of-options",
            ref + "^{commit}",
            reject_warnings=True,
        )
        for ref in refs
    ]
    objects = git(
        source, "rev-parse", "--path-format=absolute", "--git-path", "objects"
    )
    if "\n" in objects or "\r" in objects:
        raise ValueError("Unsupported object path")
    fmt = git(source, "rev-parse", "--show-object-format")
    with tempfile.TemporaryDirectory(prefix="review-") as folder:
        repo = Path(folder)
        git(repo, "init", "-q", "--bare", "--template=", "--object-format=" + fmt)
        (repo / "objects/info/alternates").write_bytes(os.fsencode(objects) + b"\n")
        left = integrate(repo, target, a)
        right = integrate(repo, target, b)
        states = {
            "A": describe(repo, target, left, paths),
            "B": describe(repo, target, right, paths),
        }
        for name, first, second in (("A+B", left, b), ("B+A", right, a)):
            if first is None:
                states[name] = {"status": "blocked"}
            else:
                merged = integrate(repo, first, second)
                states[name] = describe(repo, target, merged, paths)
        return {
            "commits": {"target": target, "A": a, "B": b},
            "target_tree": git(repo, "rev-parse", target + "^{tree}"),
            "integrations": states,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target")
    parser.add_argument("a", metavar="A")
    parser.add_argument("b", metavar="B")
    parser.add_argument(
        "--patch", nargs="+", metavar="PATH", help="literal paths from root"
    )
    args = parser.parse_args()
    try:
        report = compare(Path.cwd(), [args.target, args.a, args.b], args.patch)
    except subprocess.CalledProcessError:
        parser.error(
            "Git comparison unavailable. Check local commits, --attr-source and merge-tree --write-tree support."
        )
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
