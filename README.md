# PR Review and Feedback

[![Check skill](https://github.com/AleFlyX/pr-review-and-feedback/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/AleFlyX/pr-review-and-feedback/actions/workflows/check.yml)
[中文说明](docs/zh-CN.md) · [Skill instructions](skills/pr-review-and-feedback/SKILL.md) · [CC BY-NC 4.0](LICENSE)

An [Agent Skill](https://agentskills.io/) for reviewing pull requests, evaluating feedback and verifying fixes. Use it with Claude Code, Codex, DeepSeek Harness (DSH), or another agent that can read Markdown.

**A reviewer can be right about the bug and wrong about the fix.** Ask your agent to test both claims against the code, show a concrete example and explain what should block the PR.

## Quick start

From your project directory, use the [skills CLI](https://github.com/vercel-labs/skills) and select your client.

```sh
npx skills add AleFlyX/pr-review-and-feedback
```

Alternatively, copy the [whole skill directory](skills/pr-review-and-feedback) into one of the project locations below. Keep the seven guides and license alongside `SKILL.md`. Start a fresh session after installation.

| Client | Project directory | Explicit invocation |
| --- | --- | --- |
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills/pr-review-and-feedback/` | `/pr-review-and-feedback` |
| [Codex](https://developers.openai.com/codex/skills/) | `.agents/skills/pr-review-and-feedback/` | `$pr-review-and-feedback` |
| [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/subsystems/skills.md) | `.agents/skills/pr-review-and-feedback/` or `.dsh/skills/pr-review-and-feedback/` | `/pr-review-and-feedback` in clients with the skills menu |

For Claude Code or Codex, append `-a claude-code` or `-a codex` to the install command. DSH can share Codex's project directory. Use the manual path if your client is missing from the installer.

**No skill menu?** Give the agent [SKILL.md](skills/pr-review-and-feedback/SKILL.md), the relevant files from [references](skills/pr-review-and-feedback/references), the original requirements and a patch. Ask it to follow those instructions. File access, automatic discovery and delegation depend on the client. The OpenAI UI metadata is optional. See [routing tips](docs/routing.md).

## Two everyday requests

Use these prompts directly or prefix them with the invocation for your client.

**Review a PR**

> Review this PR against its target branch. For each blocker, show the trigger and what changed. Keep the checkout read-only and don't post anything.

The agent takes the reviewer's perspective even if you wrote the PR. An updated PR calls for a [re-review](skills/pr-review-and-feedback/references/re-review.md). Asking whether to accept a suggestion switches to [evaluating feedback](skills/pr-review-and-feedback/references/feedback.md).

**Implement a change, then get an independent review**

> Implement the linked issue and add regression tests. Then ask a separate agent with a fresh context to review the complete change, including new files. Verify its findings before fixing anything. Don't publish.

The [independent reviewer](skills/pr-review-and-feedback/references/independent-review.md) gets the requirements and actual snapshot without the author's verdict. It reads the skill itself, checks the evidence and reports back without editing. If delegation is unavailable, the agent labels its own pass as a self-review. You can hand the same inputs to a fresh session for a separate assessment.

## A green test suite can miss a regression

In the [sample PR](evals/fixtures/first.patch), only active subscriptions should count. Each email should appear once, in order of its first active subscription.

| Input in order | Expected | PR result |
| --- | --- | --- |
| Inactive A → active B → active A | B, A | B |

**Request changes.** The loop adds inactive addresses to `seen`. When A becomes active, the code skips it as a duplicate. Move `seen.add()` inside the active branch and test the sequence above.

The [next revision](evals/fixtures/second.patch) fixes the loop. Its new test builds the input but never calls the function. Run that test against the broken version and it still passes. The [final revision](evals/fixtures/third.patch) adds the missing assertion.

## Prompts for authors and reviewers

| When | Ask your agent |
| --- | --- |
| You received feedback | “The reviewer suggests switching from `title` to `display_title`. Both come from the import. Could either overwrite a local edit?” |
| A fix just landed on the branch | “Recheck the previous finding on the new head. Would the new test fail on the old implementation?” |
| You found an older bug | “Does this PR make the bug worse, promise to fix it, or leave it unchanged?” |
| You're preparing a PR | “This is the third workaround in the same function. What rule should all three cases follow?” |

You can supply a local diff, a PR your agent can access, or a patch. A review request alone stays read-only. The skill separates the code recommendation from outstanding CI checks and merge requirements.

## Try the sample locally

From a clone of this repository, create a disposable Git repository with all three revisions.

```sh
cd "$(sh evals/fixture.sh third)"
git diff main...first
git diff first..second
git diff second..third
```

The fixture uses Git and a POSIX shell. The skill itself needs no Python runtime. To run the offline tests from the original clone, use `python3 -m unittest discover -s tests -v` with Python 3.10+.

The [23 evaluation cases](evals/cases.json) cover both positive and negative prompts. The [evaluation guide](docs/evaluation.md) explains how to check skill selection, guide reads, and answer quality separately. [Pilot notes in Chinese](docs/pilot.md) document the small initial trial. Session analysis is opt-in and runs locally.

## License

PR Review and Feedback © 2026 AleFlyX · [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). You may share and adapt the work for noncommercial purposes with attribution, a license link, and an indication of any changes. See the [full license](LICENSE).
