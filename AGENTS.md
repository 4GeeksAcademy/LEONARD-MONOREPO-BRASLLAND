# AGENTS.md

Minimum rules for any agent, and any person, working in this repository. They are the same for everyone, whatever
their experience. This file is the only source: files for a specific tool point here and add nothing.

What the company is and what is being built is in [CONTEXT.md](CONTEXT.md).

## At the start of each session

Read these three, in order. For anything else, use the index in `CONTEXT.md`.

1. [memory-bank/projectbrief.md](memory-bank/projectbrief.md): the business, its problem and its vocabulary
2. [memory-bank/techContext.md](memory-bank/techContext.md): how the code is built and its constraints
3. [memory-bank/progress.md](memory-bank/progress.md): what exists and what comes next

## Before each commit

Follow the steps in this order. If one fails, fix it and start again from step 1.

1. Read `git diff` and remove whatever the ticket did not ask for.
2. If names or values come from a briefing, run the [check-briefing-values](.agents/skills/check-briefing-values/SKILL.md) skill.
3. Lint and check the types of the changed files.
4. Run the tests of every affected project.
5. Update `memory-bank/progress.md`, and `techContext.md` if the way something is built changed.
6. Add the files by name, read `git diff --staged` and commit with a Conventional Commits message.

## Do not modify without confirmation

- `AGENTS.md`, `CLAUDE.md`, `.agents/`
- `BRIEFING.md`, `Context-company.md`, `docs/company/`: company documents
- `incidents-brasaland.csv`: source data
- `docker-compose.yml`, every `Dockerfile`, `cron/`, `infra/`, `.env.example`
- `services/api/sql/`, `data/pipelines/*.sql`: they describe a shared database
- `services/admin-api/`: an unused scaffold

## Where applications go

| Folder | Contains |
|---|---|
| `uis/website` | Public corporate site, home at `/` |
| `uis/backoffice` | Internal application, with its own layout |
| `services/` | APIs and background workers |

Read the `README.md` of the folder first. Never create a second frontend or API tree elsewhere.

## Stack and commands

Python 3.11+ (FastAPI, Prefect) managed with **uv**. TypeScript and JavaScript (Next.js, esbuild) managed with **pnpm**.

| To | Run | From |
|---|---|---|
| Install Python | `uv sync` | root |
| Install a JavaScript project | `pnpm install` | its folder |
| Lint Python | `uv run ruff check <files>` | root |
| Format Python | `uv run ruff format <files>` | root |
| Format JavaScript, JSON or CSS | `pnpm dlx prettier@3.10.3 --write <files>` | root |
| Check types | `pnpm exec tsc --noEmit` | the project folder |
| Test Python | `uv run pytest` | root |
| Test a JavaScript project | `pnpm test` | its folder |

## Red lines

1. MUST NOT put a secret in code, logs, commits, prompts or test data.
2. MUST NOT put a key in frontend code. Everything the browser receives is public, `NEXT_PUBLIC_` included.
3. MUST NOT delete files, rewrite Git history, or change dependencies, infrastructure or these rules without approval.
4. MUST NOT hide a failure: no silenced errors, skipped tests or `--no-verify`.
5. MUST NOT push to `main`. Work reaches it through a reviewed pull request.
6. MUST NOT add COP and USD amounts, or convert one without saying the rate used.
7. MUST NOT use real data of employees, candidates or customers in code, tests, prompts or logs.
8. MUST NOT write to the point-of-sale systems of either country.

## Rules

| Rule | Applies |
|---|---|
| [conventions](.agents/rules/conventions.md) | When writing or formatting code, or touching a dependency |
| [taboos](.agents/rules/taboos.md) | Always |
| [environment](.agents/rules/environment.md) | Always. Lists the moments to stop and ask |
| [delivery](.agents/rules/delivery.md) | Before every commit and pull request |
