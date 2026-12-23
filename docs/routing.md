# Optional project instructions

For environments that list only names and paths, add the following paragraph to the project's agent instructions if desired. The skill itself requires no project configuration.

> For a technical PR or merge request review, re-review, comparison of related changes, merge-order decision, contribution self-check, scope decision or evaluation of reviewer feedback, read the installed `pr-review-and-feedback/SKILL.md` and the relevant guide before deciding. Skip this for translation, wording-only changes, routine coding and queue or status lookups.

中文版本

> 技术性审查或复审 PR、比较相关改动、判断合并顺序、评估是否接受反馈、确定贡献范围或提 PR 前自查时，先读取已安装的 `pr-review-and-feedback/SKILL.md` 和相关指南。纯翻译、只润色、普通编码、只列队列和查状态时跳过。

Keep this rule local to projects that want it. It does not authorize changing code or publishing a review. Measure these runs separately from ordinary implicit selection.

## Choosing a role

| Request | Starting point |
| --- | --- |
| “Review my PR” or “Review this contributor's branch” | Read-only reviewer, regardless of who authored the code |
| “Compare these PRs and suggest a merge order” | [Batch review](../skills/pr-review-and-feedback/references/batch-review.md), then individual reviews at the requested depth |
| “Is the reviewer's proposed change sound?” | Author evaluating feedback |
| “Check the updated PR against your last review” | Returning reviewer |
| “Prepare the patch and have a separate agent review it” | Author followed by a separate reviewer if supported and allowed |

An account match alone never chooses the role. If the client cannot launch a separate reviewer, the agent should label its own check as a self-review. For a manual handoff, open a fresh conversation with the [independent review instructions](../skills/pr-review-and-feedback/references/independent-review.md), original requirements and the actual diff. Leave out the author's verdict.

## Working alongside project instructions

Use the project's contribution policy, ownership rules and templates. A project workflow can select candidates and pass the technical question, actual target, revisions and relevant rules to this skill. Return the assessment to that workflow. Let one coordinator handle any requested independent review. Keep assignments, messaging and platform actions within their original authorization.

Read [Code quality](../skills/pr-review-and-feedback/references/code-quality.md) when a changed path exposes a relevant risk. Choose [Reporting](../skills/pr-review-and-feedback/references/reporting.md) for a structured handoff or conflicting merge considerations. A translation request, a list of open PRs or a merge title alone does not require a technical review.
