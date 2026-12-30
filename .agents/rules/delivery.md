# Delivery and scope

- **Scope:** every commit and pull request
- **Activation:** always, before committing
- **Reason:** a review only works when the change is small, complete and does what its ticket says

## Scope
- A change MUST contain only what its ticket asks. Anything else found on the way MUST be reported, not fixed.
- When the ticket allows two readings with different results, the agent MUST ask. For a minor doubt it MUST write the
  assumption in the pull request.

## Commit
- Work MUST happen on a branch, never on `main`.
- Files MUST be added by name. `git add .` and `git add -A` MUST NOT be used.
- `git diff --staged` MUST be read in full before committing.
- The message MUST follow Conventional Commits and cover one concern.

## Finished means
1. Every acceptance criterion of the ticket was checked one by one.
2. Lint, types and tests of the affected projects pass, and the commands run are written in the pull request.
3. The documents that the change makes outdated are updated.
4. A person has read every line.
