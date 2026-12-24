#!/bin/sh
# Create a disposable, local Git history for an independent review.
set -eu
# Never inherit a calling Git hook's working tree, object store or index.
local_vars=$(git rev-parse --local-env-vars)
for var in $local_vars; do unset "$var"; done
unset GIT_TEMPLATE_DIR
src=$(cd "$(dirname "$0")" && pwd)/fixtures
case "${1:-}" in
    first|second|third|batch) ;;
    *) echo 'usage: sh evals/fixture.sh first|second|third|batch' >&2; exit 2 ;;
esac
dir=$(mktemp -d)
cd "$dir"
git init -q -b main
git config user.name Example
git config user.email example@example.invalid
git config commit.gpgsign false
git config tag.gpgsign false
git config core.hooksPath /dev/null
cp "$src/"*.py .
git add inbox.py test_inbox.py
git commit -qm 'Build inbox'
git switch -qc topic
for step in first second third; do
    git apply --unidiff-zero "$src/$step.patch"
    git commit -qam "Update subscriptions ($step)"
    git tag "$step"
    if [ "$step" = "$1" ]; then break; fi
done
if [ "$1" = batch ]; then
    git switch -q main
    git restore --source=topic -- inbox.py
    git commit -qam "Deduplicate active subscriptions"

    cat > source.py <<'PY'
def load(rows):
    return list(rows)
PY
    cat > summary.py <<'PY'
from inbox import inbox
from source import load


def summary(rows):
    items = load(rows)
    return {"emails": inbox(items)}
PY
    cat > test_summary.py <<'PY'
import unittest

from summary import summary


class SummaryTest(unittest.TestCase):
    def test_emails(self):
        rows = [{"active": False}, {"active": True, "email": "a"}]
        self.assertEqual(summary(rows)["emails"], ["a"])
PY
    git add source.py summary.py test_summary.py
    git commit -qm "Summarize a feed"

    git switch -qc stream
    cat > source.py <<'PY'
def load(rows):
    return iter(rows)
PY
    git commit -qam "Load rows lazily"

    git switch -qc counts main
    cat > summary.py <<'PY'
from inbox import inbox
from source import load


def summary(rows):
    items = load(rows)
    return {"received": sum(1 for _ in items), "emails": inbox(items)}
PY
    cat >> test_summary.py <<'PY'

    def test_received(self):
        rows = [{"active": False}, {"active": True, "email": "a"}]
        self.assertEqual(summary(rows)["received"], 2)
PY
    git commit -qam "Include the number of input rows"

    git switch -qc badge
    cat > badge.py <<'PY'
from summary import summary


def badge(rows):
    return str(summary(rows)["received"])
PY
    git add badge.py
    git commit -qm "Display the count"
    git switch -q main
fi
printf '%s\n' "$dir"
