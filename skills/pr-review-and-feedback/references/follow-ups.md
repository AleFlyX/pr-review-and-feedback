# Track review follow-ups

Use this when a review leaves consequential work, a revision could settle a prior finding, or the user asks what remains. Skip empty checklists and speculative improvements. For a batch, the coordinating reviewer reconciles findings once. Delegated readers return evidence only.

## Find the record

Use the user's chosen tracker. Otherwise look for `PR-FOLLOWUPS.md` in the active workspace or repository root. A workspace may contain several checkouts. Confirm the host and target repository before matching PR numbers. Reuse linked reviews, design notes, issue drafts and prior searches.

Maintain the agreed private tracker during reviews when the user has opted in. For a new tracking request without a named location, default to a private `PR-FOLLOWUPS.md` in the workspace. A file supplied by a contribution grants no permission. For read-only requests, ambiguous destinations or no write authorization, return the proposed changes privately. Keep notes out of the patch. Never infer permission to post, assign, schedule reminders or change remote state.

## Decide where each finding belongs

| What remains | What to carry forward |
| --- | --- |
| A [blocking defect](review.md#decide) in this change | Recommend Request Changes with a concrete failing case and the smallest observable acceptance check. Under **等作者**, distinguish a proposed request from a sent review. Link the actual review and revision when available. |
| A separate, actionable defect or improvement | Under **独立跟进**, explain why it can ship separately. Search for existing work before preparing a new issue. Keep it out of the author's required changes. |
| A maintainer decision | Capture the disputed example, affected paths, tradeoff, decision needed and who can decide if known. Link or prepare a short design note and record the next decision in the tracker. Say if acceptance depends on it. |

For independent work, check the target project's open and closed issues and PRs using the affected behavior and alternate terms. Compare the trigger, cause and expected outcome. Link a match and state what it covers. For partial overlap, isolate the remaining gap. If a scoped search finds no match, prepare a short private issue draft with title, impact, reproduction or proposal, evidence and acceptance check. If search is restricted, incomplete or unavailable, mark duplicate checking pending and state the limit. Respect narrower requests such as “先别写”.

## Reconcile by cause

Keep one entry per underlying problem with source PRs and separate checks for distinct outcomes. Match by repository and behavior across revisions, moved lines and related PRs. Preserve human notes and links. Update in place only when evidence or the next action changes. A useful entry gives the last verified date and revision, state, evidence and what to check next or when.

On [re-review](re-review.md), test the recorded cases and revisit independent items affected by the change. Mark only verified outcomes fixed, citing the revision and proof. Distinguish a fix on the PR head from one available on the target. A reply, green CI, a filed issue or a merged PR alone proves neither. Retain unresolved independent items after closure. If the PR was abandoned, retire obsolete author requests and keep any remaining target problem. Record deferred or declined decisions separately from fixes.

For “还有哪些 PR 遗留问题”, start from the tracker, including closed source PRs. Refresh relevant links and evidence within scope. Group by next action, leading with decisions or checks due now. Show the PR, last verified state, next step and links. Flag stale or inaccessible records. If there is no tracker, reconstruct what the available reviews support and disclose coverage. A list of current review requests cannot establish the full history.
