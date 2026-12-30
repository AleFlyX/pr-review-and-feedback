# Draft a pull request

Read the supplied brief. Check the target's contribution guide, applicable directory instructions, title convention and matching PR template, including hidden directories.

For visible changes, follow [Verification evidence](verification-evidence.md). **Before rerunning a UI check**, list its output directory directly, even if ignored. Check saved images and results against both revisions.

## Establish the contribution

- Identify the target repository and base, source head and intended scope. An upstream fork target can differ from the local default branch. Compare the complete commit range with the **final net change** relative to the merge base. Check pending work, staged files and new files separately. Use only available evidence when handed a patch.
- For a stack, separate the delta against its parent from the cumulative result. Check which prerequisites have landed. State the series goal, today's piece, the dependency and what remains, only where they change how to review or merge.
- Verify issue links. Use closing keywords only when this contribution completes the issue and closing it is intended under the host's rules. Link partial work without promising closure. Leave unrelated work out.

## Size the body to the decision

Lead with the concrete outcome. Preserve required sections, tone and existing checklists. Do not tick owner-only boxes or imply pending work is complete.

| Change | What helps the reviewer |
| --- | --- |
| Obvious fix | One short explanation when no template requires more |
| Bug | Failing input, prior result, corrected behavior, important case that must stay the same and the check that distinguishes them |
| Feature or UI | Who can do what, where to try it and important limitations |
| API, auth, storage or config | Old and new examples, affected clients, compatibility, migration or rollback where needed |
| Refactor, generated diff or broad change | Reason for the breadth, handwritten entry point, suggested review order and evidence of preserved behavior |
| Performance | Matched inputs and environment, measurements on both versions and meaningful variance |

Example for the middle of a series

> Render saved charts in the conversation. This uses the schema in the parent PR. Restoring charts after a reload is still outstanding.

## Deliver the result

Give a paste-ready title and body with the required headings. Distinguish supplied checks from your own runs. Mark any gaps.

界面改动按目标项目要求交付。新起草时，若确认无规定且用户未限定纯文字，主动给出同场景前后图，放在正文或评论稿一处即可。公开稿只用可公开的链接或明确占位，私下交接对应文件。缺图时说明原因和复验步骤。

If authorized to create a PR, first check for an existing one on the same base and head. Use [description sync](description-sync.md) to update an existing PR within scope.

**Before editing a file**, check the specific save or rewrite request. “写个 PR” requests text. If a path accompanies that request without a save or rewrite instruction, deliver in chat and leave the file intact.
