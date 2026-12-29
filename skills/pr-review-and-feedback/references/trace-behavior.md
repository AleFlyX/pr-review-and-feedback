# Trace the behavior across code paths

Use the user's question to bound the investigation. Before selecting a design, trace a real input on the existing system. For review, check the relevant revision and compare the behavior that changed. Reuse verified work on the same snapshot.

## What to read

- Identify the promise and where the system enforces it. Read the caller, decision and first place someone can act on the result. If saved, follow it through a later read or edit. Start from the outcome and trace backwards too. An unchanged consumer may reconstruct the value differently.
- Find alternative routes by following registrations, shared fields, writes or events beyond the diff. Pick a case that separates the proposed fix from actual behavior. Follow a failed attempt through recovery to the final effect. Check what the tests assert and which step a mock skips.
- For example, a batch exporter may count rejected rows correctly while a live download has already exposed them. Trace the first downloadable bytes and the final archive with the same rejected row. A summary assertion covers only the count.

## Share the reading

As coordinator, **dispatch a read-only subagent** when a distinct unchecked path could change the decision and delegation is available and permitted. Keep the main path yourself. Split by observable behavior, such as who accepts an event during generation versus who restores a saved result. Add another reader only for a different material uncertainty. Respect the user's limits on scope, agents and cost. Skip duplicate checks and purely hypothetical cases.

Give each reader the requirement, exact snapshot, relevant project guidance, inputs and a boundary to investigate. Prefer fresh context without a proposed verdict. Ask for the actual caller, decisive code locations, observed or inferred outcome, counterevidence, checks and unknowns. No edits to the submission, external actions or further delegation. Use isolated copies for checks that write.

Check the handoff between paths yourself. Match identifiers, timing, defaults and failure signals. Verify decisive findings and resolve disagreements against code or a discriminating test. If access or delegation is limited, do the missing trace locally where possible. Disclose material gaps and who checked what. Research during implementation cannot certify the final patch.

## When to widen or stop

Check available prior findings and the fixes they prompted, even on your first review of an existing discussion. Look for one rule being patched at several callers, a failure moving downstream, or tests repeatedly stopping before the effect. Separate unrelated findings. A new review round alone proves little.

When that pattern appears, revisit the design before proposing another exception. For each material path, distinguish a demonstrated failure, a verified guard and an unchecked claim. Test the most consequential gap. Proactively explain the shared assumption, intended boundary, actual reach and smallest adequate fix using [one example](explain-review.md). Distinguish documented intent from your inference.

Stop once the evidence supports the scoped decision or a specific missing fact prevents it. State what remains unknown. If multiple reasonable contracts change the outcome, give a [decision brief](reporting.md#when-a-person-needs-to-decide).
