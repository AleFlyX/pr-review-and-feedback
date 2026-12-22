# Optional project instructions

For environments that list only names and paths, add the following paragraph to the project's agent instructions if desired. The skill itself requires no project configuration.

> For a technical PR or merge request review, re-review, contribution self-check, scope decision or evaluation of reviewer feedback, read the installed `pr-review-and-feedback/SKILL.md` and the relevant guide before deciding. Skip this for translation, wording-only changes, routine coding and status lookups.

中文版本

> 技术性审查或复审 PR、判断是否接受评审意见、确定贡献范围或提 PR 前自查时，先读取已安装的 `pr-review-and-feedback/SKILL.md` 和相关指南。纯翻译、只润色、普通编码和状态查询跳过。

Keep this rule local to projects that want it. It does not authorize changing code or publishing a review. Measure these runs separately from ordinary implicit selection.

## Choosing a role

| Request | Starting point |
| --- | --- |
| “Review my PR” or “Review this contributor's branch” | Read-only reviewer, regardless of who authored the code |
| “Is the reviewer's proposed change sound?” | Author evaluating feedback |
| “Check the updated PR against your last review” | Returning reviewer |
| “Prepare the patch and have a separate agent review it” | Author followed by a separate reviewer if supported and allowed |

An account match alone never chooses the role. If the client cannot launch a separate reviewer, the agent should label its own check as a self-review. For a manual handoff, open a fresh conversation with the [independent review instructions](../skills/pr-review-and-feedback/references/independent-review.md), original requirements and the actual diff. Leave out the author's verdict.
