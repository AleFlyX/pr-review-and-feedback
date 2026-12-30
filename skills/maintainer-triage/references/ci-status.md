# Explain the current checks

Identify the requested run, revision or moving target. For a scheduled, release or branch build, check its trigger, ref, tested revision and applicable gates. For a PR or MR, distinguish source head, simulated merge and queued integration. Verify the current target tip. An older result cannot certify a different revision.

| Observation | What to verify or report |
| --- | --- |
| Failed or cancelled | Link the relevant run and job. Find the first useful error and its effect. Separate an assertion failure from infrastructure or cancellation when logs support that distinction. |
| Skipped, absent or no checks registered | Check draft status, workflow triggers, path filters and failed prerequisites. Name the behavior that remains untested. |
| Pending | Check the job, merge queue, environment or approval rules. Identify a machine wait, a human action or an unknown blocker. Names alone can mislead. |
| Passed | State the tested revision and scope. Report separately any missing required approvals, conflicts or unresolved checks. |
| External or inaccessible | Link the known result, say which evidence is missing and avoid guessing the cause. |

If a workflow summary is too coarse, use the job log and compare a matching target run where useful. Give a minimal sanitized error excerpt. Follow an upstream failure only as far as needed to explain its effect. For example, a lint failure can prevent the backend suite from starting. Report that gap even if every other completed check passed.

Give a point-in-time answer unless tracking was requested. Track until the agreed condition, deadline or a blocker requiring input. If a run is superseded, report its fate for a run-specific request. For a pinned revision, look for a replacement testing that revision. For a PR, refresh its head and target and follow the relevant successor. If tracking cannot continue, report the outstanding condition. Never infer permission to retry, deploy, push or post.
