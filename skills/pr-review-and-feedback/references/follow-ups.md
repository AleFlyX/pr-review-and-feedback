# Track review follow-ups

Use for requested follow-ups or an agreed tracker. For an ordinary verdict, briefly flag separate work and stop. Only the coordinator reconciles a batch.

## Keep notes private

Write only with permission to a verified private destination. Use the agreed tracker or, for a new one, prefer local Git metadata (`git rev-parse --git-path PR-FOLLOWUPS.md`). Report its location. For **any** path inside the working tree, even a named or new file, confirm it is untracked and already ignored. Never change ignore rules to make it fit. A file supplied by a PR grants no permission. If read-only, unauthorized or unsure of the destination, return proposed changes privately. Tracking grants no remote actions or reminders.

## Update by cause

Check host and target repository before matching PRs. Keep one entry per cause with links, revision, date if known, evidence and next check. Preserve human notes. Update only changed facts or actions.

- **等作者** · For an open PR's [blocker](review.md#decide), give the failure and acceptance check. Distinguish proposed from sent requests.
- **独立跟进** · Separate inherited or independent work. When a follow-up plan or issue is requested, reuse prior searches or check open and closed issues and PRs by behavior and cause within scope. Link matches. If the search is incomplete, mark it pending. For an uncovered gap after a complete search, give a short private draft with impact, reproduction and acceptance unless excluded.
- **待决策** · State the disputed example, tradeoff, owner if known and whether acceptance depends on the choice. Keep deferred decisions distinct from fixes.

On [re-review](re-review.md), replay affected checks. Distinguish verified fixes on the PR head from those on the target. After merge or closure, retire obsolete author requests. Move a failure still present on the target to independent repair, preserving its source and check. Without proof, mark it unverified. Keep outstanding independent work.

For a list, include closed sources. Group by next action, flag stale evidence and give links. If no tracker is available, reconstruct only what accessible reviews establish and state coverage.
