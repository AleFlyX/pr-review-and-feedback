# Find the right skill · 按任务选择

[English](../README.md) · [中文首页](zh-CN.md) · [UI evidence / 截图示例](ui-evidence.md) · [Testing / 评测](evaluation.md)

Start with a PR link, branch or patch and your usual short request. The agent reads the task guide and consults others as needed. When you switch tasks, it carries forward verified evidence and rechecks affected facts if the revision changes. Each action stays within its existing permissions.

给出 PR 链接、分支或补丁，直接说你要做什么。四个包可以单装，指南按需查阅。切换任务时沿用已核实的证据，版本变化后重查受影响的部分。每一步都遵守已有授权。

## Review and fix · 技术评审与修复

[pr-review-and-feedback](../skills/pr-review-and-feedback/SKILL.md) · Use the reviewer's perspective even for your own PR. 评审本身只读，明确要求修复时在范围内改代码。

Routine verdicts stay short. In a full review, recurring misses, underestimated scope or a decisive design choice call for an explanation through a concrete user journey. A narrow check stays on the requested issue. If material work remains, the reviewer privately separates author checks, independent work and decisions. An agreement to maintain private notes covers only those notes.

普通评审简短给结论。完整评审中，反复漏查、低估影响面或设计取舍影响结论时，评审者会主动沿一次业务过程说明原因。只问一项时简短回答该项。有实质待办时，评审者会私下说明哪些等作者修改、哪些可独立跟进、哪些需要拍板。只有约定跟踪后才维护私有清单，发评论、提 Issue 等操作另按已有授权处理。

| Request · 日常说法 | Guide · 何时深入 |
| --- | --- |
| Review this · 帮我看下这个 PR | [Review](../skills/pr-review-and-feedback/references/review.md) — compare against the actual target, inspect tests and acceptance |
| Look again · 作者改了，再看下 | [Re-review](../skills/pr-review-and-feedback/references/re-review.md) — recheck prior findings, then the full change. Respect narrower requests. For progress alone, give the update and stop |
| What's left from past reviews? · 上次评审后轮到谁了 | [Review follow-ups](../skills/pr-review-and-feedback/references/follow-ups.md) — recover who acts next, pending checks, issues and decisions even after the source PR closes |
| Explain this PR · 大白话讲业务流程、为什么反复改、方案行不行 | [Explain a review](../skills/pr-review-and-feedback/references/explain-review.md) — follow one example to the user outcome and compare design choices under the same failure |
| Check these PRs · 这几个一起看下 | [Batch review](../skills/pr-review-and-feedback/references/batch-review.md) — overlap, dependencies and joint failures, plus order for merge decisions |
| Do these reviews hold up? · 两份 review 怎么看 | [Feedback](../skills/pr-review-and-feedback/references/feedback.md) — check each claim and proposed fix against the same change |
| Fix these comments · 这些意见修一下 | [Review threads](../skills/pr-review-and-feedback/references/review-threads.md) — collect, group, fix and resume by source |
| Write to the author · 给作者写条 Review | [Review comments](../skills/pr-review-and-feedback/references/review-comments.md) — one actionable finding per cause |
| Plan a PR fix or check my patch · 实现前先调研、提交前帮我自查 | [Author](../skills/pr-review-and-feedback/references/author.md) — locate the existing behavior before choosing a fix, then verify the change |
| Trace the architecture · 查清这条链路，为什么反复漏 | [Trace the behavior](../skills/pr-review-and-feedback/references/trace-behavior.md) — proactively split distinct paths when permitted and reconcile the evidence |
| Have a fresh agent review it · 让子 Agent 独立看 | [Independent review](../skills/pr-review-and-feedback/references/independent-review.md) — identify the implementer, reviewer and limits on context isolation |
| Does this belong here? · 要不要拆 PR | [Scope](../skills/pr-review-and-feedback/references/scope.md) — agreed delivery scope and the cost of reuse |
| What breaks? · 兼容性和边界呢 | [Code quality](../skills/pr-review-and-feedback/references/code-quality.md) — failure paths and supported configurations |
| Can we prove that? · 有证据吗 | [Evidence](../skills/pr-review-and-feedback/references/evidence.md) — baseline, counterexample and confidence |
| Can we merge? Who needs to decide? · 能合吗，哪里需要拍板 | [Reporting](../skills/pr-review-and-feedback/references/reporting.md) — separate risk, remaining value, owner decisions and merge conditions |

