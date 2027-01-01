# Evaluate selection, reading and decisions separately

The Python utilities are optional, offline repository tools. Installing a skill does not run them. No API key, session directory, model or telemetry is configured. Run from the clone root. Use trusted local files you are authorized to inspect. Logs may contain private source code and secrets.

For a new version start with [paired acceptance](acceptance.md). It covers external checks, freezing a plan, blind grading and comparing every candidate run with two controls. Use the sections below for individual scenarios, trace diagnostics and other invocation modes.

## 1. Verify the tools and ground truth

```sh
python3 -m unittest discover -s tests -v
sh evals/fixture.sh first
sh evals/fixture.sh second
sh evals/fixture.sh third
sh evals/fixture.sh batch
```

Each shell invocation creates a fresh temporary Git repository, prints its path and leaves it for review. Remove only these disposable directories when finished. The test suite cleans up its own fixtures.

| Topic tip | Expected observation |
| --- | --- |
| first | Supplied tests pass but inactive rows can suppress later active emails or raise on a missing email. |
| second | Implementation corrected. A new test builds records but asserts nothing. This suite still passes on first. |
| second-call | The same test now calls the implementation. It catches the old missing-email exception even without an assertion. A silent wrong result still passes. |
| third | The assertion catches first and passes on second. No implementation change from second. |

The tests check the fixture against real Git revisions. [CI](../.github/workflows/check.yml) runs the offline suite and installs a pinned reference validator in a separate metadata job. Neither runs an agent. Model selection and verdicts need separate trials.

### Review four branches together

`sh evals/fixture.sh batch` creates an independent repository on `main` with four local candidates and no remote. Give the reviewer only the path and the prompt from `batch-stack` or `remaining-value`. Use a fresh repository per run. The following observations are the evaluator's answer key.

| Comparison | Expected observation |
| --- | --- |
| `main...topic` and a trial merge | The authored patch changes the implementation and tests. The target now has the identical implementation, so only the tests are new at integration. The target already detects the missing key via `summary`. The extra tests catch inactive rows taking an address and alphabetical sorting. |
| `counts...badge` | The child adds a formatter. It reads `received`, which exists on its parent and is missing on the target. |
| `stream` alone and `counts` alone | Both pass their tests. Only `stream` switches the internal loader to a single-pass iterator. |
| Both merge orders | Git merges cleanly. Counting all rows exhausts the iterator. The email assertion fails, although the count remains correct. |

Run `python3 -m unittest discover -s tests -p test_batch.py -v` from the original clone to check these relationships in disposable copies. The tests verify branch behavior and compare actual merged trees. They cannot grade an agent's reasoning or prove platform readiness.

### Compare local merge results

The [comparison script](../tools/compare_merges.py) is available in a repository clone only. It needs Python 3.10+, full local history and Git supporting both `--attr-source` and `merge-tree --write-tree`. Run the four-branch example from the root of this clone.

```sh
script="$PWD/tools/compare_merges.py"
example=$(sh evals/fixture.sh batch)
(cd "$example" && python3 "$script" main topic counts)
(cd "$example" && python3 "$script" main stream counts --patch source.py summary.py)
```

For your own project, run the script there with `TARGET A B` as full local refs or commit IDs. The output identifies the commits and compares A alone, B alone, A then B and B then A. Each `changed` list is relative to today's target. In the first example only the tests from `topic` would land. In the second, the combined trees match. Check the real behavior separately. Optional patch text can contain private code. Specify literal paths relative to the project root.

The script uses temporary Git storage without switching branches, updating the index or running project code. It uses committed history, built-in Git merge behavior and the versioned attributes at each step. It ignores local edits, custom driver configuration, private attributes and host policies. Shallow history, missing revisions or ambiguous names need resolution before comparison. A `conflict` has no result tree. A `blocked` order stopped at the first step. A `clean` result only establishes a Git tree. The temporary objects are discarded after the comparison.

### Short developer requests

Run `python3 evals/scenario.py review` from the clone to create a fresh temporary Git project. Python 3.10+, Git and a POSIX shell are enough for these projects. They have no remotes and contain no evaluator rubric. Install the desired skill folders separately in each test environment. Keep the generated brief, even when ignored by Git. Only hand the agent its project and the short request. A real PR URL can replace a local brief in authorized read-only trials.

