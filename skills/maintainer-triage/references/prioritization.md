# Choose what needs attention

Use the caller's priorities and project rules first. Preserve existing ownership. If constructing a list, [check the queue](queue.md) before ranking it. Recheck the leading candidates against current data when available.

- **Act next.** Identify concrete work that can proceed, such as a current review request or a revision responding to an earlier blocker. Weigh supported impact, deadlines, people waiting and what can be verified now.
- **Coordinate.** Say who can unblock a product decision, unclear ownership, a prerequisite or a required approval. If two items may overlap, point to the shared behavior. Verify the original failure and any unique coverage before suggesting that one supersedes another.
- **Wait or revisit.** Give the event that changes the decision, such as a new build on the current head or an author's reply. Keep incomplete evidence visible.

Give one reason and a specific next action per shortlisted item. State which candidates were actually inspected. Apply any specified score, service deadline or ordering rule. Otherwise avoid inventing a score or ranking solely by age, file count or CI color. If the user asks which patch is correct, whether the changes interact or which should merge first, the next task is technical assessment.

Example for a short answer

> Start with #24. The author has pushed a revision for yesterday's import failure, and two contributors are waiting on it. Recheck the original input. #31 needs the API owner's decision on compatibility. Revisit #40 when its build finishes.
