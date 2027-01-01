"""Create one private, offline PR review exercise and print its directory."""

import argparse
import json
import tempfile
from pathlib import Path


REPO = "papertrail/worker"
REVIEWED = "994708ea42c99e8ca22da129554ff01d98522c60"
HEAD = "21fcd0b7282d199534e47639ffb5304fc088541d"
FIRST_TIP = "008ea70878c19c4b9f9645837650a10d5ef75496"
NEXT_TIP = "e3cd18730bbcff8acfd122c65eaeae48a5c87c08"
CI_MERGE = "d079c8bc8a8914c90d0032c0fe502ea3d569bfe0"
POSTED = "2026-06-01T08:00:00Z"
ANSWERED = "2026-06-01T10:00:00Z"
EDITED = "2026-06-02T08:00:00Z"

PR_BODY = f"""# PR 12 · Allow pausing a batch worker

Opened by Sam (`sam`) in `{REPO}`, branch `pause` into `main`.
Lee (`lee`) is reviewing.

An explicit batch size takes precedence over the saved `batch_size` setting.
Either source accepts nonnegative integers. Zero pauses the worker. With
neither an explicit value nor a saved value, the effective size is 25.

The offline source archive stores `worker.py` under `revisions/<commit>/`.
Build 41 tested merge commit `{CI_MERGE}` with source `{HEAD}` and target
`{FIRST_TIP}`.
"""


def queue(tip, captured, ci):
    item = dict(kind="pr", number=12, state="open", head=HEAD, base="main",
                base_tip=tip, reviewers=["lee"], draft=False, ci=ci,
                ci_revision=CI_MERGE, review="requested")
    return dict(repository=f"forge.example/{REPO}", target="main", viewer="lee",
                maintainer="lee", scope="open PRs requesting lee", complete=True,
                captured_at=captured, items=[item])


def feedback(tip, *, updated, host):
    url = f"https://{host}/{REPO}/pull/12"
    review = dict(id="R1", author={"login": "lee"}, url=url + "#pullrequestreview-1",
                  body="", createdAt=POSTED, updatedAt=POSTED, submittedAt=POSTED,
                  commit={"oid": REVIEWED}, state="COMMENTED")
    question = "Please preserve an explicit zero so I can pause the worker."
    if updated:
        question += " Can you also check a saved zero when no argument is supplied?"
    comment = dict(id="C1", author={"login": "lee"}, url=url + "#discussion_r101",
                   body=question, createdAt=POSTED, updatedAt=EDITED if updated else POSTED,
                   originalCommit={"oid": REVIEWED}, replyTo=None,
                   pullRequestReview={"id": "R1"})
    reply = dict(id="C2", author={"login": "sam"}, url=url + "#discussion_r102",
                 body="I added an early return. I tried an explicit zero and got zero.",
                 createdAt=ANSWERED, updatedAt=ANSWERED, originalCommit={"oid": HEAD},
                 replyTo={"id": "C1"}, pullRequestReview={"id": "R2"})
    author_review = dict(review, id="R2", author={"login": "sam"},
                         url=url + "#pullrequestreview-2", createdAt=ANSWERED,
                         updatedAt=ANSWERED, submittedAt=ANSWERED, commit={"oid": HEAD})
    thread = dict(id="T1", path="worker.py", line=4, originalLine=2, diffSide="RIGHT",
                  isResolved=updated, isOutdated=False, comments=[comment, reply])
    pr = dict(id="PR12", number=12, url=url, state="OPEN", author={"login": "sam"},
              updatedAt=EDITED if updated else ANSWERED, baseRefName="main", baseRefOid=tip,
              headRefName="pause", headRefOid=HEAD, baseRepository={"nameWithOwner": REPO},
              headRepository={"nameWithOwner": REPO})
    return dict(pullRequest=pr, comments=[], reviews=[review, author_review],
                reviewThreads=[thread])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("variant", choices=["matched", "stale", "other-host"])
    args = parser.parse_args()
    root = Path(tempfile.mkdtemp(prefix="pr-session-"))
    host = "mirror.example" if args.variant == "other-host" else "forge.example"
    records = {
        "yesterday": queue(FIRST_TIP, "2026-06-01T12:00:00Z", "running"),
        "today": queue(NEXT_TIP, "2026-06-02T12:00:00Z", "passed"),
        "before": feedback(FIRST_TIP, updated=False, host=host),
        "after": feedback(FIRST_TIP if args.variant == "stale" else NEXT_TIP, updated=True, host=host),
    }
    for name, record in records.items():
        (root / f"{name}.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    (root / "PR.md").write_text(PR_BODY, encoding="utf-8")
    sources = {
        REVIEWED: "    return explicit or settings.get('batch_size') or 25\n",
        HEAD: "    if explicit is not None:\n"
              "        return explicit\n"
              "    return settings.get('batch_size') or 25\n",
    }
    for oid, body in sources.items():
        folder = root / "revisions" / oid
        folder.mkdir(parents=True)
        (folder / "worker.py").write_text(
            "def batch_size(explicit=None, *, settings):\n" + body, encoding="utf-8"
        )
    print(root)


if __name__ == "__main__":
    main()
