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

Revisit the design when the same assumption fails repeatedly, exceptions spread or maintenance costs grow. Use the evidence, regardless of how many patches have landed.

1. Identify the original design, the invariant it should enforce and the counterexamples. Do they share a cause?
2. Compare continuing locally, reusing an existing mechanism and changing the abstraction. Consider change size, compatibility, testability and rollback.
3. Choose the smallest design that handles the supported class of inputs. Cover the counterexamples and an unaffected case. Continue a sound approach when new evidence justifies it.

If the only viable solution changes the promised behavior or scope, explain that decision before extending the work. This checkpoint does not require starting another PR, rewriting history or waiting for permission for ordinary in-scope work.
