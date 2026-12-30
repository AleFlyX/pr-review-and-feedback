# Scope, reuse and recurring patches

## Split by goal

Ask whether each piece remains independently useful, reviewable and reversible if the other is removed. Prefer one goal unless the user or project calls for a combined delivery, such as a release or coordinated backport. Check each part against that scope. A fix, its regression test, necessary documentation and a small extraction needed to enforce one rule can belong together. A cleanup that could ship even if the fix is rejected usually belongs elsewhere.

## Search by behavior first

Search for equivalent operations, constants, error cases, call sites and tests across the relevant layers. Match semantics including ownership, lifetime, cancellation, side effects, version support and dependency direction.

- Compatible existing implementation in an appropriate layer → reuse it.
- Small compatible extension → check old callers and keep the extension local to the goal.
- Multiple copies → choose a suitable implementation. Avoid unrelated consolidation. Unify only what correctness requires.
- Reuse requires an inverted dependency or wider migration → prefer the smallest safe local approach. Explain any unavoidable duplication and why the alternatives cost more.

Example: a streaming idle timeout restarts after every item. A total request deadline with the same numeric value does not implement that rule.

## Reassess recurring workarounds

When assumptions keep failing, exceptions spread or upkeep grows, answer “为什么这里一直要打补丁？如果今天重新设计，你会怎么做？现在值得改吗？”

Trace the original promise. Do the failures share a cause? Compare local fixes, reuse and redesign for compatibility, testability, rollback and effort. Keep a sound design. Choose the smallest approach that covers supported inputs. Test the failures and an unaffected case.

If the only viable solution changes the promised behavior or scope, explain that decision before extending the work. This checkpoint does not require starting another PR, rewriting history or waiting for permission for ordinary in-scope work.
