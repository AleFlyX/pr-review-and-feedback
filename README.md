# PR Review and Feedback

[![Check skills](https://github.com/AleFlyX/pr-review-and-feedback/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/AleFlyX/pr-review-and-feedback/actions/workflows/check.yml)
[中文说明](docs/zh-CN.md) · [Task guide](docs/routing.md) · [Screenshot example](docs/ui-evidence.md) · [Evaluation](docs/evaluation.md) · [Design decisions](docs/decisions.md) · [Skill design notes (中文)](docs/skill-design.md) · [Change log](docs/changes.md) · [CC BY-NC 4.0](LICENSE)

Four independent [Agent Skills](https://agentskills.io/) for people who review, submit and maintain pull requests. Paste a PR link, point to a branch or share a patch. Start with the one you need.

| You say | Install | What to expect |
| --- | --- | --- |
| “Review these PRs.” “They pushed a fix.” “Fix the review comments.” | [pr-review-and-feedback](skills/pr-review-and-feedback/SKILL.md) | Check concrete failures, related changes and fixes. Track each reviewer's request. |
| “Write the PR.” “How should I reply?” “Add screenshots.” | [contribution-writing](skills/contribution-writing/SKILL.md) | Draft from the final change, follow the project template and prepare evidence for the right destination. |
| “What's changed since yesterday?” “Why is CI stuck?” | [maintainer-triage](skills/maintainer-triage/SKILL.md) | Explain who needs to act, which revisions changed and what remains unknown. |
| “Set up private notes.” “Check my workspace.” “Upgrade my templates.” | [review-workspace](skills/review-workspace/SKILL.md) | Preview a layout, maintain templates and organize detailed records. |

**A reviewer can be right about the bug and wrong about the fix.** For example, disabling a button can stop a second click while a network retry still writes a duplicate. The review skill checks both claims against the code.

## Quick start

From your project, use the [skills CLI](https://github.com/vercel-labs/skills) to select a skill and client. Replace the name for writing, triage or workspace management. Omit `--skill` to choose interactively.

```sh
npx skills add AleFlyX/pr-review-and-feedback --skill pr-review-and-feedback
```

For a local checkout, replace `AleFlyX/pr-review-and-feedback` with the path to the clone. Run `npx skills add ./ --list` inside the clone to inspect its packages. Check for an existing same-name installation before replacing anything.

Alternatively, copy just the desired folder from [skills](skills), including its license, references and any scripts, into a client directory below. Start a fresh session. You can use each skill alone. You do not need to install the entire repository or read the guides yourself.

| Client | Project directory for the skill folders | Explicit example |
| --- | --- | --- |
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills/` | `/pr-review-and-feedback review this PR` |
| [Codex](https://developers.openai.com/codex/skills/) | `.agents/skills/` | `$contribution-writing draft the PR` |
| [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/subsystems/skills.md) | `.agents/skills/` or `.dsh/skills/` | `/maintainer-triage` in clients with a skills menu |

For the installer, `-a claude-code` and `-a codex` select those clients. If your agent has no skill menu, provide the chosen `SKILL.md` and let it open the linked guides. Discovery and tool access depend on the host. See [routing tips](docs/routing.md) if short requests miss.

### Optional private review workspace

Use [one workspace per target repository](docs/adr/0004-workspace-scope.md). Branches, linked worktrees and PRs from forks into that repository share its notes. Keep other targets and their permissions separate. Cross-project summaries are read-only.

For setup, checks, template upgrades or detailed record formats, install `review-workspace`. From a checkout of this version, run `npx skills add ./ --skill review-workspace`. If upgrading from the bundled version, switch the skill name in saved startup and maintenance commands. Keep existing notes where they are. The review skill can still find them, recheck prior findings and maintain an agreed tracker on its own.

After installation, ask `$review-workspace startup` in a personal clone to preview [workspace choices](skills/review-workspace/references/workspace.md). The first interactive full PR review can also offer setup. Reuse an agreed tracker, skip without writing or save a no-prompt preference for this clone. To start fresh, choose one layout.

- **Full** for ongoing maintenance. A dedicated private parent containing only the main clone gets a scoped AGENTS.md, one action list, `maintenance/`, `worktrees/`, `.cache/` and `.dtmp/`. The [storage guide](skills/review-workspace/references/records.md) covers a living decision index and short architecture decision records (ADRs).
- **Light** for occasional reviews. Keep one action list and PR and issue folders in shared Git metadata. These notes disappear with the clone.

For ongoing updates, say “Use this workspace to track my findings across reviews.”

### Maintain the workspace

Use `$review-workspace startup` to adopt an existing tracker. Full setup copies [eight templates and their guide](skills/review-workspace/assets/templates/README.md). Light setup uses built-ins until you choose a local override. Prefer local forms for future records.

- `$review-workspace check` lists local layout, link, template and duplicate diagnostics without making changes.
- `$review-workspace upgrade` previews diffs. Confirm all safe changes or name specific templates. Preserve local customizations, unknown copies, existing decisions and review history.

## Everyday requests

- **“Review this PR.”** Get an outside, read-only assessment, even for your own PR. A batch checks duplicate fixes, dependencies and joint regressions. For merge decisions, it also suggests a safe order or explains what blocks it.
- **“They pushed a fix. Look again.”** Recheck the original failure, separate regressions from earlier misses and explain changed severity. If distinct findings reveal a wider impact, a full re-review explains the design through one user journey. Focused checks stay focused.
- **“Which past reviews need me now?”** [Review follow-ups](skills/pr-review-and-feedback/references/follow-ups.md) distinguish unsent findings, requests awaiting a reply, checks to rerun, independent issues and decisions. Opt in to a private `PR-FOLLOWUPS.md` across reviews. Listing stays read-only.
- **“How does this PR work? Why does the bug keep coming back?”** [Trace the behavior](skills/pr-review-and-feedback/references/trace-behavior.md) before choosing a fix. Where the host permits it, a read-only subagent checks a separate path that could change the conclusion. Serious risks come with a brief on author replies, verified changes and remaining decisions.
- **“Fix the review feedback.”** Group related requests, check each remedy, fix locally and show what happened to each item. A draft, a code change, a reply and a resolved thread are separate outcomes.
- **“Implement this, then ask another agent to review.”** The [independent reviewer](skills/pr-review-and-feedback/references/independent-review.md) receives the goal and actual snapshot without the author's verdict. If delegation is unavailable, an implementing agent labels its own check as a self-review. A different agent can directly review your patch.
- **“Write the PR.”** Follow the repository's UI verification and screenshot rules. For visible changes without applicable rules, include [matching before and after images](docs/ui-evidence.md) once in the body or a comment draft, unless asked for text only. Drafting leaves uploads and publication pending.

The optional [GitHub feedback reader](skills/pr-review-and-feedback/references/review-threads.md) binds paginated threads and replies to the selected host and base repository. The [snapshot helper](skills/maintainer-triage/references/snapshot.md) distinguishes changes from gaps in exported data. Both have non-script alternatives. Project workflow and existing permissions still apply.

## A green test suite can miss a regression

In the [sample PR](evals/fixtures/first.patch), only active subscriptions should count. Each email should appear once, in order of its first active subscription.

| Input in order | Expected | PR result |
| --- | --- | --- |
| Inactive A → active B → active A | B, A | B |

**Request changes.** The loop adds inactive addresses to `seen`. When A becomes active, the code skips it as a duplicate. Move `seen.add()` inside the active branch and test the sequence above.

The [next revision](evals/fixtures/second.patch) fixes the loop. Its new test builds the input but never calls the function. Run that test against the broken version and it still passes. The [final revision](evals/fixtures/third.patch) adds the missing assertion.

## Two passing branches can fail together

In the [batch example](docs/evaluation.md#review-four-branches-together), one branch streams subscription rows. Another counts all rows before collecting active emails. Both pass their own tests and Git merges them cleanly. Together, counting consumes the iterator, leaving no emails to collect.

| Branch | Review result |
| --- | --- |
| `topic` | The target already has the fix. Keep the new regression tests. |
| `stream` and `counts` | Preserve both results in one pass before combining. Changing merge order alone leaves the failure intact. |
| `badge` | Needs the `received` field from `counts`. Review the child's own change separately from the stack. |

## Try it locally

From a clone, create a disposable PR with a brief and local branches. It has no remote or bundled skills. Open the printed directory with the review skill available to your agent and ask “Review PR.md”.

```sh
python3 evals/scenario.py review
```

Try `again`, `fix`, `batch`, `ui-comment`, `ui-report` or `queue` instead. For the original three revisions, run `sh evals/fixture.sh third`. See [evaluation instructions](docs/evaluation.md) for the short prompts, optional browser checks and comparison runs.

The Markdown skills need no Python. With Python 3.10+, Git and a POSIX shell, run `sh tools/check_skills.sh` for the offline tests. To compare versions, follow the [acceptance workflow](docs/acceptance.md). The [case bank](evals/cases.json) and [small trials in Chinese](docs/pilot.md) separate selection, guide reads and outcome quality. Session analysis only reads the local files you select.

## License

PR Review and Feedback © 2026 AleFlyX · [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). You may share and adapt the work for noncommercial purposes with attribution, a license link, and an indication of any changes. See the [full license](LICENSE).
