# Check engineering risks

Select the rows that match changed behavior. For each, name the invariant, follow a real caller and look for a counterexample. A checklist item alone cannot justify a blocker. Use the same tests when preparing a contribution.

| If the change touches… | Trace or test |
| --- | --- |
| Shared rules and boundaries | Find who owns the decision. Can two guards or copies diverge on a supported input? Check the direction of dependencies and whether a helper has the same lifetime and side effects. |
| Queries and initialization | Observe a fresh or read-only workspace. Does listing, previewing or validating create files, mutate defaults or trigger network writes? Check whether initialization is part of the contract. |
| Errors, skips and retries | Follow an exception or skipped record through the response, stored state and retry. Can the caller distinguish absence from failure? Check intentional best-effort handling before claiming loss. |
| Locks, tasks and cleanup | Trace all writers, including other processes where supported. Check lock lifetime, cancellation, retries, blocking calls and cleanup after partial failure. Verify the effective guard even if the comment claims protection. |
| Persistence and migrations | Round-trip an existing record with unknown or malformed fields. Check that a read fallback cannot silently replace valid data on the next write. Verify recovery and backward compatibility. |
| Interfaces and defaults | Exercise an old caller and missing, empty and explicit values. Follow serialized fields through producers and consumers. Keep display translations separate from stable protocol values. |
| External APIs and platforms | Check the declared support range, runtime semantics and relevant platforms. Consider path, encoding and filesystem behavior with representative inputs. See the version check below. |
| Inputs and resource use | Trace accepted inputs to their effects. Check authorization at the operation, handling of user data and secrets, and costs at realistic sizes. State the actual operating assumptions. |
| Scope and reuse | Check the target for equivalent behavior. Identify unrelated formatting, parallel abstractions or duplicated fixes. Use [Scope](scope.md) if reuse changes dependencies or semantics. |

## Check a dependency at its supported minimum

1. Find the compatibility promise for this entry point in manifests, constraints and support policy. Distinguish a library's supported range from an application's locked deployment. Check platform markers and optional features.
2. Verify the exact symbol, keyword or behavior in that version using available source, release records or an isolated minimal test. For a new pin, check availability for the supported runtime. A passing run on a newer installation proves only that environment.
3. Look for adapters, feature detection and fallbacks. Show the affected version and reachable call before reporting breakage. If version evidence is missing, name the check that would decide it.

## Turn a concern into a test

For a save that returns success after skipping an invalid row, compare the promised atomicity with the persisted rows and the caller's error signal. A documented partial import with an accurate rejection count may be correct. A silent replacement of previously valid rows needs a specific reproduction. For concurrent updates, control the interleaving and inspect the final contents even if both calls returned success.

Report an actionable failure once per cause. Keep harmless duplication, intentional behavior and unverified suspicions out of blocking findings.
