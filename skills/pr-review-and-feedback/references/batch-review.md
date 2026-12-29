# Review related or multiple changes

Match the requested depth. A comparison of two alternatives may need only a focused trace. A batch of full reviews needs a verdict for each inspected snapshot. Queue management and platform actions remain with the caller or project workflow.

## Establish coverage

- Preserve an explicit list, including claimed or draft items. Use host, repository, item kind and stable ID, or an unambiguous patch identifier. Deduplicate repeated inputs without losing their aliases.
- For a search, record scope, time field and filters. Check pagination, caps and inaccessible results before claiming completeness. Respect any ownership filter. Author, assignee and requested reviewer are different roles.
- Account for closed, merged, excluded, missing and unreviewed items. State where collection stopped. A missing item in an open list alone does not establish its fate.
- Keep the target, tip, head, merge base and check results per item when available. Never transfer CI, approval or a test result from another item. A list grants no permission to claim, post or merge. Unless the user specifies the split, delegate by [material interaction](trace-behavior.md), never by PR count alone.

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

Compare what each patch originally introduced with what it still adds to today's target, including tests and documentation. With full Git history, check ancestry and inspect both `git diff "$TARGET...$TIP"` and the current trees. The former can include already-landed work and the latter includes target-only edits. With only patches, shallow history or platform comparisons, identify which parent, destination or combined state remains unverified.

## Test the interaction

Trace a discriminating input across the states users can reach. Include unchanged callers and defaults. Use isolated probes or trial merges when feasible. Label each result as run, traced or unknown.

- Two independent candidates on one target might warrant comparing target, A alone, B alone and A+B. If only the combination fails, block that integration. Establish an individual failure on its own snapshot before attributing it to a branch.
- For a stack, check the parent and successive additions. For multiple services, versions or migrations, include relevant partial rollouts, higher-order interactions and rollback limits. Avoid assuming every subset is deployable.
- Explain which order was checked, whether it changes the final outcome and where evidence is missing. A clean merge or passing tests on a single branch cannot establish joint correctness. If neither order is safe, identify the prerequisite or coordination needed.

## Return decisions

Use [Review](review.md) for each full assessment. Group by next action with a stable identifier, evidence and remaining checks per item. Identify which entries were only scanned. Use [Reporting](reporting.md) for a concise table or separate drafts. If one change lands or moves, refresh affected dependencies, competing fixes and integration claims before carrying conclusions forward.
