# Explain a review in plain language

Use this for a reader trying to understand a change, a missed failure or a design alternative. Answer the specific question first, in their language. A follow-up can be short. If the user defers a review draft, keep the explanation private and leave the draft unwritten.

## Follow one example to the outcome

For an architecture question about available code, [trace the actual paths](trace-behavior.md) before explaining them. Check which component owns the decision and what other consumers can do. For a hypothetical or a supplied excerpt, limit the answer to those facts.

Start with what someone is trying to do and the rule they rely on. Pick a small input that makes the difference visible. Follow that same input through the real entry point, decision, first visible or lasting effect, and any later use that changes the outcome. Put plain words before function names. Anchor the decisive step in code or an observed result.

Show the normal path briefly. At the first divergence, give the expected and actual values and who is affected. A short timeline works for ordering, a table for different consumers of the same data. Include only branches that matter. Check whether an early preview is actionable, a warning actually stops execution, or a retry repeats an earlier write. Follow an unsuccessful retry all the way through. Distinguish what was reproduced, simulated or inferred.

When asked why a small change spans many files or review rounds, identify the shared rule each component has to preserve. Compare the relevant revisions before attributing a cause. Say which issue was fixed, which was missed earlier, and which appeared with a new change or integration, where known. Own a previous miss by naming the unchecked path and the evidence that changes the conclusion. Avoid guessing at the author's intent or ability.

## Evaluate an alternative on the same example

Explain how the current design works and what constraint it serves. Label inferred rationale. Verify the premise of the suggestion in the actual caller. Who receives the error, who can retry, and who can still release the result? Look for an existing mechanism and check its bypasses.

Compare the proposal and the smallest viable alternative against the same success and failure cases. Credit what the idea solves. Show a counterexample if it leaves a gap. Weigh relevant costs such as compatibility, time or repeated side effects. Separate measured costs from predictions.

End with the rule the system must enforce, the smallest change needed here and a check the reader can recognize. Keep broader improvements optional. Explain what evidence would change a conditional recommendation.

## Example

Given a hypothetical importer that exposes each row immediately and reports errors at the end, the reader asks whether sending the error back for a retry would solve it.

> 可以让导入器再试一次。还有个问题，重试也失败时，谁负责拦下那条记录？
>
> 假设导入两位客户，第二位缺了邮箱。第一位照常进入收件人名单。第二位也先进入名单，稍后汇总才显示“失败 1 条”。这时用户可能已经点了发送。
>
> 建议在加入名单前检查邮箱。重试补齐了就加入一次，仍然缺失就只显示失败原因。可以用同一份文件验收，两次都缺邮箱时，从导入开始到刷新后，名单里始终只有第一位。
