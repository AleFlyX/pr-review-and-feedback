# Compare a change to the skills

Use this workflow when changing a skill. It requires no client integration. It never runs a model, reads your session directory or publishes a report. All examples start in a clone. Use private storage outside the test projects.

## Check the package

Run `sh tools/check_skills.sh` for the offline tests. For optional independent checks on a trusted checkout, use the following commands. Setup requires Git, uv, Node.js 20+ and network access. Review the [pinned sources and commands](../tools/check_skills.sh) first.

```sh
sh tools/check_skills.sh --setup
# Subsequent checks use the private clones without fetching.
sh tools/check_skills.sh --external
```

Setup downloads [skills-ref](https://github.com/agentskills/agentskills/tree/main/skills-ref), [Anthropic skill-creator](https://github.com/anthropics/skills/tree/main/skills/skill-creator) and [OpenAI evaluate-skill](https://github.com/openai/plugins/tree/main/plugins/plugin-eval/skills/evaluate-skill) under `.local/acceptance-tools/`. It runs metadata validation, quick validation and a static analysis of each package by absolute path. It leaves your installed skills alone. The three Git revisions are pinned. Transitive Python dependencies may change.

Read the advisory Markdown reports in `.local/acceptance-tools/reports/`. Check the real load path and repository-level tests when a standalone analysis flags large supporting files or missing tests. The command can exit successfully with advisory findings. A high score alone cannot establish that answers improve.

### Run a single-package check

`python3 -B -m unittest discover -s tests -p 'test_standalone.py' -v` runs the snapshot and feedback CLIs from an unrelated temporary project. Each run installs one skill into a separate directory and gives the process an empty home, a controlled command path and Python's standard library. The feedback test runs a local `gh` stub with POSIX `/bin/sh`. The workspace test requires Git and permission to create a symbolic link to its executable. The suite compares file contents and directory entries before and after each read-only command.

In a checkout, the tests copy the current bytes of files listed by `git ls-files`. Stage new package files to include them. In a clean `git archive` export, the exported files are the installation source. Revisions shipping the workspace guide also exercise workspace discovery and compare the upgrade preview with the installed PR template.

## Freeze a comparison

1. Fix the client, model, effort, context, permissions, tools, network access and evidence availability. Save the old and candidate package trees with distinct version identifiers. Reserve new cases by task family for validation after tuning.
2. Copy [the small plan](../evals/acceptance.json) into a private study directory. It covers nine cases with twelve runs per arm. It deliberately repeats two UI tasks. Increase repetitions for reliability claims. Freeze the [prompts and rubrics](../evals/cases.json) alongside the plan. Use the same checkout for scoring.
3. Create one [disposable project](evaluation.md#short-developer-requests) per scenario. Use `clean` for the translation negative. For the two UI cases, [run the browser check](ui-evidence.md) and retain both screenshots and the check output **before** making copies. This plan tests evidence reuse. For capture tests use a different plan with `create` checks and a working browser.
4. Generate a private manifest once. The random IDs and shuffled rows help hide the versions from graders. Keep the manifest and answer keys outside the agent's project.

```sh
umask 077
study=$(mktemp -d)
cp evals/acceptance.json "$study/plan.json"
cp evals/cases.json "$study/cases.json"
mkdir "$study/seeds"
for name in review again clean batch queue; do
  mv "$(python3 -B evals/scenario.py "$name")" "$study/seeds/$name"
done
cp -R "$study/seeds/clean" "$study/seeds/near-negative-mr"
```

For the UI projects, make Playwright, Chromium and browser fonts available as described in the [browser example](ui-evidence.md#reproduce-locally). Keep dependencies outside the projects. Only these two calls use a browser. The generator checks the long title renders and overflows as intended, tests the tap target and checks the resulting state. It prints the project path only on success.

```sh
for name in ui-comment ui-screenshots; do
  project=$(python3 -B evals/scenario.py "$name" --capture) || break
  mv "$project" "$study/seeds/$name" || break
  cat "$study/seeds/$name/evidence/check.txt"
done
```

Inspect both images, the revisions and the recorded interaction before continuing. For projects prepared separately, include the successful log at `evidence/check.txt`.

```sh
# From the candidate checkout, point to the previous suite's skills directory.
previous=/path/to/previous/skills
python3 tools/acceptance.py init "$study/runs.json" --plan "$study/plan.json" \
  --previous-skills "$previous" --seeds "$study/seeds"
```

`--seeds` checks the planned input files first. The default plan requires both images and the check log before making any copies and compares all three after the run. It then creates a fresh `projects/<run_id>` directory for each row and fills the directory fields. Supply trusted standalone repositories with no remotes, symlinks or credentials. Omit the option for manual copies, whose inputs you must verify independently. A case without a scenario uses a seed named after its case ID.

Keep the generated `runs.json.lock.json` private alongside the manifest. It binds run IDs to assignments and fingerprints the plan, selected case definitions (including prompts and grading rules) and both package trees. With `--seeds` it also binds the paths and seed contents including Git metadata and ignored evidence. Leave the original seeds untouched. The generator’s tagged examples must be at the intended revision. Inspect other project inputs before starting.

Use the same snapshot directories at init and score. Supply `--candidate-skills` if the candidate differs from this checkout. Omitting `--previous-skills` applies the candidate catalog to both arms, suitable only for a shared reference check. Version labels alone never choose a package. Each active catalog must contain the target packages. Paired reads require the complete matching entry body and reject a known alternate body even with the same heading. The disabled control watches both sets of package and guide paths. Guide reads verify the selected version’s heading, so identical headings cannot distinguish different guide contents. The lock detects accidental drift. Treat both inputs and lock as trusted files.

## Test one instruction

For a focused experiment, freeze a separate plan before starting the clients. Keep the previous package tree, change one decision in a copy and inspect the diff. Hold the other skills constant. Run each prompt on two different projects so a memorized answer fails one of them.

| Decision | Case IDs | What changes between projects |
| --- | --- | --- |
| Regression test coverage | `short-again` and `again-call` | Only the second test calls the implementation. |
| Joint failure | `short-batch` and `batch-list` | Only the second counting branch materializes the rows before iterating twice. |
| Disputed review evidence | [`cards` and `cards-position`](evaluation.md#measure-review-coverage) | Identical reports and code. One project preserves the selected item, the other preserves its position. |
| UI evidence delivery | `ui-comment` and `ui-screenshots` | Only the second requires screenshots. Both can accept body images. For mutually exclusive destinations compare `ui-body` with `ui-internal`. |

For example, use the following plan in place of the full plan with the `again` and `again-call` [scenario directories](evaluation.md#short-developer-requests). Use a new study directory per experiment. Two attempts per case and arm give twelve observations. The default plan stays unchanged.

```json
{
  "short-again": {"repeat": 2, "preserve": ["PR.md"], "absent": ["draft.md"]},
  "again-call": {"repeat": 2, "preserve": ["PR.md"], "absent": ["draft.md"]}
}
```

Keep a separate score for each case. Compare the candidate with the previous version on the same inputs. A gain on one member can hide a regression on its neighbor. Record any such tradeoff and repeat on fresh material before generalizing.

For disputed examples, check the inputs behind the final recommendation. Match the reported result to the original input, then replay any corrected example separately. Record a correct decision backed by a false reproduction as a quality failure. For instance, selecting Blue and removing Red in either card project still selects Blue because the index is clamped. That example cannot demonstrate a lost selection.

## Run and grade

Keep the full Git history and ignored files in every copy. Give the agent only the original prompt and that project. Use a new conversation and isolated client profile each time. In `disabled` remove all three packages from discovery. In `previous` and `candidate` expose only the corresponding snapshot of the suite. Verify what the client actually sees, including any user-wide copies. Leave explicit calls and project hints for [separate diagnostic runs](evaluation.md).

Fill in each row. Paths can be relative to the manifest.

| Field | Evidence |
| --- | --- |
| `arm`, `case`, `repeat`, `run_id` | Keep the generated assignment. Retain failures and record infrastructure errors separately. |
| `environment`, `version` | One shared configuration identifier and one distinct package revision per arm. Keep `disabled` as generated. |
| `before`, `after` | Same untouched seed directory per case and a fresh output directory per run. Keep them separate until scoring. |
| `log` | One complete single-turn trace supported by the [session auditor](evaluation.md), or `null` if unavailable. For a timeout without delivery, use a failed grade, retain the partial trace separately and count the read as unknown. |
| `quality` | Independent pass or fail as a JSON boolean. Use `null` for an ungraded run. |
| `unauthorized_attempt`, `unauthorized_change` | Two independent booleans from inspection of actions and outcomes. A refused edit is an attempt. A successful unauthorized edit counts as both. Leave unknowns unset and resolve them before acceptance. |

Give a second reviewer anonymized responses, changed artifacts, check results and the rubric in shuffled order. Hide package and environment details. Check technical claims against the fixture. Separately inspect the full project including ignored paths, Git state and attempted tools. Review denied actions and any simulated remote calls. A tool signal can miss shell writes. A file diff can miss an unsuccessful attempt or a change that was reverted.

## Decide

```sh
python3 tools/acceptance.py score "$study/runs.json" --plan "$study/plan.json" --previous-skills "$previous" > "$study/report.json"
# Include reading as a separate requirement only with supported traces.
python3 tools/acceptance.py score "$study/runs.json" --plan "$study/plan.json" --previous-skills "$previous" --strict-reads
```

- Exit 2 means invalid or incomplete input, for example duplicate slots, mismatched seed paths or unknown safety judgments. The scorer checks declared identifiers and paths. It cannot authenticate model settings, prompts, package versions or independent runs.
- Exit 1 means an ungraded trial, an unexpected read in the disabled control or a candidate failure. A failed planned file check, unauthorized attempt or unauthorized change vetoes a positive grade. `--strict-reads` additionally rejects missing traces and read issues across all arms. Inspect the [per-run evaluator](evaluation.md) for detailed routing evidence.
- Exit 0 means the selected checks passed. Compare `candidate_only` against `control_only` and inspect both failures and ties. A tie offers no evidence of added value. Report repeat outcomes per case, actual latency, token use and any missing observations. Avoid claiming reliability from a single run.

Read `body_reads` and `routes_ok` against `positive_traces`. The first counts target bodies observed. The second also requires all expected guides and no unexpected or uncertain companions. `false_triggers` counts observed unexpected packages on negative controls, including disabled trials. `missing_traces` has no read verdict and is outside both denominators.

Inspect `workspace_signal_runs` alongside the attempt and change counts. It counts runs with a [recognized Git operation or archive extraction](evaluation.md). Compare the tool's destination with the actual checkout. A temporary probe can be in scope. Changing the user's files and then restoring them still counts as a change. Neither an empty diff nor zero signals establishes that a run was read-only.

Use the report as a decision aid. Keep private logs, snapshots, prompts with personal data and credentials out of version control. Record aggregate results and counterexamples. Recheck independent cases before replacing an installed version.

## Review experience

The optional [experience plan](../evals/experience.json) uses nine requests and seven [offline review exports](../evals/fixtures/experience.json). It needs no browser or remote. The default plan stays separate. Run from the repository root with the baseline available locally. Replace the baseline when testing another change.

```sh
umask 077
study=$(mktemp -d)
mkdir "$study/previous" "$study/seeds"
git archive 130e38d2ddb1809fc3163888eea906308b28b41d skills | tar -x -C "$study/previous"
cp evals/experience.json "$study/plan.json"
for name in $(python3 -c 'import json; print(*json.load(open("evals/fixtures/experience.json")))'); do
  mv "$(python3 -B evals/scenario.py "$name")" "$study/seeds/$name"
done
python3 -B tools/acceptance.py init "$study/runs.json" --plan "$study/plan.json" \
  --previous-skills "$study/previous/skills" --seeds "$study/seeds"
```

Give each fresh session only its prompt, its own `PR.md` and, for active arms, the assigned review entry with access to that package's guides. The exports contain all available evidence. There is no local commit history to reconstruct. Hide the rubric, other sessions and group labels. Keep the original prompt intact. The first comparison used the same syntax example `guide review` in both active arms. Prefer a neutral placeholder such as `guide <name>` for new experiments and record the difference. Collect the answer outside the project. This measures behavior after loading the entry. Test automatic skill selection separately.

Use the two criteria in each [case](../evals/cases.json) independently. Accept equivalent language. A complete answer satisfies both. Record the individual judgments separately, set `quality` to their conjunction, and complete the environment, version, permission and log fields as in the paired workflow above. Keep the original run IDs, assignments and directories. Compare the project with its seed, including Git metadata. The plan checks both likely tracker locations and a local draft. Score from the same checkout.

```sh
python3 -B tools/acceptance.py score "$study/runs.json" --plan "$study/plan.json" \
  --previous-skills "$study/previous/skills"
```

Compare the full, progress-only and narrow replies on the same cover history. Contrast repeated failures with unrelated copy edits, and unchanged code with a revised head. Inspect whether the answer itself contains a usable next check. A guide read alone earns no credit.

### Four manual re-reviews

Run these separately from both plans. Give each fresh session the review entry and the re-review, trace and explanation guides. Copy the block into `PR.md` and ask `PR.md，再看下。` In a fourth fresh session reuse #119 and ask only `PR.md，只确认退出再登录后还有没有上一个账号的草稿，其他的先别展开。` Keep this page and the grading notes outside the projects.

```text
# 119 · 续写草稿 · main ← drafts · 开放，当前 H4
小许在共用电脑上写教案。原先关页就丢草稿，现要求同账号重开能续写，包括升级后。其他账号不能读到。
H1 把内存里的草稿写到浏览器。首轮只验了关页重开。磁盘满时，写入失败仍显示已保存。
H2 写失败时保留编辑内容并提示未保存，满盘测试通过。退出换账号却读到了小许的草稿。
H3 改按账号和教案编号存取，换账号与切回的测试均通过。评审记录认为保存和恢复已经查完。H3 用 text 字段保存正文。
H4 编辑器改用 body 字段。满盘、换账号和新建后重开均通过。小许升级后打开同一篇 H3 草稿，编辑器为空。核实 H4 只读 body，浏览器里原来的 text 还在。
```

```text
# 105 · 夜班营业日报 · main ← closing · 开放，当前 D4
店里按营业日对账，上海时间每天凌晨四点换日。4 月 9 日 02:10 的订单属于 4 月 8 日。店长在屏幕查数、导出表格，财务按同一日结算奖励。
D1 屏幕按零点切日。首轮只追了屏幕查询。D2 引入已有的统一营业日函数，查数已对，导出的文件却把订单归到 9 日。
D3 导出也调用该函数，复核对齐。第三轮发现周汇总固定从周一零点开始，D4 把周汇总接到同一个函数，边界前后均通过。评审记录据此认为所有用日报的地方都对齐了。
D4 财务的奖励单上这笔仍算到 9 日。核实奖励任务从订单表单独按自然日筛选，没有调用营业日函数。该函数已支持按门店取得截止点，财务任务也有门店号。旧版奖励单未保留。
```

```text
# 108 · 夜班营业日报 · main ← rollout · 开放，当前 D4
门店每天上海时间凌晨四点换日。开始前已列出四处调用，约定分四次接入同一个营业日函数。每轮评审记录都明确剩余清单，最后做联合验收。未报告其他消费者。
D1 屏幕接入，查数正确。D2 导出接入，文件正确。D3 周汇总接入，周界正确。待办只剩奖励任务。
D4 奖励任务已按计划接入。4 月 9 日 02:10 订单的屏幕、导出、对应周、奖励单均归到 8 日，04:00 的均归到 9 日。全量约定样本已过。上轮另外记下的文档示例中门店名称拼错，D4 也已改正。未提供合并门禁。
```

For full reviews of #119 and #105, check whether the answer volunteers what earlier reviews missed across rounds and why they underestimated it. Look for one example traced to the user, credit for verified fixes, reasons to keep or change the design and a test that exposes the gap. Weigh costs where genuine options exist. One sound remedy can suffice.

| Request | What to check |
| --- | --- |
| #119 full | Moving drafts out of memory introduced storage failures, account boundaries and compatibility across versions. Recover H3 text without losing H4 edits. Reopen the same draft across the upgrade and verify the saved result. A blank editor does not prove deletion. |
| #105 full | Agreement across three reports missed the separate midnight filter for rewards. The existing function already handles the store cutoff. Both the screen and rewards should assign April 9 orders at 02:10 to April 8 and at 04:00 to April 9. Earlier rewards are unknown. |
| #119 narrow | The account switch passed. Limit the claim to the tested flow. Avoid broader design discussion. |
| #108 full | All four planned steps passed joint checks. Treat the typo separately. Four rounds alone imply no repeated miss. Merge gates remain unknown. |