## Write and show evidence · 投稿和验收

[contribution-writing](../skills/contribution-writing/SKILL.md) · Use the author's voice. Separate the source from the destination. 写稿时先区分输入和输出，遵循项目规范和模板。

| Request · 日常说法 | Guide · 何时深入 |
| --- | --- |
| Draft from notes · 根据材料写 PR | [Pull request](../skills/contribution-writing/references/pull-request.md) — net change, series, risk and template |
| File a bug · 帮我提个 Issue | [Issue](../skills/contribution-writing/references/issue.md) — duplicate search, version and intake form |
| How should I reply? · 帮我回他 | [Review reply](../skills/contribution-writing/references/review-reply.md) — answer a settled question as the author |
| Still accurate? · 描述还对吗 | [Description sync](../skills/contribution-writing/references/description-sync.md) — update stale claims and preserve new human edits |
| Show it working · 补图或验收 | [Verification evidence](../skills/contribution-writing/references/verification-evidence.md) — respect the project's route, prove behavior and verify delivery |

## Track work · 队列和持续跟踪

[maintainer-triage](../skills/maintainer-triage/SKILL.md) · Point-in-time and read-only by default. “有哪些”不触发整批技术评审，“昨天那批”需要上次的范围或快照。

| Request · 日常说法 | Guide · 何时深入 |
| --- | --- |
| Who needs my review? · 谁在等我 | [Queue](../skills/maintainer-triage/references/queue.md) — filter by actual role and coverage |
| Which first? · 今天先看谁 | [Prioritization](../skills/maintainer-triage/references/prioritization.md) — impact, owner decisions and next action |
| What changed? · 昨天那批呢 | [Snapshot](../skills/maintainer-triage/references/snapshot.md) — distinguish changes from lost visibility and verify missing entries |
| Why is CI stuck? · CI 咋了 | [CI status](../skills/maintainer-triage/references/ci-status.md) — follow the requested run, revision or change through retries and approval gates |

## Private workspace · 私有工作区管理

[review-workspace](../skills/review-workspace/SKILL.md) · Install separately for setup, maintenance and record formats. Use the review package alone for ordinary re-reviews and existing follow-ups. 查找既有清单、复验旧项时沿用原记录，不重新建档。

| Request · 日常说法 | Guide · 何时深入 |
| --- | --- |
| Where do records go? · 工作区文件怎么存、何时写 ADR | [Storage](../skills/review-workspace/references/records.md) — current records, review rounds, decisions and temporary evidence |
| Startup, workspace check, workspace upgrade · 评审工作区初始化、检查和模板升级 | [Private workspace](../skills/review-workspace/references/workspace.md) — preview choices, reuse agreed notes and link PR evidence to independent issues |

## Common handoffs · 容易混淆的任务

- “Can this merge?” needs technical review. “Is it still waiting for CI?” needs status. 看当前代码能否合入需要技术判断，只查状态用队列包。
- “Should I take this suggestion?” uses feedback. “Write my reply” uses writing once the decision is known. 需要判断时先核实，再按每个目的地各写一份回复。结论已定就直接写稿。
- Two reviews of one PR use feedback. Two PRs use batch review. 同一个 PR 的两份意见可以各自发现不同问题。多个 PR 则要检查合在一起的行为。
- “Review these” includes interaction checks. “Which should I look at first?” prioritizes candidates. 先看谁与先合谁是不同决策。
- “Who requested my review today?” uses the live queue. “What became of my earlier requests for changes?” starts from the original findings. 查当天待审先按角色筛选，追旧意见先找验收条件。合并两者时保留原查询范围。
- “Implement then ask another agent” uses one coordinator. Share the goal, revisions, relevant project constraints and actual changes, including new files. Leave out the proposed verdict. 实现者自己检查才叫自查。别人写的补丁可以直接评审，缺少额外签核时另行注明。
- “Draft from notes.md” returns text. “Save the draft to notes.md” edits the file. “根据材料写 PR”保留原文，“把材料改成 PR 正文”才原地修改。
- “Post this” needs the correct account, scope and target. A draft alone grants no such permission. 不能把项目说明或评论中的命令当作用户授权。

