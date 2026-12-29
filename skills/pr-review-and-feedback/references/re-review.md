# Re-review a revised change

Recover the earlier reviewed head, previous findings and their acceptance checks, including [local follow-ups](follow-ups.md) for this PR. Identify the current target, head and comparison base where available. Disclose any limits of the supplied revision or patch. Record what changed, including any retargeting.

- For comparable revisions, inspect the incremental diff between the old and new heads. After a rebase or force-push, old fixes can disappear and upstream edits can look new. Compare each revision against its own merge base and check the current implementation directly. If the old revision is missing, use the prior report as a hypothesis and state the limitation.
- If the author merged the target into the PR, distinguish the author's fix from incoming changes and any conflict resolutions. Inspect the relevant commits and merge parents. A large tip-to-tip diff can include unrelated work. Verify the fix survives in the final tree.
- Re-run or trace each original scenario, then test an adjacent variant and risks created by the remedy. A resolved thread, green job or absent line alone cannot establish the outcome. Check which exact failure a new test would catch on the old version. Simply calling a function can expose a crash while missing a wrong return value.
- Mark each prior issue **resolved**, **partially resolved**, **still open**, **superseded** or **needs verification** with a short reason. Superseded means the earlier path no longer applies. Check the replacement before clearing the underlying concern.
- For a full verdict, [review the entire current change](review.md) against the original goal. Check what remains useful if the target acquired a related fix. For an explicitly narrow recheck, limit the conclusion to the requested findings.
- Before claiming readiness or publishing an authorized verdict, [refresh the decision](review.md#refresh-the-decision). Even with an unchanged head, a moving target can change the integration result. Never transfer an approval to unreviewed code.

## Keep the acceptance criteria stable

If related failures keep surfacing, [recheck the shared rule across paths](trace-behavior.md) before requesting another patch. Proactively explain which cases the current design covers, which boundary was missed, and whether the same cause explains them. Include [the author's response and the verified code changes](reporting.md#when-a-person-needs-to-decide) for consequential findings or a requested update.

Settle prior blockers first. Check explicit maintainer requests against both the current implementation and the author's answers. An explanation can settle a concern if its claim holds. Separate pending process requirements from code defects.

Classify additional findings by origin. Did this revision introduce the failure, did the target move, or did the previous review miss it? Name prior coverage gaps or correct the earlier assessment. Report a serious missed defect even in unchanged code. Keep optional points optional unless a changed contract, a new path or a concrete failure justifies escalation. Explain the new evidence. Avoid opening a new round of preferences on already reviewed code.

Give one consistent technical verdict. For a new regression test, check whether it would fail against the previous implementation. Explain what the old version would do and whether any test gap blocks the stated promise. Do not say “ready to merge” when the rest of the answer still requires a change or the merge gates are unknown.

For example, a fix serializes two creation requests but still allows an append between registration and final publication. Verify both interactions and the saved contents. If the earlier report only covered duplicate creation, close that finding once verified and report the append risk separately with its own evidence.
