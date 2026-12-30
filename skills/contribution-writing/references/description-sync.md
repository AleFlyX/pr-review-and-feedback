# Check a PR description against the current change

Compare the latest saved text with the actual contribution. Check the title, behavior, tests, migration advice, issue links, checkboxes and [visual evidence](verification-evidence.md). A rebase can invalidate revision links. Preserve intentionally historical comparisons and update only claims made stale by the new behavior.

- **Accurate.** Report that it still fits. Stop without cosmetic churn.
- **Out of date.** Identify the exact mismatch. Provide the smallest correction in the author's voice. Remove obsolete implementation claims. Preserve unrelated edits, legal text, tracking links, template instructions and owner sign-offs.
- **Unverifiable.** State the missing evidence. Keep proposed tests distinct from completed ones.

## Protect concurrent edits

When an update is authorized, retain the text and revision you based it on. Immediately before applying it, read the current body, title and head. If code moved, revisit the affected claims. If a human edited a different paragraph, apply your change to the **latest** body. For overlapping edits, re-evaluate the paragraph using both versions and retain unresolved text for review. Prefer conditional updates when supported. A preflight read alone cannot eliminate every race.

If the target already contains the correction, stop. Otherwise verify the result, including rendered media and preserved manual edits. For an uncertain write, reconcile the live result before retrying. A content update does not authorize changing labels, assignees or PR state.
