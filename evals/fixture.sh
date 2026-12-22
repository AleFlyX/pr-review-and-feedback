#!/bin/sh
# Create a disposable, local Git history for an independent review.
set -eu
src=$(cd "$(dirname "$0")" && pwd)/fixtures
case "${1:-}" in
    first|second|third) ;;
    *) echo 'usage: sh evals/fixture.sh first|second|third' >&2; exit 2 ;;
esac
dir=$(mktemp -d)
cd "$dir"
git init -q -b main
git config user.name Example
git config user.email example@example.invalid
git config commit.gpgsign false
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
printf '%s\n' "$dir"
