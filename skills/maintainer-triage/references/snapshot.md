# Compare queue snapshots

Recover the earlier IDs, filters and observation time from the caller's list, earlier report or a trusted local export. Keep yesterday's cohort distinct from today's search results. If only the old IDs survive, give their current status and identify the missing history. Without a baseline, describe the current queue and say that changes are unknown.

1. Check the same repository, target filter, identity, roles, time window and scope. If the search changed, repeat it with comparable filters or limit the comparison to verified shared IDs. For partial reads, [check coverage](queue.md) and retain the last complete baseline.
2. Lead with ownership changes, revisions needing another look, target changes, conflicts, new review decisions and [CI changes](ci-status.md). A target tip can invalidate integration evidence even with an unchanged head. An unknown value becoming known can reflect better access.
3. Recheck any missing item directly. Confirm closure or merge from authoritative state. Reassignment, a different base, filters, permissions or missing pages can all remove an open item from a list. A new match may be an old PR.
4. When a head changes, recheck which revision each build or review covers. If the revision is unknown, report the observed status with that limitation. A recovered build alone cannot settle a review request.
5. Group unchanged items briefly. Limit claims to the fields actually inspected. Save a private snapshot only when tracking was requested, outside version control. Keep secrets, titles, logs and discussion text out of it.

## Optional local comparison

Two JSON files are enough for [compare_snapshots.py](../scripts/compare_snapshots.py). From this installed skill directory run the following with Python 3.10 or newer. The script only reads the supplied files and writes a report to standard output.

```sh
python3 scripts/compare_snapshots.py yesterday.json today.json
```

Example of one complete file with abbreviated revision IDs for illustration

```json
{
  "repository": "code.example/team/project",
  "target": "main",
  "viewer": "reader",
  "maintainer": "lee",
  "scope": "open PRs directly requesting lee",
  "captured_at": "2026-06-02T09:00:00Z",
  "complete": true,
  "items": [
    {
      "kind": "pr", "number": 12, "state": "open",
      "head": "abc", "base": "main", "base_tip": "def",
      "assignees": [], "reviewers": ["lee"], "teams": [],
      "draft": false, "ci": "running", "ci_revision": "abc",
      "review": "requested", "merge": null
    }
  ]
}
```

- Use one host and target repository per file. `target` is the branch filter (use `*` for all), `viewer` the read identity, `maintainer` the subject and `scope` the exact remaining filters. These five values must match. Use timezone-aware ISO timestamps in increasing order. Set `complete` to false if the requested list may be incomplete.
- Each item needs `kind` (`pr` includes MRs, or `issue`), one positive integer `number` or stable string `id` and a `state` string (null if unknown). Keep the identifier format and platform vocabulary consistent. Reserve `merged` for confirmed PR merges. Use full revision IDs.
- Other fields shown and `labels` are optional. Use string lists for roles and labels, a boolean for `draft` and consistent strings for other observations. Null or omitted means unknown. An empty role list means verified empty. Keep the same fields across captures.
- `only_before` and `only_after` describe membership. `changed` compares known values. `became_unknown` and `became_known` describe visibility, even if other fields changed too. `no_observed_change` is limited to inspected fields. Items appear as `pr#12` or `issue:OPS-42`. Inspect the inputs for values. `complete` concerns list coverage only. With incomplete lists, limit conclusions to shared rows.

The helper rejects duplicate IDs and mismatched scope. It cannot verify the caller's coverage, exclusions or identity. With other formats, use the same checks directly.

## Hand off one PR

When a request continues from the queue into review or drafting, carry forward the destination, number, head, target branch and tip, PR state and unverified checks. Compare those facts with the feedback source. If the head stayed put but the target advanced, keep evidence about that head and refresh integration checks. For a status question alone, stop at the queue.

With an existing private GitHub feedback export, you can check one numbered row locally. No other installation or account access is needed.

```sh
python3 scripts/compare_snapshots.py yesterday.json today.json --handoff 12 feedback.json
```

Use the `pullRequest` metadata from a GitHub feedback export such as `fetch_feedback.py`. Include `id`, `number`, canonical HTTPS `url`, `baseRepository.nameWithOwner`, `headRefOid`, `baseRefName`, `baseRefOid` and `state`. Use full hex revisions in both sources. Output includes only the selected PR number, fixed field names and categories.

- Exit 0 means the two inputs agree on host, destination repository, number, state, head, target branch and tip at capture. Numbered queue rows carry no node ID to compare. Check the reported queue `state`. For a merged or closed PR retire obsolete author requests and verify any remaining failure on the target separately.
- Exit 1 lists `mismatch` and `unknown` fields against **today's** row. Refresh affected evidence before using it for the current PR. Only open, merged and closed are recognized. An abbreviated SHA is unknown.
- Exit 2 signals invalid input, conflicting scope or a missing current row. Recheck the item directly. If only yesterday's row is missing, `seen_before` is false and there is no historical comparison.
- `changed` and visibility fields compare the two **queue** rows. `complete` still describes list coverage. `ci_revision` compares the observed check with today's head. For `other`, look up the tested parents and trigger. It may be a valid merge build.

Matching metadata cannot prove freshness, authorship, complete discussions, test coverage or permission to act. Refresh the actual thread before replying. Without an export, make the same comparisons from available sources.
