# Prepare a contribution

## Bound the change

- Check the relevant project and directory guidance, contribution guide, PR template and target branch policy. Use current project evidence to resolve conventions. A default branch or an old PR is only a clue.
- Check what the latest target and related contributions already cover. If work overlaps, identify the remaining behavior or test that justifies this change. Confirm the target repository before choosing a remote.
- State the intended outcome or explicitly requested set of outcomes and name likely distractions to leave out. Map each acceptance condition to a check. For fixes, capture the failure on the relevant baseline when feasible.
- Before choosing a solution, follow one input through the existing caller, decision and observable effect, including a later read when relevant. For a feature, find the nearest working example and where its assumptions stop applying. For a fix, find the first departure from the contract. Inspect existing tests and search by behavior for equivalent helpers.
- If another consumer, writer or recovery path can change the design, [trace it in parallel](trace-behavior.md) before editing the affected code. Be able to explain where the fix belongs, what must stay unchanged and which check distinguishes the options. Keep research-only requests read-only.

## Demonstrate the behavior

Prefer a regression test that fails for the expected reason before the change and passes after it. Compare equivalent inputs, configuration and dependencies. Check the closest supported alternative and an unaffected path. When a baseline run is infeasible, record the evidence you used. Check the state users will rely on, including failure paths, cleanup and persisted results where relevant.

Use [Code quality](code-quality.md) for risks in the touched paths, including the minimum supported dependency version when adopting a new API. Check which local, submission and integration rules apply. A fast changed-file check may cover only part of a required full run. Protect unrelated work by isolating checks that can rewrite files. Report any remaining gap.

## UI changes

Follow applicable project UI rules. For local verification, keep evidence private. When preparing a visible PR, only if no rules apply, draft one screenshot comment unless the user limits the deliverable. If comments are unavailable, supply the evidence privately. For nonvisual behavior use an appropriate functional check.

## Check the right snapshot

In Git, inspect the worktree and index separately before committing. Untracked files appear in status. Review their contents deliberately before staging specific paths. Respect other people's staged changes.

```sh
git status --short
git diff
git diff --cached
git diff --cached --check
```

For an existing PR, resolve the actual current target and reviewed tip to verified commits. With BASE and HEAD_SHA set to those commits, inspect what the topic introduced and which commits it carries.

```sh
git diff --stat "$BASE...$HEAD_SHA"
git diff --check "$BASE...$HEAD_SHA"
git diff "$BASE...$HEAD_SHA"
git log --oneline "$BASE..$HEAD_SHA"
```

If history is incomplete, obtain the missing comparison or use the host's diff and state any coverage limit. A comparison of two branch tips can include work that happened only on the target. A committed diff omits pending local work. Confirm that the host's comparison matches your review when the target changed. Revisit overlap and integration if the target advanced during the work.

## Hand off

- Follow the actual template, mark applicability honestly and verify links, counts, target branch and cited revisions after rebases. Historical links may intentionally refer to old revisions.
- Report relevant test commands, results, skipped checks and environment limitations. Distinguish pending, absent, failed and passed CI. Attribute an unrelated failure only with evidence. A draft can precede CI.
- Fix or retract serious regressions you introduced within the authorized scope. Otherwise flag them as unresolved blockers. Disclosing them does not clear them. Describe lesser tradeoffs explicitly for the maintainer to decide.
- If the user requested an independent review, [hand off the finished snapshot](independent-review.md). Verify reported issues yourself before changing the implementation.
- Suggest separate tracking only for consequential independent work. Creating tickets or changing a remote needs the appropriate authorization.
