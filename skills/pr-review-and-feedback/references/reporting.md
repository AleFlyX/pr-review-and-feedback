# Report a review decision

Answer the requested question first. Use the project's format when available. A small review can fit in a paragraph. Expand the parts below that change a decision.

## Keep the decisions distinct

| Question | What to report |
| --- | --- |
| Does the code meet the contract? | Technical recommendation, reviewed revision or patch and the strongest evidence. Identify any missing fact that prevents a verdict. |
| What value remains? | Which behavior is already on the target, what is unique and whether a smaller contribution would preserve it. |
| Who decides the direction? | Product or architecture choice, alternatives, tradeoffs and the responsible role if known. A preference alone is no defect. |
| Can this merge now? | Applicable branch rules, draft state, conflicts, required checks and actual approvals for the current revisions. Identify unmet or unknown conditions. An agent's recommendation cannot supply a required approval. |

For example, a change can pass its tests while the target already contains the same fix. If only a useful test remains, recommend keeping the test. If an owner must choose a new default, explain the tradeoff separately. Never invent a code blocker to justify deferring a merge.

## When a person needs to decide

Use the project's severity scale if available. Judge the harm, who can trigger it, affected population, detectability and recovery. Treat reachable silent corruption, irreversible unintended actions or a broken core workflow without a workaround as serious even on a first review. Local, visible and easily reversible problems usually need less attention. Keep [evidence strength](evidence.md), attribution and merge policy separate. For a plausible severe consequence with missing evidence, flag the uncertainty prominently and give the smallest decisive check.

For serious impact or a material unresolved choice, volunteer a short private brief. Include only facts that affect the decision. Use the same comparison for a requested technical status update.

- **Current state.** Identify the PR, state, target and reviewed head where known. On a first review summarize the change against its merge base or supplied comparison, intent, affected users and relevant discussion, including any author response. First review by us does not imply an empty history. With no reliable prior snapshot, say so and assess the current state.
- **Follow-up.** Separate the discussion timeline from the code comparison. Identify the user's last relevant review, comment or push as requested. Link the request and summarize what the verified author answered or left open. Distinguish a reply from a fix. Compare the last actually reviewed revision to the current one, citing commits and changes in behavior or tests. Account for [rewritten history and target movement](re-review.md). If the user names a specific commit, compare from that commit too.
- **Timing.** Use the head at comment time for a net diff and push events for the actual push sequence. Commit dates, thread anchors, `updatedAt` and `HEAD~1` cannot establish this. If identities, history or replies are incomplete, report only the visible facts. The [feedback reader](review-threads.md#optional-github-reader) supplies discussion data. Look up push history separately when needed.
- **Decision.** Give the most consequential example, what still fails, who can settle any remaining question, your recommendation and what each option would affect. Check project rules, prior discussion and code before asking for intent. If ambiguity still changes acceptance, offer one concrete question about the disputed case and affected callers. Keep it private unless sending is authorized.

Serious, confirmed violations of a clear requirement can justify requesting changes immediately. Continue authorized fixes and independent checks. Seek human judgment for unresolved tradeoffs, rollout or repair of existing damage, or a required owner decision. A design preference alone creates no blocker or approval rule.

Example private update on a hypothetical re-review

> 上次评到 H1，作者回复说无效记录会被跳过。H2 确实修了新建入口，但编辑入口仍会用空值覆盖原记录。我建议先拦住这次覆盖。需要负责人确认的是，遇到一条无效记录时，其他有效记录应继续导入还是整批回滚？这决定了批量接口的验收标准。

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
