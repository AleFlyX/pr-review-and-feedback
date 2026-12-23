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

## Write a useful handoff

- **Findings.** Give the verified file and smallest useful location, trigger, consequence and expected outcome. Use the reviewed revision or patch context if lines are unavailable. Keep optional suggestions and unresolved questions separate.
- **Verification.** Name the checks, inputs, versions and observed results. Distinguish executed behavior, simulation and inspection. Tie CI to the head or integration revision actually tested. Pending, skipped, missing and failed checks have different meanings.
- **Remaining risks.** State the material gap, its impact and the smallest useful next check. Mention meaningful limits on clean reviews. Avoid speculative lists and blanket assurances.
- **Suggested feedback.** When requested, draft a concise message in the intended audience's language. Give an acceptance check without prescribing an unverified fix. Keep private logs, internal coordination and authorization decisions out of the draft. Drafting ends before posting.

Example author-facing comment for a confirmed issue

> When I import a record with both title fields set, the saved local edit is replaced. The import should preserve that edit. Could you cover this case alongside a record with no local edit, where the imported title should still apply?

## Summarize a batch

Keep each identifier traceable to its inputs. A compact table can use these columns.

| Change and revision | Technical recommendation | Remaining value or dependency | Merge conditions and next step |
| --- | --- | --- | --- |
| A, reviewed head | Approve | Supplies the new reader | Required owner review pending |
| B, reviewed head | Comment | Changes the default after A | Confirm rollout policy and test both versions together |

Replace the example details with observed facts. Put evidence below the table where needed. Include unreviewed items and partial coverage. Before stating current readiness or acting on existing authorization, [refresh the decision](review.md#refresh-the-decision).
