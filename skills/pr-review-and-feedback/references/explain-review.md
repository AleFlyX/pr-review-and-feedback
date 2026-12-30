# Explain a review in plain language

Answer first. Leave deferred drafts unwritten. [Trace the code](trace-behavior.md) before explaining it. For hypotheticals or excerpts, stay within the supplied facts.

For a design walkthrough, answer “带着完整的业务场景，用大白话讲讲这个 PR。以前怎么用，现在发生了什么，为什么要这样改？” Follow one person from their goal to what they see, can act on and find later. Explain how the design produces that outcome. Anchor surprises in evidence and label inferred reasons.

Replay that case across revisions. What changed? What did tests cover or miss? Attribute reviews only with evidence. Connect only related gaps. Separate new regressions and flag uncertain causes.

Say what to keep or change and why when judging a design. Compare real options on the same case, including costs, who can still act after failure or a failed retry, and who can release the result. Label estimates. Give the smallest sufficient remedy, if any, and a check for failure and normal use.

Only verified contacts may appear. Ana passes and Bo times out. One fix hid Bo on refresh, another in search. Earlier checks covered saved results but missed the live list showing Bo during retries. Check each contact before showing it live. Waiting for both would delay Ana. Fail Bo's retry and confirm only Ana appears live, in search and after refresh.
