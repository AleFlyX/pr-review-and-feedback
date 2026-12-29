# Report a review decision

Answer the requested question first. Use the project's format when available. A small review can fit in a paragraph. Expand the parts below that change a decision.

## Keep the decisions distinct

| Question | What to report |
| --- | --- |
| Does the code meet the contract? | Technical recommendation, reviewed revision or patch and the strongest evidence. Identify any missing fact that prevents a verdict. |
| What value remains? | Which behavior is already on the target, what is unique and whether a smaller contribution would preserve it. |
| Who decides the direction? | Product or architecture choice, alternatives, tradeoffs and the responsible role if known. A preference alone is no defect. |
| Can this merge now? | Applicable branch rules, draft state, conflicts, required checks and actual approvals for the current revisions. Identify unmet or unknown conditions. An agent's recommendation cannot supply a required approval. |

If the target already contains the fix, recommend retaining any valuable tests. Never invent a code blocker to justify deferring a merge.

## When a person needs to decide

Use the project's severity scale if available. Consider who can trigger the failure, who is affected, detectability and recovery. Treat reachable silent corruption, irreversible unintended actions or a broken core workflow without a workaround as serious even on first review. Visible, easily reversible local failures usually rank lower. Keep severity separate from [evidence strength](evidence.md), attribution and merge policy. For plausible serious harm with incomplete evidence, highlight the uncertainty and smallest decisive check.

For serious risks or a material unresolved choice, volunteer a short private brief.

- Identify the PR, state, target and reviewed head where known. On first review, explain intent, design and changes since the merge base or supplied comparison. Include relevant discussion and author replies. On re-review, compare replies with verified changes. [Trace timing](#trace-a-follow-up) when it matters.
- Show who is affected, what changes for them and what still fails on one concrete path. Give your recommendation. For confirmed material violations in scope, recommend changes now. Continue independent checks and authorized fixes while decisions are pending.
- Check rules, discussion and code first. For unresolved tradeoffs, rollout or recovery, say who can decide if known, how each option affects users and whether acceptance depends on it. If so, propose one concrete question. Keep it private unless sending is authorized.

Example private update

> 上次评到 H1，作者回复说会跳过无效记录。H2 修了新建入口，但编辑时仍会用空值覆盖原记录。建议先修掉覆盖问题。另请负责人确认批量接口的验收标准。遇到一条无效记录时，其他有效记录应继续导入还是整批回滚？

## Trace a follow-up

- **Discussion.** Locate the user's requested review, comment or push, using the last relevant one by default. Link it where possible. Verify identities and summarize the request, the author's reply and any unanswered points. A reply alone cannot establish a fix.
- **Code.** Compare the last reviewed revision to the current head. Cite commits and verified changes in behavior or tests. Account for [rewritten history and target movement](re-review.md). Also compare from a user-specified commit. Without a reliable baseline, bound the assessment to the current snapshot.
- **Timing.** Use the head at comment time for the net change since that comment. Verify actual pushes and actors from push events, collected separately from the [discussion](review-threads.md#optional-github-reader). Commit dates, thread anchors, `updatedAt` and `HEAD~1` cannot establish push order. Disclose gaps in identity, replies or history. Missing records cannot prove inactivity.

## Write a useful handoff

- **Findings.** Give the verified file and smallest useful location, trigger, consequence and expected outcome. Use the reviewed revision or patch context if lines are unavailable. Keep optional suggestions and unresolved questions separate.
- **Verification.** Name the checks, inputs, versions and observed results. Distinguish executed behavior, simulation and inspection. Tie CI to the head or integration revision actually tested. Pending, skipped, missing and failed checks have different meanings.
- **Remaining risks.** State the material gap, its impact and the smallest useful next check. Mention meaningful limits on clean reviews. Avoid speculative lists and blanket assurances.
- **Suggested feedback.** When requested, use [review comments](review-comments.md) to draft one concise message per root cause in the intended audience's language. Give an acceptance check without prescribing an unverified fix. Drafting ends before posting.

Example author-facing comment for a confirmed issue

> When I import a record with both title fields set, the saved local edit is replaced. The import should preserve that edit. Could you cover this case alongside a record with no local edit, where the imported title should still apply?

## Summarize a batch

Keep each identifier traceable to its inputs. A compact table can use these columns.

| Change and revision | Technical recommendation | Remaining value or dependency | Merge conditions and next step |
| --- | --- | --- | --- |
| A, reviewed head | Approve | Supplies the new reader | Required owner review pending |
| B, reviewed head | Comment | Changes the default after A | Confirm rollout policy and test both versions together |

Replace the example details with observed facts. Put evidence below the table where needed. Include unreviewed items and partial coverage. Before stating current readiness or acting on existing authorization, [refresh the decision](review.md#refresh-the-decision).
