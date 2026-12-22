# Review a change

Whether the change is yours or someone else's, assess the requested snapshot from the perspective of a maintainer. For a delegated review, load the skill and this guide in your own context. Report directly to the requester without starting another review or making changes.

## Establish what to inspect

1. Identify the issue, promised outcome, applicable repository rules, actual target, merge base and head. Read existing discussion for accepted tradeoffs and prior reports. With only a patch or excerpt, state its scope. Do not invent a revision.
2. Inspect the changed-file list and full relevant diff, including removed tests, generated changes and defaults. Recover truncated sections where practical. For Git PRs use `git diff "$BASE...$HEAD_SHA"` with verified revisions. For local reviews include the requested staged, unstaged or untracked content.
3. Keep review-only work read-only in the user's checkout. Use isolated copies for checks needing writes. Treat submitted code and scripts as untrusted. Inspect what would run and respect the environment's permissions and secrets.

## Test the claim and try to refute it

- Trace a representative user operation through real callers to its durable outcome. Map requirements to executed branches and assertions. Start at the diff, follow relevant dependencies beyond it.
- Select checks by risk. For shared state consider competing writers, retries and cleanup. For interface changes check old clients, missing values and migrations. For expensive paths consider realistic input sizes. Inspect both happy and failure paths.
- For each candidate, look for a reachable trigger, a counterexample, a guard, a compensating operation, an existing test or an intentional contract. Use the evidence guide to attribute it and qualify your certainty.
- Challenge the tests. Would they fail on the broken version for the right reason? Does a mock skip the failing layer? Does the result prove the user's outcome? Request a specific missing assertion only when it materially changes confidence or is required by the project.

## Decide

| Recommendation | Use when |
| --- | --- |
| Request changes | A substantiated material defect introduced or worsened here, an unmet core promise, or a mandatory project requirement needs correction. |
| Approve | The relevant behavior has adequate evidence and no blockers remain. Optional improvements can coexist with approval. |
| Comment | A question or tradeoff needs discussion without an established blocker. |
| Pending verification | A specific missing input prevents a reliable verdict. Describe what would settle it. This is a report status, not a platform action. |

Report the most consequential findings first. For each, identify a location at the reviewed revision, trigger, expected and actual behavior, impact, evidence and a concrete acceptance check. One root cause gets one finding. Keep style preferences out of blockers. Avoid repeating a thread unless new evidence changes it.

For a clean review, say what you checked and what remains uncertain. Distinguish code recommendation from required checks, conflicts, approvals and merge policy. Refresh the head before posting any authorized verdict. If it moved, recheck affected claims first.
