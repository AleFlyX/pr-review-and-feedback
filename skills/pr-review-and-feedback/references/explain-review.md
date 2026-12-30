# Explain a review in plain language

Answer first. Leave deferred drafts unwritten. [Trace the code](trace-behavior.md) before explaining it. For hypotheticals or excerpts, stay within the supplied facts.

- **Follow one case.** Start with the user's goal and a small input. Explain in plain words where the PR applies the rule and why, who can act first and what persists. Label inferred reasons. Anchor any divergence from expected behavior in code or observation.
- **Revisit the scope.** Replay that case across revisions. Credit what each fix or test covered. If reviews missed a path, explain why and how it changes the verdict. Separate earlier misses from patch or integration regressions. Flag uncertain attribution.
- **Judge the design.** Would a local fix cover the rule? Explain what to keep or change and why. If a viable alternative exists, compare costs and outcomes on success, failure and any failed retry. Who sees the error, retries or can still release the result? Label estimates.

Recommend the smallest sufficient change, if any, and a concrete check for failure and normal use.

Only verified contacts may appear. Ana passes and Bo times out. One fix hid Bo on refresh, another in search. We checked only saved results, missing the live list that shows Bo during retries. Check each contact before showing it live. Waiting for both would delay Ana. Fail Bo's retry and confirm only Ana appears live, in search and after refresh.