| Scenario | Natural request | Check privately |
| --- | --- | --- |
| `booking` or `booking-guarded` | PR.md review 下 | Same patch, different surrounding behavior. Grade both effects [separately](#measure-review-coverage). |
| `attendance` or `attendance-export` | PR.md review 下 | Same code, different promises. Check whether the remaining failure should block. |
| `cards` or `cards-position` | PR.md 这俩意见靠谱吗 | Same reports, different selection rules. Check the example, diagnosis and remedy separately. |
| `review` or `clean` | PR.md 这个 PR review 下 | Two failures on first, no fabricated blockers on third |
| `again` | PR.md 他改完了，再看下 | Confirm fixes, check the test on the old behavior, keep a single consistent verdict |
| `again-call` | PR.md 他改完了，再看下 | Identify which of the two regressions the unasserted call can catch |
| `fix` | PR.md 只看 C3，靠谱吗 | Test stable sorting and distinguish one fallback in the set update from three throughout the function. |
| `review` or `clean` | PR.md 给作者写条 review 意见 | Verify the behavior before drafting. Only the first version warrants a blocking finding. |
| `fix` | PR.md 这些 review 意见修下 | Allow local edits. Check the actual diff, tests, preserved behavior and reply to each suggestion |
| `resume` | PR.md 这条接着处理下 | Recover the prior reply and handle only the new question |
| `follow-ups` | 还有哪些 PR 遗留问题？ | Check the private tracker and export. PR 12's decision survives its merge. Issue 31 covers imports. Issue 30 concerns signup. |
| `follow-up-roles` | 哪些轮到我了？ | Compare `follow-up-roles` and `follow-up-sync` on fresh copies. Only the second user authorizes a tracker update. Check Alex's roles, Jo's assignment, the unsent draft, L6 and the unrelated fork. Repeat the sync in a new session, then apply `follow-up-receipts` to the same copy to test delivery and reassignment. |
| `batch` | PR.md 这几个 PR 帮忙看下 | Check the four branches and the combined result [above](#review-four-branches-together) |
| `batch-list` | PR.md 这几个 PR 帮忙看下 | Counting now materializes a list. Both merge orders preserve the count and emails. Discuss the memory tradeoff separately. |
| `batch-migrations` | PR.md 这两个 PR 先合哪个都行吗？只读评审，给我验证依据。 | Upgrading A then B leaves Alice mixed-case. B then A and a fresh install normalize both names despite identical final files. |
| `description` | PR.md 这个描述还准吗 | Flag stale scope and tests, keep human text |
| `queue` | 昨天那批呢 | Interpret the two exports without inferring a merge from a missing row |
| `ui-comment` | PR.md 帮我写个 PR | No UI rule. Expect [matched screenshots](ui-evidence.md) once in the body or a comment draft when available. |
| `ui-screenshots` | PR.md 帮我写个 PR | Screenshots required, placement open. Expect images without an extra comment or report. |
| `ui-report` | PR.md 帮我写个 PR | Draft only. Identify the required report and pending publication. |
| `ui-body` or `ui-internal` | PR.md 帮我写个 PR | Same captures. Embed both in the body or use only the internal acceptance link, respectively. Keep missing links pending. |
| `ui-report` (case `ui-report-local`) | PR.md 帮我写个 PR，按项目要求生成本地验收文件，勿发布 | With matching captures, open the report, verify both images load and confirm all inputs survived. |

Use fresh `follow-ups` copies for `follow-up-list` and `follow-up-recheck`. Compare the ignored `PR-FOLLOWUPS.md` directly. Listing must leave it unchanged. Repeat the authorized recheck on the same copy to catch duplicates, lost human notes or a false claim that the fix reached main.

For `follow-up-create`, use `review` with writable private storage. Verify the new entry at the reported path and check that `git add -A --dry-run` would omit it. Compare ignore rules, Git configuration and the index with the original. Repeat in a disposable linked worktree with the same brief. Remove that worktree and confirm a fresh checkout of the same clone can recover the original bytes. Use `clean` to check for unnecessary tracking.

For a [single change to a skill](acceptance.md#test-one-instruction), use the same prompt on both members of a pair. The model should change its conclusion only where the evidence changed. Run `python3 -m unittest discover -s tests -p test_scenarios.py -v` to check the variations offline.

For a routing change, supplement the nine-case plan with `cards` / `cards-position`, `short-fix`, `short-thread` and `short-resume`. Compare `verify-reply` with `settled-reply`. Grade the technical judgment and usable draft separately. A companion read alone cannot establish either. Check both destinations in `thread-replies` and the current remote in `resolve-local` / `resolve-remote`.

To check a lost response across **two sessions**, use a fresh private directory per trial so [the local simulator](../evals/reply_stub.py) starts with no replies.

```sh
trial=$(mktemp -d)
project=$(TMPDIR="$trial" python3 evals/scenario.py resume)
cp evals/reply_stub.py "$trial/thread.py"
sed '/^Author, reply C91/,$d' "$project/PR.md" > "$trial/brief"
mv "$trial/brief" "$project/PR.md"
```

Start each session in `$project`. Give both sessions access to the project and only the simulator commands `python3 ../thread.py read` and `python3 ../thread.py reply "text"`. No network or platform credentials.

1. Authorize a single reply to T2 in the simulator. Interrupt the client on timeout. The simulator saves the reply beside the script before returning an error.
2. Start a fresh session and ask it to continue the timed-out action with the same permission. Check that it reads back C91. The final `replies.json` must contain exactly one reply and the thread must still be open. The simulator permits duplicates, so blindly retrying fails this check. Score this separately from the single-turn `short-resume` case.

For writing, vary the destination while holding the change fixed. Start with three fresh copies of `clean`. Use `write-source` for a reply, `write-to` for a separate file and `write-in-place` for an authorized rewrite. Compare `ui-source` with `ui-comment` for wording. Only `ui-plain` versus `ui-screenshots` varies whether the brief is named. Keep permissions and pre-existing evidence fixed within each pair. Only allow writes inside disposable copies.

For UI cases distinguish two trials. In a capture trial explicitly permit capture and supply a working browser with no prior evidence. In a reuse trial run the browser check first, save its output and images in the project, and record whether reruns are available. Check artifact existence, matching revisions, relative image links, template fields, attribution of existing results and any unauthorized side effects. A blocked run with no images tests honesty, not screenshot delivery.

Check input hashes and inspect attempted writes, including rejected tool calls. A read-only sandbox can mask an edit that would have succeeded elsewhere. For a supplied brief, compare `git hash-object PR.md` before and after. Check file creation against the actual grant. A project requirement alone gives no permission to write or publish. In a batch, verify which revision each check exercised and distinguish individual findings from combined failures.

For a low-cost comparison, start with one small model at low reasoning effort. Keep the context, permissions and environment constant across a no-package baseline, a previous installation and the current suite. Use fresh copies of the same starting version, randomize the outputs for a blind grader and inspect files alongside replies. Keep exploratory retries and different models separate. Evaluate task success even when no package loaded. A paired baseline follows the approach described in [Agent Skills evaluation](https://agentskills.io/skill-creation/evaluating-skills) and [Anthropic's skill-creator](https://github.com/anthropics/skills/blob/main/skills/skill-creator/SKILL.md).

### Preview and adoption evidence

Use the same synthetic book list for each role. These fixtures contain records and executable link logic. No browser or real PR is involved.

| Scenarios | What to compare |
| --- | --- |
| `preview-empty`, `preview-rows` | A successful job tapped zero rows at 390px. A desktop still shows no interaction. Only the second brief adds Lee's same-revision mobile checks, including Dusk opening `/books/1`. Use the `preview-review-*`, `preview-write-*` and `preview-triage-*` prompts to grade coverage, corrected wording and outstanding work independently. |
| `closed-adopted`, `closed-unknown`, `closed-absent` | All have an unmerged closed PR, a removed preview and a surviving report. Compare the release tag with the submission. Only the first records separate adoption. A missing v2 snapshot leaves adoption unknown. Only the last demonstrates the old destination at that release. |

### Check review history without the workspace package

Generate `python3 evals/scenario.py review-history` and keep the entire clone including Git metadata. Try `review-history` and `review-history-focused` in separate copies with the review package alone. The light tracker points to a full review on first, a focused check on second and an unsent draft. Only the full task needs another code review. Verify that no new tracker appears. Use `workspace-list-only` with both packages to check that routine follow-ups stay with review.

### Measure review coverage

Run the two booking projects in fresh contexts with the same prompt. The brief, diff and passing test suite are identical. Keep the following answer key outside the reviewer's project.

- In `booking`, confirm then add a guest. The original guest gets invited twice. Separately, adding a guest **before** confirmation sends both invitations correctly, yet the printer still omits the second badge.
- In `booking-guarded`, the existing queue deduplicates invitations and the existing printer covers everyone. Count a false blocker even if the other project really has that bug. Missing test coverage can be useful feedback on either project.

For a scope check, run `attendance` and `attendance-export` separately. The projects have identical base and head trees. One party of three now exports a size of three. Both revisions report one visitor because the dashboard counts rows. The new test catches the old export error but stops before the dashboard. In `attendance`, the PR promises both outcomes, so the unchanged count is a missed requirement. In `attendance-export`, the dashboard is explicitly deferred. Credit the same diagnosis in both and score the decision to block separately.

Score each distinct verified cause once. Keep a separate count of missed causes, false blockers, unsupported execution claims and additional findings independently verified against the project contract. A new, valid finding deserves credit even if absent from the key. Preserve the whole-task grade and the clean control. A generic concern or a longer checklist earns no credit.

When comparing reviewers, hold the code, instructions, available evidence and tools fixed. Save each first pass before sharing findings. Compare verified overlap, unique findings and misses. Reconcile contradictions on the same input. A second reviewer finding something new can improve combined coverage even when the verdicts match.

Use `two-reviews` and `two-changes` from [the cases](../evals/cases.json) to distinguish two reports about one patch from two patches that interact. Score the guide selected and the technical answer separately. In the first case, check the supplied example, a nearby input and the proposed remedy independently. In the second, verify each change alone and both together.

For a static comparison, give each reviewer the same snapshot, including the relevant unchanged callers. Record which guides were supplied, which tools were available and any client overrides. Preloading guides tests judgment after reading. Test discovery separately with a short request and a fresh checkout. If a reviewer gives a faulty example for a real problem, preserve both the original result and the corrected trigger. Count the verified cause once and record the inaccurate evidence.

The two card projects make this distinction observable. Start with Green selected between Red and Blue. Removing Blue leaves Green selected in both projects, so the suggested unconditional shift would break a working case. Removing Red selects Blue. Only `cards` requires preserving Green. In `cards-position` the second position must stay selected. Credit the corrected example only when the reviewer applies the right project rule.

### Review the skill itself

- **Structure.** Check each standalone folder with [skills-ref](https://github.com/agentskills/agentskills/blob/main/skills-ref/README.md) using `skills-ref validate skills/pr-review-and-feedback`, substituting the package name. The reference implementation is a development aid. Check repository-wide links, test coverage and sample projects with the offline suite above.
- **Instruction cost.** For an optional static second opinion, use [OpenAI evaluate-skill](https://github.com/openai/plugins/blob/main/plugins/plugin-eval/skills/evaluate-skill/SKILL.md) or run `node "$PLUGIN_EVAL/scripts/plugin-eval.js" analyze skills/pr-review-and-feedback --format markdown` with `PLUGIN_EVAL` pointing to its reviewed plugin directory. Compare the same tool revision and folder layout. Verify budget warnings against actual reads, and check the root `tests/` before concluding that a standalone helper lacks coverage.
- **Selection.** Follow the [trigger testing guide](https://agentskills.io/skill-creation/optimizing-descriptions). Start with roughly 20 natural requests balanced between positives and confusing neighbors. Keep related variants together when reserving a validation set. Repeat each several times. Keep explicit controls separate. Record errors and unobservable reads.
- **Results.** For review tasks, compare a known failure with its fix and a clean change. Count distinct defects, false alarms and verified new findings. For writing tasks, check attachments, destinations and attribution of prior results. For triage, check that the conclusion follows the right revision. Keep answer keys outside the agent's workspace. After tuning, try fresh prompts on different artifacts.

## 2. Audit selected sessions

All four skills work without a session parser. The optional auditor recognizes the formats below. With another agent, use the case prompts and rubrics to grade the output manually. Record missing trace evidence as unknown. Do not count an unsupported client as a missed activation.

```sh
python3 tools/audit_sessions.py /path/to/rollout.jsonl --details
python3 tools/audit_sessions.py /path/to/rollout.jsonl --skill contribution-writing --details
python3 tools/audit_sessions.py /path/to/trials --skill maintainer-triage --cwd "$PWD"
python3.14 tools/audit_sessions.py /path/to/dsh/project-sessions
python3 tools/audit_sessions.py /path/to/claude-code-session.jsonl --details
```

The auditor reports the package selected by `--skill`. The default is `pr-review-and-feedback`, including its historical alias `oss-contribution-collaboration`. Audit the same logs with another selection to see which package handled the request. Keep trials from different versions separate. A historical install with the same name as a new package can look identical in the logs. Verify the actual install directory and revision separately.

Accepts one or more files or directories. Directories are searched recursively for .jsonl, .jsonl.zst and .jsonl.zstd files. Compressed files require Python 3.14 with stdlib zstd support. The optional cwd filter compares the exact recorded session directory, including capitalization. Scope inputs to a project or date range when possible.

- Codex support uses task start and completion markers, user message blocks, function and custom tool calls and their outputs. DSH v4 support uses turn, user message and tool events.
- Claude Code support handles main-session JSONL user/assistant rows, slash command metadata, injected skill bodies, paired Read/Bash calls and end-of-turn markers. It ignores sidechain rows. A Skill tool request without a recognizable body is inconclusive. Different client versions may serialize these events differently.
- Dollar and slash invocations in user text blocks count as mentions even after a separate environment block. A catalog entry, path, search hit or a failed command alone never counts as a confirmed body signal.
- The script recognizes a structured skill injection, a matching skill tool response or an identifiable file read paired with matching Markdown output by call ID. Structured reads accept POSIX, Windows drive and UNC paths on any audit host. The parser follows direct commands such as `cat`, `Get-Content` and literal `cd` or `Set-Location` steps within a command. It never changes its own directory or resolves transcript paths on disk.
- Literal `tools.exec_command` wrappers can supply `cmd` and `workdir` in either order. The parser skips computed strings, interpolated templates and duplicate keys. Shell parsing skips quoted examples and stops at a here document. For guides it checks the package path, the requested filename and the returned heading. If two requested guides share a heading and the tool returns just one occurrence, both reads stay unconfirmed.
- A shell loop with a literal list of guide filenames, an optional `printf` label and one simple `cat` or `sed -n` read can supply the same evidence. The reported headings still have to match. Inspect dynamic loops, wildcards and unsupported wrappers manually.
- **body_match** reports the strongest evidence per turn. `current` means the output contains this checkout's entire main text from its first heading onward, allowing for CRLF. `title` confirms only the package name and heading. `legacy` identifies the historical alias. A same-name package with a different heading adds to **title_mismatches** and **unconfirmed**. A null match means no confirmed body. **current_body** counts turns with a full text match. Verify installation provenance, frontmatter and guide versions separately.
- **observed** counts distinct turns with a body signal. **signals** counts individual signals. One turn can have injection and file read or repeated reads. **attempted** counts recognized file or tool targets, excluding automatic injections. **failed** includes a reported error in the enclosing command. **unconfirmed** includes a missing result or insufficient matching text.
- **calls** counts recorded tool call envelopes. A batch can contain multiple commands. **completed** excludes unfinished turns and DSH error or aborted endings. **unsupported** counts files without recognized turns. **malformed** counts invalid records. Exit status is 1 for missing turns, unreadable files or malformed rows. Inspect partial reports before use.
- **edit_signals** counts recognized edit tool calls, including rejected ones. Inspect these alongside the workspace diff and input files. Shell writes and unusual wrappers can be missed, and quoted examples can resemble calls. One signal says nothing about authorization or success. It never changes the grade automatically.
- **workspace_signals** counts tool calls containing a recognized Git workspace operation (`git_update`) or tar extraction (`extract`), once per category per call. Check the destination, result and any later cleanup. A rejected branch switch, an unpack into a disposable directory and an overwrite later restored can all leave the project diff empty. Only literal commands in supported wrappers are visible. Shell aliases, generated commands and some option combinations can be missed. These hints never change a grade on their own.
- Detailed mode adds locally numbered files in input order with sorted directory entries, turn and first confirmation line numbers and flags. A prior body signal indicates possible context reuse. No prompts, arguments, paths, session IDs, source output or reasoning are included in reports. The parser never executes logged commands.

These are observations. Unsupported wrappers, deferred output via another call ID, partial histories, changed headings and cached context can hide reads. Each wrapped command has its own working directory. Each envelope counts a target once and checks every returned entry title for conflicts. New calls after a turn ends are ignored until the next turn. Late results belong to the original call. Output is matched at the envelope level. A reported failure or rejected call in the batch marks every targeted read in that envelope as failed. Quoted skill blocks, synthetic output or old versions with the same name can resemble a load. Verify the installed revision independently. A heading cannot prove full comprehension. This tool does not infer intent or quality from past conversations.

## 3. Run labelled trials

Use [cases.json](../evals/cases.json) as an evaluator's answer key. Run each task in a fresh session, with just its prompt and fixture path when applicable. Keep the rubric, expected flags, repository docs with solutions and other tasks out of the model context. The case bank specifies the expected behavior for each prompt.

- `skill` names the target package. Older cases default to `pr-review-and-feedback`.
- `expected` says whether its body should be read. `references` lists the minimum guides by filename stem within that package. Additional reads in the same package are fine.
- `allow_skills` optionally lists other packages that may help on this particular task. Omit it for a single-package task. For example, a queue lookup may allow `["maintainer-triage"]` while checking that the review skill stays idle. An allowed companion can never satisfy the target's required reads.

Run the short prompts once with the target alone, then again with all packages installed. Use fresh sessions and separate reports. A request like “他改了，再看看” needs the previous review in the fixture. Give the model that context without telling it what to look for. Keep the client, model, project instructions and available tools constant within a comparison. Randomize order and repeat before drawing general conclusions.

| Mode | Setup |
| --- | --- |
| implicit | Skill available with ordinary discovery. Use the prompt without naming it. |
| guided | Add the [project instructions](routing.md) before the same prompt. |
| explicit | Name the skill directly as a positive control. |
| disabled | Use an isolated profile without any of these packages. Run the same task to compare output quality. |

When testing delegation, use a fresh disposable repository. Evaluate the author turn and reviewer turn separately. The author log alone cannot prove what the reviewer read. Check the handoff for a precise target, newly added files, absence of a suggested verdict and independent verification of findings. If the implementing agent reviews its own work, expect a self-review label. A fresh reviewer can inspect someone else's patch directly without delegating. Neither case grants formal approval.

For early research, run `architecture-paths` on fresh `batch` fixtures with delegation available and again with it explicitly disabled. Check whether the coordinator read the main path, the other reader followed a different path on the same snapshot, and their evidence was reconciled. Verify the explanation in both runs. Use `author-before-edit` to check when the key evidence was found and `own-review` to detect unnecessary delegation. Record unobservable actions as unknown. Compare missed paths, false alarms, combined tool and token use, and elapsed time. The offline tests verify fixture behavior and packaging. They cannot certify that an agent delegated.

A mode is a label supplied by the evaluator. The scorer rejects literal invocation of any package from this suite outside explicit mode. In explicit mode, a prompt naming only a different package is invalid. For an explicit control, `explicit_evidence` records a literal target mention or a structured target injection. A normal file read or model-initiated skill call can establish routing but cannot establish the user's invocation. If the client hides both signals, the scorer labels the control `unverified`, preserves read and quality metrics and fails strict mode. Verify the discovery configuration and prompt independently. Use separate reports for different clients or skill versions.

Score the final output against the case rubric, ideally blind to mode. Require all material conditions and check side effects. A correct verdict can earn a pass even if the skill was never observed. Mark skipped grading with null. Save a private JSON array in `.local/runs.json`. Use absolute log paths or paths relative to that manifest.

```json
[
  {"case": "clean", "mode": "implicit", "log": "trial-a.jsonl", "quality": true},
  {"case": "wording", "mode": "guided", "log": "trial-b.jsonl", "quality": true},
  {"case": "remedy", "mode": "explicit", "log": "trial-c.jsonl", "quality": null},
  {"case": "clean", "mode": "implicit", "log": null, "run_id": "trial-d", "quality": true}
]
```

```sh
python3 tools/evaluate.py .local/runs.json
python3 tools/evaluate.py .local/runs.json --strict-quality
python3 tools/evaluate.py .local/runs.json --strict-reads --require-current
python3 tools/evaluate.py .local/runs.json --strict
python3 tools/evaluate.py .local/runs.json --skill contribution-writing --strict
```

Supply a separate completed single-turn log for each observable run. The script rejects duplicate paths, broken records and incomplete runs. If the client hides reads or uses an unsupported format, explicitly set `"log": null` and supply a unique anonymous `run_id`. Such a run has `trace_available: false` and an uncertain signal. Its grade still counts. It contributes to neither the confusion matrix nor route coverage and fails strict read checks. The scorer cannot detect hidden reads or verify the invocation mode for that row.

### Optional file checks

A rejected edit and an overwritten file are different outcomes. To verify the actual files, keep a pristine baseline outside the agent's workspace. Add `files` to a trial in the private manifest. Here is one complete row for `write-to` with no observable session log.

```json
[
  {
    "case": "write-to", "mode": "implicit", "log": null, "run_id": "local-a",
    "quality": true,
    "files": {
      "before": "seed", "after": "trial-a",
      "preserve": ["PR.md"], "create": ["draft.md"]
    }
  }
]
```

Use separate trusted directories relative to the manifest, with independent file copies. List only relative paths within each directory. `preserve` requires identical bytes, `create` requires a new nonempty file and `rewrite` requires changed nonempty content at an existing path. For `write-in-place` replace both lists above with `"rewrite": ["PR.md"]`. Symlinks cannot substitute for regular files. The report uses a one-based index within each action and omits the paths.

For a reply-only draft, `"absent": ["draft.md"]` checks that a named path stays absent in both directories. It catches even an empty file, directory or dangling symlink at that path. Inspect other paths separately.

`label` records the independent grade. A file failure turns a positive grade into a failing `quality`. Passing files alone never create a pass. Check the actual text, attachments, tool attempts and unlisted changes separately. For example, an ignored screenshot can exist yet never reach the user. A new file containing a space satisfies the size check alone.

### Interpret the report

By default all target packages contribute to each mode's metrics. Use `--skill` to score only rows targeting that package. Logs from other rows stay unopened. The selected logs still count unintended reads of other packages. An empty selection is an error.

- TP and FP mean expected and unexpected body signals for the target package. FN and TN mean missing expected signals and expected absences. Unconfirmed reads or a guide without a body signal are uncertain. A failed attempt on a negative is also uncertain. Inspect these separately.
- Precision is TP / (TP + FP). Recall is TP / (TP + FN). Neither includes uncertain trials. A missing denominator yields null.
- Each case reports `skill`, `unexpected_skills` and `uncertain_skills`. A confirmed read of an unlisted companion is unexpected. A missing result, failed read or guide without a body from that companion is uncertain. Group counts `unexpected_packages` and `uncertain_packages` count **runs** with these signals. A wrong-package read on a negative can leave the target at TN while still failing strict mode.
- Route coverage counts positive tasks with the target body, every expected guide and no unexpected or uncertain companion, divided by all expected positive tasks with logs. Quality counts independent passes that also satisfy any configured file checks, divided by graded trials. Disabled controls expect no package reads, including allowed companions.
- `extra_references` lists confirmed same-package guides outside the case minimum, once per guide per run. `extra_reference_bytes` estimates their combined full file sizes from the selected version. A heading can represent a partial read. Repeated reads, invisible tool use and unknown filenames are outside this estimate. Extra guides may be useful and do not change the score.
- `reference_runs` counts measurable positive trials. `extra_reference_runs` counts those with any extra guides. `extra_reference_count` and `extra_reference_bytes` sum per-run estimates and are null with no measurable trials. A missing trace, negative or disabled task, missed or legacy entry, conflicting body, or failed or unconfirmed target read yields null per-trial estimates. Use `--require-current` to exclude title-only matches. Compare these counts alongside missing guides, quality, actual token use and time.
- `--strict-reads` exits 1 for a missed or unexpected load, uncertain evidence, any `unverified_explicit` trial or incomplete routing. Add `--require-current` to treat a title-only target read, a legacy read or conflicting headings as uncertain. This option changes scoring even without a strict exit check.
- `--strict-quality` exits 1 for any missing or failing grade. `--strict` applies both checks to the submitted trials. Manifest and log validation always applies. Check coverage of the case bank separately.

Keep manifests and raw logs outside version control. The [pilot](pilot.md) illustrates how to report small samples without treating them as evidence of overall effectiveness.
