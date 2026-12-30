# AGENTS.md

Minimum rules for any agent, and any person, working in this repository. They are the same for everyone, whatever
their experience. This file is the only source: files for a specific tool point here and add nothing.

What the company is and what is being built is in [CONTEXT.md](CONTEXT.md).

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