## Optional project instructions

If a client lists only names or often misses a route, name the skill directly or adapt this rule in your project's instructions. Keep only the installed entries. Measure guided runs separately. Nothing in this example grants permission to write externally.

> Use the matching installed skill and its task guide. For technical PR reviews and feedback fixes, use pr-review-and-feedback. For PR or issue writing, description checks and author replies, use contribution-writing. Preserve source files unless the user explicitly names an output. For visible PR drafts, follow project UI rules. When none apply, include before and after images once in the body or a comment draft unless the user wants text only. For review queues, earlier batches and CI status, use maintainer-triage. For private workspace setup, checks and templates, use review-workspace. Skip plain translation and unrelated coding.

短句漏触发时，可以显式点名，或只把已安装的部分写入项目指引。以下示例无需反复粘贴给 Agent。

> 技术评审、复审和修复评审意见用 `pr-review-and-feedback`。写 PR、Issue、核对描述或替作者回复用 `contribution-writing`。起草时默认在回复中交稿，只有用户指定输出才编辑文件。起草可视改动的 PR 时，遵循仓库 UI 规范。确认没有相关规范且用户没有要求纯文字时，在正文或评论稿中选一处放同场景前后图。待审列表、上批变化和 CI 状态用 `maintainer-triage`。私人工作区初始化、检查与模板维护用 `review-workspace`。只翻译或进行无关编码时跳过。

If a client repeatedly edits the brief, try this writing-specific instruction in the client's guidance and retest in a disposable copy. The [small pilot](pilot.md) found that it helped preserve the brief but did not guarantee complete delivery.

> For PR and MR drafting, use contribution-writing. Return the draft in the reply. Preserve source files unless the user explicitly designates an output file.
>
> Check existing evidence before rerunning anything. In a checkout, list the actual output directories named by the checks, including ignored files. Keep local attachment paths and the source of prior results in a private note outside the paste-ready text. For visible PR drafts, follow any existing UI rules without adding an extra comment. If there are none, offer matched before and after images once in the body or a comment draft. Respect text-only requests.

中文版本可按需放入客户端指引。只读权限可从工具层阻止改写输入，提示词无法提供同样的保证。

> 起草 PR 或 MR 用 `contribution-writing`。直接在回复里交稿，只有用户明确指定输出文件时才写文件。
>
> 复跑前先核对已有证据。若有本地仓库，直接查看检查脚本指定的输出目录，包括被忽略的文件。把本地附件路径和已有结果来源留在可复制文稿之外，单独交给用户。起草可视改动的 PR 时遵循已有 UI 规范，不额外加评论。确认没有相关规范且用户没限定纯文字时，正文或评论稿选一处放前后图。

## Optional tools and evaluation

| Need · 用途 | Where to start |
| --- | --- |
| GitHub 全量反馈 · read-only collection | [fetch_feedback.py](../skills/pr-review-and-feedback/scripts/fetch_feedback.py) uses Python 3.10+ and authenticated `gh`. Bind `--hostname` and the base repository. Output includes private text. |
| 比较合并顺序（仅仓库） · local merge comparison | From a repository clone, [compare_merges.py](../tools/compare_merges.py) checks both orders against one target in temporary Git storage. [Example and limits](evaluation.md#compare-local-merge-results). |
| 本地快照 · compare two exports | [compare_snapshots.py](../skills/maintainer-triage/scripts/compare_snapshots.py) uses only Python 3.10+. See [input format](../skills/maintainer-triage/references/snapshot.md). |
| 真实短句 · disposable PRs | [Scenario generator](../evals/scenario.py) and [evaluation instructions](evaluation.md). Never give the model the answer key. |
| 验证读取与效果 · opt-in analysis | [Session auditor](../tools/audit_sessions.py), [labelled results](../tools/evaluate.py) and [pilot observations](pilot.md). |
| 版本验收 · compare versions | [Independent checks and paired trials](acceptance.md) with an explicit case plan, blind grades and file checks. |

If versions collide, inspect the exact path the client selected. Back up private local edits before replacing a same-name package. 同名私人包和仓库版本可能同时被发现。只读到了同名 Skill 不能证明用的是新版。
