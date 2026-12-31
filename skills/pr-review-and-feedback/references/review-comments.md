# Write comments for an author

Use the established findings. If asked to assess an unverified claim, first [check the change](review.md). Wording-only edits keep the supplied meaning and confidence. Drafting ends before sending.

## Choose a location

Write once per root cause. Prefer the changed line where the author can address it. Mention other affected paths as evidence. Check for existing discussion and reuse it when adding new information. If the anchor moved or several files must change, put the finding in a summary with a verified location. Use revision-specific links to the actual repository and lines when available.

## Make the next step obvious

- Start with the input or action and the observed failure. Explain why it matters and name the behavior or test that would settle it. Distinguish observed results from a code trace or an untested possibility.
- Offer an apply-ready suggestion only when the edit alone completely fixes the issue at the current revision. If a second caller, migration, coordinated test or another step is essential, describe the intended result and a minimal example instead. Leave room for other implementations.
- Label optional improvements and open questions. Keep them out of the blocking rationale. Preserve the project's terminology, severity and discussion language. Use short, collegial prose.

Example for a shared write path

> Retrying a timed-out save creates a second bookmark for the same user and page. Disabling the button covers a double click, but the retry bypasses it. Could we cover two requests for that pair and verify that the stored list still has one entry?

If requested, give the maintainer a separate private explanation in their language with the evidence, baseline, checks and limitations. Keep internal decision notes and private logs out of the author draft. For UI evidence, follow the project's acceptance route and attach only safe, relevant images to an authorized destination.

Before any authorized publication, recheck the current head, target, existing discussion, location, exact draft and action type. A reply, formal review and thread resolution have different effects. Confirm the published result before retrying. In [agreed follow-ups](follow-ups.md), link the delivered request and keep any unsent findings separate.
