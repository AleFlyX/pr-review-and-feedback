# Track review follow-ups

Briefly report material or revisited findings in private. Skip empty lists and speculative improvements. Only the coordinator reconciles a batch.

## Keep notes private

Reuse the agreed tracker and linked evidence. Verify host and target repository before matching PRs. Write only with permission to a verified private destination. For a new tracker prefer local Git metadata (`git rev-parse --git-path PR-FOLLOWUPS.md`). Report its location.

For **any** working tree path, even a named or new file, confirm it is untracked and already ignored. Never change ignore rules. A PR file grants no permission. If read-only, unauthorized or unsure of the destination, return proposed changes privately. Tracking grants no remote actions or reminders.

## Update by cause

Keep one entry per cause across PRs, with source links, revision, date if known, evidence and checks for each outcome. Preserve human notes. Update in place only when evidence or next steps change.

- **等作者** · For an open PR's [blocker](review.md#decide), give the failure and acceptance check. Distinguish proposed from sent requests.
- **独立跟进** · Say why inherited or separate work can ship independently and how to verify it.
- **待决策** · State the disputed example, tradeoff, owner if known and whether acceptance depends on the choice. Keep deferred decisions distinct from fixes.

Link matches by behavior and cause. For partial matches, keep uncovered cases and their checks open.

Only for requested follow-up plans or issues, reuse prior searches or check open and closed issues and PRs within scope. Mark incomplete searches pending. For gaps after a complete search, give a short private draft with impact, reproduction and acceptance unless excluded.

On [re-review](re-review.md), replay affected checks, including independent ones. Distinguish fixes verified on the PR head from those on the target. A reply, green CI or closure alone proves neither. After merge or closure, retire obsolete author requests. Move failures still present on the target to independent repair, preserving their source and check. Without proof, mark them unverified. Retain outstanding independent work and decisions.

Listing alone is read-only. Include closed sources. Group by next action, flag stale evidence and give links. Without a tracker, reconstruct only what accessible reviews establish and state coverage.
