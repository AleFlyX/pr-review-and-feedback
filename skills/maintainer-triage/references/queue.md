# Establish the queue

Use the requested host, target repository and branch. Distinguish the upstream repository from a contributor's fork. Match the requested maintainer even when a different account supplies read access. For “me”, use a verified identity or ask if multiple identities fit.

- Keep the user's explicit list intact, including drafts, closed items and inaccessible links. Deduplicate by host, repository, kind and number. Use provider IDs if local numbers are ambiguous.
- For a search, match the requested time field, time zone, scope and filters. Check search caps, pagination, permissions and freshness before calling it complete. Unread notifications cover only a subset. If a page fails, give the useful partial result and say where coverage ended.
- Record why each item qualifies. Separate authors, assignees, direct reviewer requests and team requests. An author on a team does not imply that team was asked to review. A prior review alone does not establish an outstanding request.
- Use the project's actual claim convention. Lack of an assignee is weak evidence when coordination happens elsewhere. Check current ownership before recommending pickup.

For a simple list, give the matching links and roles. Include counts and exclusions where useful. Avoid adding unrelated candidates to reach a requested number.

When asked about prior follow-ups, join matching private notes by source and person. Keep the requested filters. A pending review request may already have a local verdict awaiting delivery. Flag changed revisions for recheck without declaring a fix or updating the notes.

For a cross-project request, check each target repository and maintainer independently. Combine only the read-only results, keeping the host, repository, kind, ID and source for each item. Flag any missing coverage. Never pool trackers, permissions or snapshots across repositories.

Example with Alex assigned to #8, directly requested on #9 and a member of the requested team on #10. For “what's assigned to Alex?” return #8. For “who explicitly asked Alex to review?” check #9's request. Mention #10 separately only if team requests are in scope.
