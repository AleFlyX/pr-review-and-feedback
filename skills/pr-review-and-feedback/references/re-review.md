# Re-review a revised change

- Asked about replies or pushes? [Trace the follow-up](reporting.md#trace-a-follow-up). For progress alone, answer briefly and stop.
- For a narrow recheck, verify only the requested findings. Answer briefly with essential caveats.
- By default (“再看下”), recheck prior findings, blockers first, then [review the entire current change](review.md) against the original goal.

## Recheck prior findings

When resuming a [private workflow](workflow.md), recover the last full review separately from any later focused checks. Use the recorded IDs and original inputs. Recheck the current sources before treating an earlier answer as complete.

Recover the last actually reviewed head, findings and acceptance checks, including [tracked items](follow-ups.md). Identify the current target, head, comparison base and any retargeting. State snapshot limits. Attribute reviews to yourself or the user only with evidence. Comparing versions needs no push history.

- Inspect the incremental diff for comparable heads. A rebase or force-push can drop fixes or make upstream edits look new. Compare each revision against its own merge base and check the current code directly. If the old revision is missing, say so and treat the prior report as a hypothesis.
- If the target was merged into the PR, inspect commits and merge parents. Separate incoming changes, author fixes and conflict resolutions. Verify what survived in the final tree.
- Re-run or trace each original scenario, then test an adjacent variant and risks from the remedy. A resolved thread, green job or deleted line alone cannot establish a fix.
- Hold each new test fixed and swap implementations. Does it reach the changed behavior? A call without an assertion can expose a crash yet miss a wrong result. Report what happens **on the old implementation and on the new one**, why, and whether you ran or traced it.

## Keep the acceptance criteria stable

Compare maintainer requests and author replies with verified changes and remaining checks. A verified explanation can settle a concern. Separate pending process requirements from code defects.

Justify each finding's status (**resolved**, **partially resolved**, **still open**, **superseded**, **needs verification**). Check replacements. Close only what the evidence settles. After merge or closure, retire stale author requests. Privately flag proven target failures as separate work with source and check.

Separate a working fix from confidence in its tests. Explain whether a gap blocks the promise. Keep preferences optional and avoid relitigating them. Distinguish regressions, target movement and earlier misses where history allows. Name the missed path and correct prior claims. Reassess severity. Justify escalation with new evidence of a changed contract, new path or concrete failure.

Serializing two creations may still allow an append before publication. Check both interactions and the saved contents. Close verified duplicate prevention and report a proven append failure separately.

## Full review

Check other callers or sequences that could break the promise. Reassess value if the target gained a related fix. Report serious misses even in unchanged code.

Before the verdict, did different findings across rounds reveal underestimated scope? If so, or if fixes revisit a rule, failures shift downstream or tests repeatedly miss the outcome, [trace the paths](trace-behavior.md). In those cases, follow the verdict by proactively [answering](explain-review.md) “带着完整的业务场景，用大白话 ELI5 一下这个 PR 整体是怎么设计的。为什么修了这么多轮还会出问题，之前怎么没查到？设计有问题吗？局部修补够不够，有没有更好的方案？怎么验证？”

Give one consistent technical verdict. Flag serious risks or unresolved choices in a [private brief](reporting.md#when-a-person-needs-to-decide).

Before claiming readiness or publishing an authorized verdict, [refresh the decision](review.md#refresh-the-decision). A moving target can change integration even at the same head. Readiness requires verified gates and no outstanding required changes. Never transfer an approval to unreviewed code.
