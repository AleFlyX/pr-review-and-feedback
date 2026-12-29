# Explain a review in plain language

Answer the question first. Keep a deferred review draft unwritten. For code, [trace the actual paths](trace-behavior.md) before explaining them. For a hypothetical or excerpt, stay within the supplied facts.

- **Follow one example.** Start with the user's goal and a small input. Explain where the PR applies the rule and why, labeling inferred rationale. Show where expected and actual results diverge, who can act first and what persists. Anchor that step in code or observation. Use plain words before function names.
- **Explain repeated changes.** Compare the same case across revisions. Distinguish fixes, earlier misses and regressions introduced by a patch or integration. Name any path you missed and what changed your view. Say when attribution is uncertain.
- **Test a proposal.** Credit what it solves. Compare it with the smallest viable alternative on the same success, failure and failed retry. Who sees the error, who retries and who can still release the result? Compare costs, labeling estimates.

Give the smallest change needed, if any, and a concrete check covering both the failure and normal use.

Suppose only verified contacts may appear on a shared list. Ana passes and Bo's check times out. Filtering saved rows fixed the list after refresh. We missed the live view, which shows Bo during retries in both versions. Retrying might verify Bo, but a warning cannot undo exposure. Verify each contact before listing it. If Bo's retry fails, only Ana should ever appear, even after refresh.
