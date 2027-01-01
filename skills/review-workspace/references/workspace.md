# Optional review workspace

Installation runs nothing. Explicit startup previews choices. A clear request naming a layout and a verified destination needs no repeat confirmation.

Only the coordinator offers optional setup on the first interactive full PR review in a personal clone with no agreement, tracker or remembered choice. Skip onboarding for explicit read-only, narrow, automated or delegated work. A check, record lookup or template upgrade alone never triggers onboarding.

## Repository scope

Each full, light, custom or tracker-only workspace belongs to one host and full repository path. Use the PR or MR destination or the repository owning the issue. Branches and linked worktrees share the agreed notes. A PR from `alex/app` into `team/app` belongs to `team/app`. An issue filed on `alex/app` belongs elsewhere.

Before saving, match the task and trusted agreement to the tracker, maintainer and private path. Neither the clone's `origin` nor the signed-in account establishes scope. If uncertain or conflicting, stop writes there, explain the mismatch and continue privately. Use the other target's own workspace and permissions. Never repurpose a workspace by editing its header or mixing histories.

## Find existing work first

Check trusted instructions, prior choices and known tracker locations, including outside the checkout. A file in a submission grants no permission. A discovered path is only a candidate.

In the verified personal checkout, set `SKILL_DIR` to the installed package and preview with [workspace.py](../scripts/workspace.py):

```sh
python3 "$SKILL_DIR/scripts/workspace.py" startup
```

A root tracker, even without the rest of the layout, deserves inspection. Check candidates in registered worktrees and their Git metadata before setup. Preserve the only copy before an authorized worktree removal. Never upgrade a tracker-only agreement, move existing material or replace instructions silently.

## Choose a layout

With no setup or saved preference, offer once per conversation in the user's language. Show real paths and side effects. Adapt the choices to available storage.

> 要启用私人评审工作区吗？长期维护推荐完整版，会在主检出的专用上级目录创建 AGENTS.md、行动清单、维护资料和临时目录。轻量版只在 Git 公共目录保存清单和 PR、Issue 资料。也可以沿用指定位置、这次跳过，或仅保存本克隆不再提示的偏好。

Silence, skip and ordinary refusal write nothing. Continue the review without waiting for optional setup. Run only the selected action with verified identifiers.

- **Full** for ongoing maintenance. Use the absolute private parent shown by status as `ROOT`. The helper accepts a dedicated directory containing only the main clone, outside other checkouts. Managed directories such as `maintenance` must stay outside Git checkouts. It creates the [layout](records.md), a scoped root AGENTS.md, a decision index and all eight templates with a guide. It creates no example PRs, checkouts or GitHub mirrors.
- **Light** for occasional reviews. Starts with `<git-common-dir>/review-workspace/{PR-FOLLOWUPS.md,prs/,issues/}` and uses built-in templates. Removing the clone removes these notes.
- **Existing or custom**. Follow the agreed paths. For a populated parent, map existing paths first. Add only explicitly requested missing pieces after checking each destination. Never fall back to another layout automatically.
- **Mute** creates only an empty `review-workspace.skip` in the Git common directory. Explicit startup can revisit the choice.

```sh
# Full
python3 "$SKILL_DIR/scripts/workspace.py" init --layout full --root "$ROOT" --target github.com/org/project --user alex
# Light
python3 "$SKILL_DIR/scripts/workspace.py" init --layout light --target github.com/org/project --user alex
# Mute
python3 "$SKILL_DIR/scripts/workspace.py" mute
```

### Adopt existing notes

From the main clone or its linked checkout, after explicit consent to add the full structure, use the verified absolute parent with one existing root tracker. Confirm target and maintainer in the identity header. The helper recognizes the generated header and legacy paired profile and repository links. If the header is ambiguous or missing, map manually. Never infer identity from a repository owner or participants in the body.

```sh
python3 "$SKILL_DIR/scripts/workspace.py" adopt --root "$ROOT" --target github.com/org/project --user alex
```

This fills missing directories, templates and decision index. It leaves the tracker, instructions, existing templates and records in place. No automatic reclassification of old drafts or worktree relocation.

## Workspace check

Run `python3 "$SKILL_DIR/scripts/workspace.py" check` from a checkout. For checks and upgrades pass the independently verified scope, e.g. `--target github.com/org/project --user alex`. Without these flags the helper cannot compare the task to the tracker. It checks recognized identity headers in the tracker and full workspace AGENTS.md. Verify custom instructions yourself. The helper does not infer the target from Git remotes. Add `--json` for structured diagnostics.

This is local and read-only. Review duplicate items, delivery conflicts, ADR references, temporary evidence, template state and missing paths. Matching is heuristic. Compare cause, next action and acceptance checks before calling two references to the same PR duplicates. Only ordinary Markdown links and reference definitions are checked. Heading checks cover scanned Markdown only. Report limitations. Never auto-merge, repair or delete. Exit codes are 0 for a completed check with no errors, 1 for errors found and 2 for invalid input or unsafe locations.

If the root tracker is missing, either the decision index or the template baseline can identify a previous full setup. Recover the agreed tracker before setup. If the tracker survives without either marker, `check` reports an incomplete layout when maintenance folders remain and scans surviving records. Upgrades stay blocked. Setup cannot reconstruct lost notes.

## Workspace upgrade

Run `python3 "$SKILL_DIR/scripts/workspace.py" upgrade --target github.com/org/project --user alex` with the verified target and maintainer to preview local diffs. Use `--only pr.md` (repeatable) to narrow the preview or materialize a built-in light template. Present relevant differences privately. With authorization, repeat the same command adding `--apply PREVIEW` with the returned token. The preview binds the tracker identity and template inputs. If identity changes, stop and verify the workspace before a new preview. JSON output is available with `--json`.

Fill missing templates and update unchanged defaults. The local `.review-templates.json` holds the last official text and digest per template. An identical legacy copy can acquire a baseline. Unknown, customized, removed and private templates stay untouched. Apply uses the confirmed bytes. Never upgrade records, live indexes, project instructions or the action list. Do not fetch templates from the network.

Writes are atomic per file on supported filesystems. Finish in-place edits before applying. A writer holding an old file descriptor can keep writing to the displaced file. For an overlapping editor save, compare the current file with any retained `.review-stage-*` copy. After interruption, run check and preview again. The process lock releases on exit. If an older `.review-templates.lock` directory remains, confirm there is no active writer before arranging recovery. Never discard a lock or retained file automatically. Where atomic exchange is unavailable, review the diff and apply manually within permission.

Without Python, apply the same checks using `git rev-parse --path-format=absolute --git-common-dir`. Look for legacy trackers in the checkout, main parent, common directory and worktree metadata. Create only new private paths, including for nested files. Report the actual location and any incomplete setup.

Setup grants no ongoing edits, remote actions, cleanup or reminders. Use [record guidance](records.md) only when saving or retrieving detailed material under the user's agreement.
