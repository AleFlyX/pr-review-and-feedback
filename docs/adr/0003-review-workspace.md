# ADR 0003 · 由用户选择是否建立私人评审工作区

2026-12-31 · 试行 · [当前决策](../decisions.md) · [工作区归属见 ADR 0004](0004-workspace-scope.md)

**背景**　多轮评审会留下草稿、实际发布的意见、复现证据和关联 Issue。单份行动清单适合回答谁接手。跨工作树复审还需要找到上次版本和未通过的原例。旧建议的 `git rev-parse --git-path PR-FOLLOWUPS.md` 在关联工作树里指向该工作树专属的元数据，回收工作树可能丢失记录。

**选择**　[Agent Skills](https://agentskills.io/specification) 在激活时加载指令。安装说明提供 startup 入口，首次适用的完整评审可主动询问，跳过不写。已有约定优先。用户明确选择后，长期维护用专用的私人上级目录，轻量版用 Git 公共目录。两者跨工作树复用。只要清单就不增加资料目录。仅初始化不授权后续自动写入。

**记录**　参考 [Kenn Forge](https://forge.kenn.io/docs/workflows/worklists/) 对比历史快照的办法和 [PR Cockpit](https://github.com/taovc/pr-cockpit/blob/main/core/db/schema.ts) 分开保存逐条复查与评审立场的做法。行动清单只管下一步。长记录按来源编号关联，区分作者动作、评审判断、发布回执与实测结果。关闭后保留原路径和目标分支待验项。

**决策记录**　[存放规则](../../skills/pr-review-and-feedback/references/records.md)将当前有效的规则集中在活文档中。单个 PR 的探索留在设计说明。跨 PR 且值得保留理由的决定才写轻量 ADR。提议与正式采纳分别记录，撤换时保留原始依据，并关联替代记录。

**代价与复议**　[辅助脚本](../../skills/pr-review-and-feedback/scripts/workspace.py)支持接入、离线检查和按预览升级。模板目录以原文和摘要记录官方基线。无法确认来源的修改按本地定制保护。它无法发现任意外部清单，身份和私有性仍要核实。轻量版在克隆删除后会丢失，多人共享、跨克隆或长期备份时优先使用用户指定的私有位置。若首次提示经常干扰评审，改为仅显式启动。若同一问题的多份记录经常不同步，先减少重复字段，再评估索引工具。
