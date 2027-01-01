# PR 评审与反馈

[English](../README.md) · [按任务找指南](routing.md) · [截图示例](ui-evidence.md) · [评测记录](pilot.md) · [设计决策](decisions.md) · [Skill 设计实践](skill-design.md) · [变更与复测](changes.md) · [CC BY-NC 4.0](../LICENSE)

给 Agent 一个 PR 链接、分支或补丁，再像平时一样说一句话。四个 Skill 都能单独使用，按你常做的事情选装即可。

| 你想做什么 | 建议安装 | 你会得到什么 |
| --- | --- | --- |
| “这个 PR 看下”“他改完了，再看看”“Review 意见修一下” | [pr-review-and-feedback](../skills/pr-review-and-feedback/SKILL.md) | 核对变更、判断反馈是否成立，追踪每条意见的处理结果 |
| “帮我写个 PR”“这个怎么回”“补下截图” | [contribution-writing](../skills/contribution-writing/SKILL.md) | 按实际改动、项目模板和验收流程准备正文、Issue、回复与图片 |
| “昨天那批呢”“今天先看哪个”“CI 怎么卡了” | [maintainer-triage](../skills/maintainer-triage/SKILL.md) | 说明队列变化、需要谁行动、哪些检查还没跑 |
| “初始化评审工作区”“检查记录”“升级模板” | [review-workspace](../skills/review-workspace/SKILL.md) | 预览私人工作区、管理模板和详细档案 |

**Reviewer 可能找对了问题，但给错了解法。** 例如，禁用按钮可以防止重复点击，却挡不住网络重试。评审 Skill 会分别检验问题和建议方案。

## 快速开始

