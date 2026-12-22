# 开源协作判断准则

在处理评审意见、审查或复审 PR、准备提交贡献时使用。入口和六份指南用英文编写，入口包含中英文触发描述，回答跟随用户语言。无需安装其他 skill，也不要求连接 GitHub。

[使用与安装](../README.md) · [触发实验](pilot.md)

## 使用许可

本项目采用[个人非商业使用许可](../LICENSE)，源码可见。名称中的 OSS 指这个技能服务的开源贡献场景。

个人可免费学习、用于非商业项目、私下修改，也可用它无偿参与开源贡献。自己购买通用 AI 工具不影响这些用途。企业或组织内部使用、为雇主或客户工作、转售、收费打包、转载分发和平台上架均须事先获得书面授权，即使免费上架也一样。向原项目提交改进等例外以许可正文为准。欢迎分享原仓库链接，安装时请保留技能目录内的许可文件。

## 怎么使用

把 [技能目录](../skills/oss-contribution-collaboration) 放进客户端识别的技能路径，保留 references 和 agents 目录。已有安装应先核对来源。新会话里可以直接点名。

> $oss-contribution-collaboration 请只读复审这个 PR，逐项核对上次的问题，给出是否可以批准的建议，别发布评论。

> $oss-contribution-collaboration Reviewer 指出的问题是否成立？建议的修法能覆盖相同根因的其他情况吗？

| 任务 | 对应指南 |
| --- | --- |
| 准备贡献与提交前自查 | [Author](../skills/oss-contribution-collaboration/references/author.md) |
| 判断评审意见是否应采纳 | [Feedback](../skills/oss-contribution-collaboration/references/feedback.md) |
| 只读评审、验证疑点和给出结论 | [Review](../skills/oss-contribution-collaboration/references/review.md) |
| 修复后复审，处理变基和失效意见 | [Re-review](../skills/oss-contribution-collaboration/references/re-review.md) |
| 比较基线、区分证据和结论 | [Evidence](../skills/oss-contribution-collaboration/references/evidence.md) |
| 确定范围、查找复用和第三次补丁复盘 | [Scope](../skills/oss-contribution-collaboration/references/scope.md) |

## 如何知道它有没有起作用

1. 先跑离线测试，确认日志解析、脱敏、样例仓库和评分逻辑正常。
2. 用 [18 条评测任务](../evals/cases.json) 在新会话中分别测试自然选择、带项目指引和显式点名。只把任务交给模型，评分标准由评估者保留。可另加禁用组，比较最终判断。
3. 对指定日志运行审计，检查正文和指南是否出现。用独立标注评分，分开看漏读、误读和判断错误。不要把历史会话中所有没读过的轮次都算成漏触发。

```sh
python3 -m unittest discover -s tests -v
python3 tools/audit_sessions.py /path/to/rollout.jsonl --details
python3 tools/evaluate.py .local/runs.json
```

脚本不会常驻运行或上传日志。详细模式输出匿名文件序号、轮次、行号、调用次数和固定类别。模型可能已经在上一轮读过正文，也可能通过脚本不支持的方式加载。即使确认读到正文，也要核验实际结论。

参阅[脚本说明与评分格式](evaluation.md)。只展示名称的客户端可选用[项目级指引](routing.md)。
