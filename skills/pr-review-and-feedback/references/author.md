# Prepare a contribution

## Bound the change

When using the [private workflow](workflow.md), look up verified examples by path and behavior before planning. Replay relevant ones against today's baseline. Save the chosen acceptance checks before implementation, then attach actual results to the tested revision.

- Check the relevant project and directory guidance, contribution guide, PR template and target branch policy. Use current project evidence to resolve conventions. A default branch or an old PR is only a clue.
- Check what the latest target and related contributions already cover. If work overlaps, identify the remaining behavior or test that justifies this change. Confirm the target repository before choosing a remote.
- State the intended outcome or explicitly requested set of outcomes and name likely distractions to leave out. Map each acceptance condition to a check. For fixes, capture the failure on the relevant baseline when feasible.
- Before choosing a design, follow one input from caller through decision, write and later read where applicable. Find the first failing step or the nearest working example. Inspect existing tests and helpers. Identify a check that distinguishes the options. [Trace other paths](trace-behavior.md) that could change the choice before editing. Keep research requests read-only and cleanup out of scope.

## Demonstrate the behavior

Prefer a regression test that fails for the expected reason before the change and passes after it. Compare equivalent inputs, configuration and dependencies. Check the closest supported alternative and an unaffected path. When a baseline run is infeasible, record the evidence you used. Check the state users will rely on, including failure paths, cleanup and persisted results where relevant.

Use [Code quality](code-quality.md) for risks in the touched paths, including the minimum supported dependency version when adopting a new API. Check which local, submission and integration rules apply. A fast changed-file check may cover only part of a required full run. Protect unrelated work by isolating checks that can rewrite files. Report any remaining gap.

## UI changes

Keep local evidence private. Test nonvisual behavior directly. Follow project UI rules and respect text-only requests. For a new PR draft with visible changes, if you confirm no rules apply, include matched before/after screenshots once in the body or a comment draft. If rules or comments are unavailable, hand off privately. Replace images in place.

## Check the right snapshot

In Git, inspect the worktree and index separately before committing. Review untracked files by name and content before staging specific paths. Check named ignored inputs directly. Respect other people's staged changes.

```sh
git status --short --untracked-files=all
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
