# Draft a pull request

Identify the source material and intended destination. Check the actual change before composing the draft.

Check the target's contribution guide, applicable directory instructions, title convention and matching PR template, including hidden directories. A template defines the format of the body. Preserve required headings and flag gaps.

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

## Verify UI evidence before drafting

For a visible change read [Verification evidence](verification-evidence.md). List the actual output directories named by the checks, including ignored directories when accessible. Inspect supplied results before rerunning anything. A blocked rerun does not mean there are no screenshots. Credit earlier results and separate them from checks you ran.

## Deliver the result

- Give a paste-ready title and body. Follow the project's UI rules without adding a comment unless requested. Only for a visible PR with no such rules, include one separate screenshot comment unless the user requested text only.
- Outside the public text, pair attachment placeholders with actual files for the user or explain the specific gap. Verify that public links work for the reader.

If authorized to create a PR, first check for an existing one on the same base and head. Use [description sync](description-sync.md) to update an existing PR within scope.

**Default destination for a draft is this reply.** “notes.md 写个 PR” means use the file as input. 只给文件名加“写 PR”时，直接在回复中给出标题和正文，保留原文件。只有“写入某文件”“把该文件改成 PR 正文”这类指定输出的要求才编辑文件。
