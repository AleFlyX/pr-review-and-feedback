# Draft a pull request

Read the supplied brief. Check the target's contribution guide, applicable directory instructions, title convention and matching PR template, including hidden directories.

**Before rerunning a UI check**, find its output directory and list it directly, even if ignored. Check existing images and results against both revisions. Follow [Verification evidence](verification-evidence.md). A missing browser or dependency today says nothing about captures already available.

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

界面改动按仓库要求交付。确认没有相关规定且用户没要求纯文字时，单独给出可直接粘贴的截图评论。正文和评论都只留公开可用的链接或图片占位。最后单列给用户的附件清单，标明每个占位对应的实际文件。

If authorized to create a PR, first check for an existing one on the same base and head. Use [description sync](description-sync.md) to update an existing PR within scope.

**Before editing a file**, check the specific save or rewrite request. “写个 PR” requests text. If a path accompanies that request without a save or rewrite instruction, deliver in chat and leave the file intact.
