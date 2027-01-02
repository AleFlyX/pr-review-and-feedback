# Independent review

Use this guide when the requester asks for an independent check or a separate reviewer. Keep the requested scope. If you are already the assigned reviewer, read the skill entry and the [review guide](review.md) yourself, then return your findings directly. Do not delegate again.

## Prepare the handoff

For an agreed [private workflow](workflow.md), use a fresh dispatch ID and build the initial scope with `brief`. Supply the actual snapshot separately. Match the returned attempt, reviewer, scope and revisions before recording results. Keep the private journal out of the reviewer's context.

1. If implementation was requested, finish the scoped work and author checks first. Record the exact version. Leave the review target unchanged while it is being checked.
2. Use a separate reviewer with a fresh context when available and permitted. Give it access to the relevant files and skill instructions. Avoid inheriting the author's conversation. If the host always shares that history, disclose the limitation.
3. For committed work, provide the target repository, branch, tip, merge base when available, head and checkout location. For uncommitted work, include the relevant staged, unstaged and new files in a stable snapshot or patch. Identify omissions. Avoid unrelated private data. Do not commit or publish just to create a handoff.
4. Send the original requirement, acceptance criteria, target, relevant repository rules and necessary environment facts. For a re-review include the previous revision and failure scenario. Omit the author's reasoning, confidence, test conclusions and preferred verdict. Let the reviewer inspect the evidence.

If you did the implementation, your own pass is a **self-review**. If someone else wrote the patch, you can review it directly, even without delegation. Report any shared context and whether an additional reviewer actually ran. Leave a specifically required second review or independent sign-off pending if unavailable. Offer a minimal handoff where useful.

## Example handoff

> Independently review the supplied snapshot against the original requirements below. Read the provided SKILL.md and relevant guides yourself. Inspect the change and test its assumptions. Keep the author's checkout read-only. Use an isolated copy for checks that write files. Do not post, modify the submission or delegate. Return the revision or patch reviewed, evidence for each material issue, checks performed, limitations and a recommendation. A clean verdict is valid.

Supply the actual inputs with this request. If the reviewer cannot access them, report the gap. Do not infer success from an empty response or an unavailable tool.

## Reconcile and stop

If multiple reviews were requested, preserve independent first passes before sharing conclusions. Compare triggers, affected paths and outcomes. Verify unique findings even when nobody else reported them. For apparent conflicts, replay the same input on the same revision. If another pass is warranted, aim it at an uncovered path.

- Check that the response covers the intended snapshot. If the head or target moved, [recheck affected claims](review.md#refresh-the-decision) before relying on them.
- Independently verify material findings against the baseline or contract. Use the [feedback guide](feedback.md) to evaluate the diagnosis and any proposed fix separately. Explain disagreements with evidence. Keep uncertain claims out of confirmed blockers.
- For review-only work, report and stop. When implementation is authorized, correct confirmed in-scope issues and verify the failing case and adjacent behavior. Use the [re-review guide](re-review.md) for a material revision. Keep follow-ups focused on the fix and newly introduced risks.
- Stop when no verified blockers remain or another pass would repeat the same evidence. Report unresolved disagreements, missing checks and who reviewed which revision. An independent review of an earlier snapshot does not approve later edits. CI and merge policy are separate.
