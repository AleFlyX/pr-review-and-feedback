# Re-review a revised change

Recover the last actually reviewed head, findings and acceptance checks, including [tracked items](follow-ups.md). Identify the current target, head, comparison base and any retargeting. State snapshot limits. If asked about replies or pushes, [trace the follow-up](reporting.md#trace-a-follow-up). For progress alone, give a brief update and stop.

- For comparable revisions, inspect the incremental diff between the old and new heads. After a rebase or force-push, old fixes can disappear and upstream edits can look new. Compare each revision against its own merge base and check the current implementation directly. If the old revision is missing, use the prior report as a hypothesis and state the limitation.
- When the target was merged into the PR, inspect commits and merge parents. Separate incoming changes, author fixes and conflict resolutions. Verify what survived in the final tree.
- Re-run or trace each original scenario, then test an adjacent variant and risks created by the remedy. A resolved thread, green job or deleted line alone cannot establish a fix.
- Hold each new test fixed and swap the implementation. Does it reach the changed behavior? A call without an assertion can expose a crash yet miss a wrong result. Report what happens **on the old implementation and on the new one**, why, and whether you ran or traced it.
- Justify each finding's status (**resolved**, **partially resolved**, **still open**, **superseded**, **needs verification**). Check replacements before clearing. After merge or closure, retire stale author requests. Privately flag proven target failures as separate work with source and check.
- Keep narrow rechecks brief and limited to the requested findings and essential caveats.
- For a full verdict, [review the entire current change](review.md) against the original goal. Check other callers or sequences that could break the promise. Reassess value if the target gained a related fix.
- Before a full verdict, did different findings across rounds reveal underestimated scope? If so, or if fixes revisit a rule, failures shift downstream or tests repeatedly miss the outcome, [trace the paths](trace-behavior.md). Volunteer [one plain example](explain-review.md). Show which assumption the PR changed and how that explains related misses across rounds. Say why checks fell short, whether local fixes suffice and how to verify them.
- Before claiming readiness or publishing an authorized verdict, [refresh the decision](review.md#refresh-the-decision). Even with an unchanged head, a moving target can change the integration result. Never transfer an approval to unreviewed code.

## Keep the acceptance criteria stable

Even on “再看下”, settle prior blockers first. Contrast known author replies with verified changes and remaining checks. Never assume an unnamed reviewer is the user. Comparing versions needs no push history.

Check maintainer requests against replies and code. A verified explanation can settle a concern. Separate pending process requirements from code defects.

Close only what the evidence settles. Distinguish regressions, target movement and earlier misses where history allows. Name the path you missed and correct prior claims. Report serious misses even in unchanged code. Keep preferences optional and avoid relitigating them. Explain any escalation with new evidence of a changed contract, a new path or a concrete failure.

Give one consistent technical verdict on re-review. Separate a working fix from confidence in its tests. Explain whether a gap blocks the stated promise. Reserve merge readiness for verified gates with no required changes outstanding. Flag serious risks or unresolved choices in a [private brief](reporting.md#when-a-person-needs-to-decide).

Serializing two creations may still allow an append before publication. Check both interactions and the saved contents. Close verified duplicate prevention and report a proven append failure separately.
