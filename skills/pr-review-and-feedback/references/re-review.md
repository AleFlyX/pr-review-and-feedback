# Re-review a revised change

Recover the earlier reviewed head, previous findings and their acceptance checks. Identify the current target, head and comparison base where available. Disclose any limits of the supplied revision or patch. Record what changed, including any retargeting.

- For comparable revisions, inspect the incremental diff between the old and new heads. After a rebase or force-push, old fixes can disappear and upstream edits can look new. Compare each revision against its own merge base and check the current implementation directly. If the old revision is missing, use the prior report as a hypothesis and state the limitation.
- Re-run or trace each original scenario, then test an adjacent variant and risks created by the remedy. For new coverage, hold the test fixed and swap the implementation. Check whether the test actually reaches the changed behavior. Even without an assertion, a call might catch an exception. Report the result **on the old implementation and on the new one**, why they differ or agree, and whether this was run or traced.
- Mark each prior issue **resolved**, **partially resolved**, **still open**, **superseded** or **needs verification** with a short reason. Superseded means the earlier path no longer applies. Check the replacement before clearing the underlying concern.
- For a full verdict, [review the entire current change](review.md) against the original goal. Check what remains useful if the target acquired a related fix. For an explicitly narrow recheck, limit the conclusion to the requested findings.
- Before claiming readiness or publishing an authorized verdict, [refresh the decision](review.md#refresh-the-decision). Even with an unchanged head, a moving target can change the integration result. Never transfer an approval to unreviewed code.

## Keep the acceptance criteria stable

Close each finding only as far as its evidence reaches. For a full re-review, set the old thread aside and ask which other caller or sequence could still break the original promise. A targeted recheck stays targeted.

Check explicit maintainer requests against both the current implementation and the author's answers. An explanation can settle a concern if its claim holds. Separate pending process requirements from code defects.

Classify additional findings by origin. Did this revision introduce the failure, did the target move, or did the previous review miss it? Name prior coverage gaps or correct the earlier assessment. Report a serious missed defect even in unchanged code. Keep optional points optional unless a changed contract, a new path or a concrete failure justifies escalation. Explain the new evidence. Avoid opening a new round of preferences on already reviewed code.

Give one consistent technical verdict. Separate a working fix from confidence in its tests. Explain whether a gap blocks the stated promise. Reserve merge readiness for verified gates with no required changes outstanding.

For example, a fix serializes two creation requests but still allows an append between registration and final publication. Verify both interactions and the saved contents. If the earlier report only covered duplicate creation, close that finding once verified and report the append risk separately with its own evidence.
