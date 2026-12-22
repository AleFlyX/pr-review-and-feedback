# Evidence and attribution

Use plain language in the report. These labels are for organizing evidence. They are not a severity score.

| Evidence | What it supports |
| --- | --- |
| E1 · observed | Actual behavior in the tested environment. Give the inputs and observable result. |
| E2 · isolated | A controlled test, stub, mock or forced interleaving. Name the substituted parts and what remains untested. |
| E3 · demonstrated statically | A reachable code path and contract establish a consequence. Cite the relevant lines and say it was not run. |
| E4 · suspected | A material assumption is still open. State the missing condition and how to check it. |
| E5 · refuted for this case | A specific guard, counterexample or contract rules out the claimed result under stated conditions. |

A deterministic static contradiction can justify blocking. A passing run may miss a race. Failure to reproduce alone is inconclusive. Judge impact, attribution and strength of evidence independently. Do not invent confidence percentages.

## Compare the same scenario

For attribution compare the merge base and head with equivalent inputs, dependencies and configuration. Check the latest target separately when integration matters. For a newly added feature without a baseline, use the promised contract. If the baseline is unavailable, avoid claiming a regression without other decisive evidence.

| Before | After | Interpretation |
| --- | --- | --- |
| Correct | Broken | New regression |
| Broken | Correct | Fixed for the tested case |
| Broken | Equally broken | Missed promise if this was in scope, otherwise pre-existing debt |
| Broken | Wider impact | Attribute the additional harm to the change |

Try the strongest alternative explanation before reporting. Check upstream validation, supported platforms, fallback behavior, cleanup and tests. State exactly what a third-party log establishes and what you independently verified.

## Example

Two requests both return success. Force the second write after the first registration and before final publication. Inspect the final persisted records for both operations. If a stub replaced background indexing, report the write outcome under that controlled schedule. Do not claim production frequency or indexing correctness. A test asserting only response codes would miss lost data.
