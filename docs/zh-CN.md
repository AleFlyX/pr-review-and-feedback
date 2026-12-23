# PR 评审与反馈

[English](../README.md) · [Skill 入口](../skills/pr-review-and-feedback/SKILL.md) · [CC BY-NC 4.0](../LICENSE)

这个 Skill 帮助编程助手逐个或批量审查 PR、判断评审意见是否成立，并复审修复。可用于 Claude Code、Codex、DeepSeek Harness（DSH），也可以把 Markdown 指南交给其他能读取文本的助手。

**Reviewer 指出了真正的 bug，他建议的修法也可能有同样的问题。** 这个 Skill 要求助手分别验证问题和方案，用具体输入说明影响，再判断是否需要阻塞合并。

## 快速开始

在项目目录中运行 [skills CLI](https://github.com/vercel-labs/skills)，选择你的客户端。

```sh
npx skills add AleFlyX/pr-review-and-feedback
```

也可以把[整个技能目录](../skills/pr-review-and-feedback)复制到下列任一项目路径，保留 `SKILL.md`、整个 `references/` 目录和许可文件。安装后打开新会话。

| 客户端 | 项目内的安装目录 | 显式调用 |
| --- | --- | --- |
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills/pr-review-and-feedback/` | `/pr-review-and-feedback` |
| [Codex](https://developers.openai.com/codex/skills/) | `.agents/skills/pr-review-and-feedback/` | `$pr-review-and-feedback` |
| [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/subsystems/skills.zh.md) | `.agents/skills/pr-review-and-feedback/` 或 `.dsh/skills/pr-review-and-feedback/` | 支持技能菜单时使用 `/pr-review-and-feedback` |

Claude Code 和 Codex 用户可以在安装命令末尾分别加上 `-a claude-code` 或 `-a codex`。DSH 可以和 Codex 共用项目目录。安装器没有列出你的客户端时，使用手动复制方式。

**没有技能菜单也能用。** 把 [SKILL.md](../skills/pr-review-and-feedback/SKILL.md)、[相关指南](../skills/pr-review-and-feedback/references)、原始需求和补丁一起交给助手，要求按文档评审。文件读取、自动发现和子 Agent 委派能力取决于客户端。OpenAI 界面元数据可选。另见[项目级指引](routing.md)。

## 日常怎么说

可以使用自然语言，也可以在下列请求前加上对应客户端的调用命令。

**审查 PR**

> 帮我 review 这个 PR。对照目标分支说明每个阻塞问题的触发条件和行为变化，只读，不发布评论。

即使 PR 是你自己写的，助手也会按评审者视角检查。作者推送了更新，就进入[复审](../skills/pr-review-and-feedback/references/re-review.md)。问“这条建议该不该采纳”，就切换到[处理评审意见](../skills/pr-review-and-feedback/references/feedback.md)。

**比较多个相关 PR**

> 帮我批量 review 这四个 PR。对照最新目标分支，看哪些改动还有价值、哪些互相依赖。验证有风险的组合，建议合并顺序。只读，不认领、不评论、不合并。

[批量评审](../skills/pr-review-and-feedback/references/batch-review.md)会单独记录每个 PR 审过的版本。[评审报告](../skills/pr-review-and-feedback/references/reporting.md)分开说明代码是否正确、上游还缺什么、哪些选择需要维护者决定，以及实际合并条件。例如，技术上通过的 PR 可能还缺负责人批准。

**实现后派子 Agent 独立评审**

> 落地这个 PR，补上回归测试。然后派一个全新上下文的子 Agent 独立 review，包含尚未提交的改动和新增文件。你先验证它的发现再修复，不要发布。

[独立评审者](../skills/pr-review-and-feedback/references/independent-review.md)拿到原始需求和实际改动，自己读取 Skill 和相关指南，不预先接收作者对方案的评价。它只读检查并返回证据。无法委派时，助手会明确标注为自查。你也可以把同样的材料交给新会话独立评审。

## 测试全绿，为什么还要要求修改？

[示例 PR](../evals/fixtures/first.patch) 要求只收录有效订阅，同一邮箱只出现一次，并按第一次有效订阅的顺序排列。

| 输入顺序 | 预期结果 | PR 实际结果 |
| --- | --- | --- |
| A 未生效 → B 生效 → A 生效 | B、A | B |

**建议要求修改。** 循环把未生效的 A 也记进了 `seen`，等 A 真正生效时又把它当成重复项跳过。应当只在收录有效邮箱时更新 `seen`，并把上面的序列加进回归测试。

[第二版](../evals/fixtures/second.patch) 修好了循环。复审发现，新增测试只构造输入，没有调用函数，拿旧实现跑仍然通过。[第三版](../evals/fixtures/third.patch) 补上断言后，测试才真正能识别旧缺陷。

## 各自通过的两个分支，合起来会怎样？

在[四分支示例](evaluation.md#review-four-branches-together)里，一个分支改用迭代器按需读取订阅，另一个先统计总行数再收集有效邮箱。两边测试各自通过，Git 合并也没有冲突。组合后，统计行数时已耗尽迭代器，最终邮箱列表为空。

| 分支 | 评审结果 |
| --- | --- |
| `topic` | 上游已有相同修复，新增的回归测试仍值得保留。 |
| `stream` 和 `counts` | 合入两者前，需要在一次遍历中保留计数和有效邮箱。只换合并顺序仍会失败。 |
| `badge` | 依赖 `counts` 提供的 `received` 字段。单独审查子分支新增的代码，再检查完整组合。 |

## 还可以这样问

| 场景 | 示例 |
| --- | --- |
| 引入依赖的新参数 | 帮我查一下[工程风险](../skills/pr-review-and-feedback/references/code-quality.md)。最低支持版本接受这个参数吗？ |
| 处理评审意见 | Reviewer 建议把 `title` 换成 `display_title`，两个字段都来自导入数据。换完能保护本地编辑吗？ |
| 修复后复审 | 在最新提交上重试上次的失败场景。新增测试能在旧实现上失败吗？ |
| 发现历史问题 | 这次 PR 加重了问题、承诺修复却遗漏了它，还是完全没改变原有行为？ |
| 提交前自查 | 同一段代码已打第三次补丁。这三种情况应该遵守哪条共同规则？ |

可提供本地改动、助手有权访问的 PR 或补丁。只要求评审时保持只读。代码是否值得批准、CI 是否通过和是否满足合并条件分别判断。

## 复现与评测

在本仓库的本地副本中运行以下命令，生成含三个版本的临时 Git 仓库。

```sh
cd "$(sh evals/fixture.sh third)"
git diff main...first
git diff first..second
git diff second..third
```

示例仓库需要 Git 和 POSIX shell。使用 Skill 本身不需要 Python。要运行离线测试，请回到原仓库，在 Python 3.10 或以上版本执行 `python3 -m unittest discover -s tests -v`。

[39 条评测任务](../evals/cases.json) 包括应该触发和应该跳过的请求。在原仓库根目录运行 `sh evals/fixture.sh batch` 可生成四分支示例。[评测指南](evaluation.md) 分开检查技能选择、参考指南读取和回答质量。会话分析工具仅在主动运行时读取指定的本地日志。另见[小样本试验记录](pilot.md)。

## 许可

PR Review and Feedback © 2026 AleFlyX · [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/deed.zh-hans)。可出于非商业目的分享和改编。分享时应适当署名、提供许可协议链接并标明所做的修改。详见[许可全文](../LICENSE)。
