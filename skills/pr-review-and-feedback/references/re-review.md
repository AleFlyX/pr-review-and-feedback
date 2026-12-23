# Re-review a revised change

Recover the earlier reviewed head, previous findings and their acceptance checks. Identify the current target repository, branch, tip, merge base and head. Record what changed, including any retargeting.

- For comparable revisions, inspect the incremental diff between the old and new heads. After a rebase or force-push, old fixes can disappear and upstream edits can look new. Compare each revision against its own merge base and check the current implementation directly. If the old revision is missing, use the prior report as a hypothesis and state the limitation.
- Re-run or trace each original scenario, then test an adjacent variant and any new risks created by the remedy. A resolved thread, green job or absent line alone cannot establish the outcome.
- Mark each prior issue **resolved**, **partially resolved**, **still open**, **superseded** or **needs verification** with a short reason. Superseded means the earlier path no longer applies. Check the replacement before clearing the underlying concern.
- For a full verdict, [review the entire current change](review.md) against the original goal. Check what remains useful if the target acquired a related fix. For an explicitly narrow recheck, limit the conclusion to the requested findings.
- Before claiming readiness or publishing an authorized verdict, [refresh the decision](review.md#refresh-the-decision). Even with an unchanged head, a moving target can change the integration result. Never transfer an approval to unreviewed code.

Example: a fix serializes two creation requests but still allows an append between registration and final publication. Verify both interactions and the saved contents. If the earlier report only covered duplicate creation, close that finding once verified and report the append risk separately with its own evidence.