在需要使用 Skill 的项目里，通过 [skills CLI](https://github.com/vercel-labs/skills) 选择包和客户端。把下面的包名改为你需要的那个，或省略 `--skill` 交互选择。

```sh
npx skills add AleFlyX/pr-review-and-feedback --skill pr-review-and-feedback
```

也可以将命令中的 `AleFlyX/pr-review-and-feedback` 替换为本地克隆目录的路径。在克隆目录内执行 `npx skills add ./ --list` 可以查看所有包。已有同名私人版本时，先核对来源、安装位置和差异，避免覆盖。

想手动安装，直接将 [skills](../skills) 中选中的整个文件夹复制到下列项目目录，保留其中的指南、脚本和许可。新开会话即可。无需先浏览仓库里的每份文档。

| 客户端 | 项目内放置各技能文件夹的目录 | 显式调用示例 |
| --- | --- | --- |
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills/` | `/pr-review-and-feedback 帮我 review` |
| [Codex](https://developers.openai.com/codex/skills/) | `.agents/skills/` | `$contribution-writing 帮我写个 PR` |
| [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/subsystems/skills.zh.md) | `.agents/skills/` 或 `.dsh/skills/` | 支持技能菜单时用 `/maintainer-triage` |

安装器可用 `-a claude-code` 或 `-a codex` 指定客户端。没有技能菜单时，可以直接把对应的 `SKILL.md` 给助手，让它按任务读取关联指南。自动发现和工具权限由客户端决定。如果短句偶尔选错包，参考[路由与项目指引](routing.md)。

### 可选的私人评审工作区

[一个工作区只维护一个目标仓库](adr/0004-workspace-scope.md)。分支、关联工作树和向该仓库提交的 Fork PR 共用记录。其他目标独立存放、独立授权。跨项目查询只读汇总。

只做评审、找回上次结论或沿用已有清单，单装评审包即可。初始化、检查、升级和详细归档由 `review-workspace` 提供。在本版检出目录运行 `npx skills add ./ --skill review-workspace` 安装。旧版用户沿用原有资料和路径，保存的工作区命令改用新包名，无需重新初始化。

安装后，在私人克隆中输入 `$review-workspace startup` 预览[工作区方案](../skills/review-workspace/references/workspace.md)。首次交互式完整评审也会在适用时提示。已有约定直接沿用。也可以指定私人位置，这次跳过不写文件，或仅保存本克隆不再提示的偏好。

- **完整维护工作区**适合长期维护。脚本要求专用的私人上级目录中只有主克隆。它创建限定范围的 AGENTS.md、行动清单、`maintenance/`、`worktrees/`、`.cache/` 和 `.dtmp/`。已有资料时按原约定接入。详见[存放规则](../skills/review-workspace/references/records.md)。
- **轻量评审工作区**适合偶尔评审。Git 公共目录只保存行动清单与 PR、Issue 资料，删除克隆会一起丢失。

`maintenance/decisions/README.md` 是活文档，按问题原位更新当前规则、适用范围、决策依据和复议条件。跨组件、代价高或反复争议的决定，才在 `adr/` 留一份[轻量 ADR](../skills/review-workspace/assets/templates/adr.md)。方案获批前保留现行规则。取代旧决定时新建一条，两份记录互链，保留当时的理由。只在单个 PR 内比较方案时写在它的 `design.md` 即可。

需要持续维护时可以说“以后每次评审都在这个工作区更新跟进记录”。

### 日常维护

- `$review-workspace startup` 可接入已有根清单。确认后只补缺失结构。完整版复制[八个模板及选择指南](../skills/review-workspace/assets/templates/README.md)，轻量版按需使用内置模板。新建记录优先使用项目定制。
- `$review-workspace check` 离线只读检查目录、重复项、模板和本地链接。疑似重复交由人判断。
- `$review-workspace upgrade` 先展示差异，再按确认范围补缺和更新未定制模板。可以点名模板，例如只升级 pr.md。保留私人定制、来源不明的文件、活文档和历史记录。

## 日常怎么说

- **“帮我 review 这几个 PR。”** 默认只读，即使是自己的 PR 也从外部评审者角度检查。批量评审会主动判断重复修复、依赖和组合回归。需要决定怎么合时再给顺序。
- **“他改了，再看下。”** 优先核对原问题，分清这轮引入和上轮漏检。提高阻断等级需要新证据。不同轮次的问题暴露了更大的影响面时，完整复审会主动讲清设计和漏查原因。只问一项就聚焦这一项。
- **“上次要求修改的 PR，哪些又轮到我了？”** [评审后续清单](../skills/pr-review-and-feedback/references/follow-ups.md)按下一步区分等我处理、等别人处理、等待验证、独立跟进和待我决策。约定使用私有 `PR-FOLLOWUPS.md` 后，复审时沿用原验收条件和证据，合并后仍能查到独立事项。只问进度时不改文件。
- **“这个 PR 到底怎么走，为什么改了几轮还漏？”** 选方案前先[查清业务链路](../skills/pr-review-and-feedback/references/trace-behavior.md)。另一条未核实的路径可能改变结论时，环境允许就主动派只读子 Agent 核对。遇到严重风险或需要人拍板的取舍，主动说明设计边界、作者回复、代码实际变化和待决定事项。
- **“把这些 Review 意见修一下。”** 把同一原因的反馈合并处理，保留每个出处和不同建议，按请求修复并验证。代码已改、已推送、已回复、已关闭分别确认。
- **“落地这个 PR，然后派一个子 Agent 独立评审。”** [独立评审者](../skills/pr-review-and-feedback/references/independent-review.md) 应拿到需求、适用规范、版本和实际改动，避免预设结论。实现者自己再看才叫自查。你写的补丁交给另一个 Agent，它可以直接做外部评审。
- **“帮我写个 PR。”** 界面改动按仓库的 UI 验收或截图规范处理。确认没有相关规定且用户未限定纯文字时，主动准备[同场景前后图](ui-evidence.md)，正文或评论稿任选一处。写草稿时不会自动上传或发布。

需要全量反馈时，可指定主机和目标仓库，使用[只读 GitHub 采集器](../skills/pr-review-and-feedback/references/review-threads.md)。要区分队列变化和看不到某个字段，可以使用[本地快照比较器](../skills/maintainer-triage/references/snapshot.md)。两个辅助脚本都可选，也可以直接给助手提供导出数据或补丁。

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

## 复现与评测

在本仓库根目录执行以下命令，会得到一个没有远端的临时 Git 仓库。示例不会自动安装技能。用 Agent 打开输出的目录，确认能访问评审包，直接说“PR.md 这个 PR review 下”。

```sh
python3 evals/scenario.py review
```

将 `review` 换成 `again`、`fix`、`batch`、`ui-comment`、`ui-report` 或 `queue` 可以试其他情境。要保留原先的三版本演示，执行 `sh evals/fixture.sh third`。

使用 Markdown 说明本身无需 Python。运行离线测试需要 Python 3.10 或以上、Git 和 POSIX shell，执行 `sh tools/check_skills.sh` 即可。[版本验收流程](acceptance.md) 介绍如何固定题目，分别跑无技能、旧版和候选版，盲评交付结果并检查误写文件。[评测指南](evaluation.md) 和[场景库](../evals/cases.json) 分开验证技能选择、指南读取和回答质量。仅在主动运行时读取你指定的本地日志。另见[小样本试验记录](pilot.md)。

## 许可

PR Review and Feedback © 2026 AleFlyX · [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/deed.zh-hans)。可出于非商业目的分享和改编。分享时应适当署名、提供许可协议链接并标明所做的修改。详见[许可全文](../LICENSE)。
