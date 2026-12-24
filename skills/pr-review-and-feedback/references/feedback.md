# Evaluate reviewer feedback

Read the thread in context, including the revision it referred to. Group dependent comments and separate the observed problem, proposed remedy and requested scope. Check whether later commits have already changed the situation.

## Make two decisions

1. Trace the scenario against the contract and current head. Reproduce when feasible. If it fails to reproduce, check versions, platform, input and timing before rejecting it. State which condition remains unknown.
2. Test the remedy independently. Why did the existing implementation choose this behavior? Does the proposal change the failing assumption? Check nearby variants, old callers and supported environments. Look for a smaller existing mechanism with the right semantics.

For conflicting remedies, find an input that distinguishes them. A cache might hide a slow query while serving stale results. Check the measured bottleneck and freshness requirement first. For multiple requests, a linked discussion or interrupted work, [track the original sources](review-threads.md) through verification and follow-up.

For example, a report that importing a record overwrites a user label can be correct even if the proposed fallback to a second imported label would also overwrite it. Test a record containing both labels and an existing local edit. Preserve the local edit according to the contract.

## Act on the decision

- Valid diagnosis and suitable fix → implement if requested, verify the original failure and adjacent path, then report evidence.
- Valid diagnosis and flawed fix → acknowledge the impact, show the counterexample, propose a safer behavior and test.
- Existing protection or intended behavior → explain the relevant guard or contract and which inputs it covers.
- Material uncertainty → investigate independently first, ask only for the missing information that changes the decision. Continue independent items.
- Product or architecture choice → distinguish the agreed contract from a proposed change to it. Identify the tradeoff and decision owner where known. A preference alone cannot establish a defect.
- Optional or unrelated request → explain the tradeoff briefly. Avoid expanding scope or promising a follow-up without agreement.

When responding, lead with the technical result. Cite the revision or test that changed your view. Keep diagnostic notes private unless they help reproduce the issue. Correct prior claims plainly. Avoid performative agreement, personal judgments and requests that others redo your own checks.
