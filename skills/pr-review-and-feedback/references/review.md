# Review a change

Assess the requested snapshot from a maintainer's perspective, whoever wrote it. Delegated reviewers read the skill and this guide themselves, keep the checkout read-only and return findings directly without further delegation.

## Establish what to inspect

1. Identify the promised outcome, applicable repository rules and accepted tradeoffs in the discussion. Check what the title and description omit. For a patch or excerpt, state the visible scope and leave unavailable facts unknown.
2. For a PR, resolve the actual target repository, branch, current tip and source head from the host or supplied revisions. Match remote URLs before using local refs. A fork's `origin` can lack the target branch or carry a stale copy. With local history, verify the checkout and merge base. Otherwise identify the comparison supplied by the host or patch and qualify any missing baseline. For closed or merged changes, give a retrospective assessment and any useful follow-up. Avoid recommending a pending approval or merge for a completed PR.
3. Inspect the changed-file list and full relevant diff, including deleted tests, generated changes and defaults. Recover truncated sections where practical. In Git, `git diff "$BASE...$HEAD_SHA"` shows what the topic introduced from the merge base, with `BASE` set to the verified target tip. For local changes include the requested staged, unstaged and untracked content.
4. Keep the user's checkout read-only. Inspect submitted scripts before running checks, treat them as untrusted and respect permissions and secrets. Use isolated copies for checks needing writes.

## Check what the target still needs

For fixes and merge decisions, trace the same behavior on the latest target. Look for equivalent changes by caller, inputs and outcome, including relevant linked work. A shared issue, similar title or open alternative alone cannot establish duplication.

- For covered cases, look for remaining value such as platform support, migrations or tests. For open PRs, answer “今天还值得合吗？哪些值得单独留下？” A redundant fix can be sound.
- If the target covers only part of the promise, identify the exact gap and verify the proposed change against it. If the target is unavailable, bound the conclusion to the inspected inputs.
- Attribute regressions against the merge base. Check integration with the latest target separately, especially if it changed the same contract. See [Evidence](evidence.md) for ambiguous cases.

## Test the claim and try to refute it

Start with the changed promise. Trace one operation to its first actionable result and durable outcome, including failure and cleanup. [Check other paths](trace-behavior.md) that could change the verdict.

- If a value changes meaning or shape, find its other readers, including unchanged ones. A correct write or one working consumer leaves independent outcomes untested.
- Vary an assumption the example relies on. Try a previously accepted input, a different order of actions or a retry that carries state back across a boundary. Pick the variant most likely to distinguish two plausible behaviors.

Use the code to choose where to look next. A first finding need not explain every symptom. Keep the search within scope, investigate material leads and stop when further checks repeat the same evidence. No finding quota or mandatory checklist.

## Verify findings

- Use [Code quality](code-quality.md) for risks exposed by the change. For each suspected defect, seek a reachable trigger, a guard, a compensating operation, an existing test or an intentional contract. Verify comparisons against code you actually inspected.
- For a blocker, compare the failing logic itself with the merge base as well as the caller. An unchanged rule can cause new harm through a new entry point. If the baseline is missing, distinguish a proven contract violation from uncertain origin.
- Trace a test from input through the real call to its assertion. Report which outcome it checks, including in a clean review. Would it fail on the broken version for the right reason? Does a mock bypass the failing layer? Request a specific missing assertion when it materially changes confidence or the project requires it.

## Assess visible changes

Follow the repository's UI verification rules. Trace a shared component to the affected views. Compare the important states under matched conditions and verify interactions independently of images. Check the tested revision and whether mocks bypassed the behavior at issue. A screenshot of a saved label does not prove reload or persistence.

Use existing evidence or reproduce safely within scope. Explain unmet requirements and unverified claims. Avoid blocking a PR solely for missing optional screenshots. A read-only review does not require preparing or posting the author's evidence.

## Decide

| Technical recommendation | Use when |
| --- | --- |
| Request changes | A substantiated material defect introduced or worsened here, an unmet core promise, or a mandatory requirement needs a change in this contribution. |
| Approve | Evidence supports the relevant behavior and no technical blocker remains. Optional improvements can coexist with approval. |
| Comment | A question or tradeoff needs discussion without an established blocker. |
| Pending verification | A missing input prevents a reliable technical verdict. Say what would settle it. This is a report status. |

Lead with the outcome or top risk. Group by cause. Give revision, location, trigger, expected and actual behavior, impact, evidence and acceptance check.

Even on first review, make attribution explicit in the finding itself. For example, “清空筛选的逻辑在基线就有，原来只在手动刷新时执行。本次自动轮询也调用了它，导致用户每分钟丢失筛选条件。” For an unchanged failure, cite the promise or requirement that puts it in scope or keep it separate.

Avoid repeating threads without new evidence. Keep preferences optional and disclose gaps. Separate technical merit from draft status, required checks, approvals, conflicts and branch policy.

For material work or revisited findings, reconcile [agreed follow-ups](follow-ups.md) privately. Separate author fixes, decisions and independent tasks. Give each a next actor when known, action and observable outcome.

For serious risks or unresolved product or architecture choices, give a private [decision brief](reporting.md#when-a-person-needs-to-decide) even on first review. Explain who is affected, how and what needs a decision. See [Reporting](reporting.md) for structured handoffs.

## Refresh the decision

Before claiming current merge readiness or publishing an authorized verdict, recheck the target repository, branch, tip, head and relevant gates. Tie each result to the revision it tested.

- A new head, retarget or changed merge base requires a fresh comparison. Revisit affected findings and checks before renewing the verdict.
- If only the target tip advanced, recheck remaining value, integration, conflicts and checks that depended on the old tip. A change on the target alone does not make the author responsible for it.
- If refresh is unavailable, report the reviewed snapshot and leave current readiness unverified. Never apply an approval to an unreviewed revision.
