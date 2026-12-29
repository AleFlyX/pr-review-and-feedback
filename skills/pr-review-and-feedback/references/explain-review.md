# Explain a review in plain language

Answer the question first. Keep a deferred review draft unwritten. For code, [trace the actual paths](trace-behavior.md) before explaining them. For a hypothetical or excerpt, stay within the supplied facts.

- **Follow one example.** Start with the user's goal and a small input. Show where the normal outcome and actual behavior diverge, who can act on it first and what persists. Pin the decisive step to code or observed evidence. Put plain words before function names.
- **Explain repeated changes.** Compare revisions against the same rule. Separate a fix, an earlier miss and a new failure. Name any path you missed and what changed your view. Avoid guessing at intent.
- **Test the proposal.** Credit what it solves. Compare it with the smallest viable alternative on the same success, failure and failed retry. Who sees the error, who retries and who can still release the result? Compare costs, distinguishing measurements from estimates. Finish with a check the reader can recognize.

Suppose only verified contacts may appear on a shared list. One passes and another times out. A retry might verify the second, but a final warning cannot undo earlier exposure. Check each contact before listing it. If both attempts time out, only the first should ever appear, even after refresh.
