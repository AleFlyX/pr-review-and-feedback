# Review related or multiple changes

Match the requested depth. A comparison of two alternatives may need only a focused trace. A batch of full reviews needs a verdict for each inspected snapshot. Queue management and platform actions remain with the caller or project workflow.

## Establish coverage

- Preserve an explicit list, including claimed or draft items. Use repository plus PR or MR number, or an unambiguous patch identifier. Deduplicate repeated inputs without losing their aliases.
- For a search, record scope, time field and filters. Check pagination, caps and inaccessible results before claiming completeness. Respect any ownership filter. Author, assignee and requested reviewer are different roles.
- Account for closed, merged, excluded, missing and unreviewed items. State where collection stopped. A missing item in an open list alone does not establish its fate.
- Keep the target, tip, head, merge base and check results per item when available. Never transfer CI, approval or a test result from another item. A list of PRs grants no permission to claim, post, merge or delegate.

## Establish relationships

Shared paths, titles and issues suggest where to look. Verify the behavior or history before recommending an order.

| Relationship | Evidence that warrants it | Next step |
| --- | --- | --- |
| Depends on | B needs a contract or commit supplied by A and missing on B's intended integration target | Review B's own delta and the full stack. Integrate A first or provide the missing prerequisite. |
| Competing fixes | Both address the same failure under equivalent conditions | Compare coverage and tradeoffs on one reproducer. Check for remaining unique value before recommending consolidation. |
| Prefer an order | Each works alone, but one order reduces conflicts, migration cost or repeated work | Give the reason and distinguish convenience from necessity. |
| Joint test | Both affect an invariant across different paths, defaults or versions | Exercise the interaction even if Git merges cleanly. |
| Independent | Inspected contracts and data paths support separate decisions | Proceed in parallel where appropriate. Leave uncertain relationships open. |

For a stacked branch, compare parent to child to locate the child's change. Check ancestry before subtracting commits, especially after a rebase or squash. Compare against the actual destination as well. Attribute an inherited issue to its source and describe how it affects the child.

For interaction risks, compare the target, each change alone and a combined result in isolation when feasible. Record the tested order and inputs. If the combination fails, distinguish an integration issue from a defect reproduced on one head alone. If combination testing is unavailable, describe the joint check and its limits.

## Return decisions

Use [Review](review.md) for each full assessment. Group by next action with a stable identifier, evidence and remaining checks per item. Identify which entries were only scanned. Use [Reporting](reporting.md) for a concise table or separate drafts. If one change lands or moves, refresh affected dependencies, competing fixes and integration claims before carrying conclusions forward.
