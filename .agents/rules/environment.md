# Environment and access

- **Scope:** the whole repository, its history and every external service
- **Activation:** always
- **Reason:** these mistakes cannot be undone with another commit

## Secrets
- Secrets MUST live in `.env`, which Git ignores. `.env.example` MUST list every variable, never with a real value. Optional ones stay commented out, so a plain copy works.
- Secrets MUST NOT appear in code, logs, commits, prompts, screenshots or test data.
- Keys MUST NOT reach the browser. A variable starting with `NEXT_PUBLIC_` is public.
- If a secret reaches a commit, the agent MUST stop and say so. The key MUST be revoked and replaced: deleting the
  file leaves it in the history.

## External APIs
- The call MUST go through a service in `services/`, never from the browser when it needs a key.
- The URL and key MUST come from environment variables, and the call MUST have a timeout.
- The version used MUST be checked in the official documentation that day.
- Tests MUST NOT call the real API.

## Stop and ask
1. When the agent is about to delete a file or folder, including `git clean`, the agent shall stop and request approval before executing it.
2. When the agent is about to rewrite Git history or force a push, the agent shall stop and request approval before executing it.
3. When the agent is about to add, remove or update a dependency, the agent shall stop and request approval, giving the exact version, official source and reason.
4. When the agent is about to change an environment file, a Dockerfile, `docker-compose.yml`, `cron/` or `infra/`, the agent shall stop and request approval before saving it.
5. When the agent is about to change `AGENTS.md` or a file in `.agents/`, the agent shall stop and request approval before saving it.
6. When the agent is about to change the structure or data of a shared database, the agent shall stop, show the exact statement and request approval.
7. When the agent is about to send anything to an external service that keeps it, the agent shall stop and request approval, showing what will be sent.

An approval covers the action described and nothing else. `git push --force` on a branch someone else uses MUST NOT be
executed even with approval: `--force-with-lease` MUST be used.
