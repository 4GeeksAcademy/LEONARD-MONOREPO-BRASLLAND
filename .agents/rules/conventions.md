# Conventions and style

- **Scope:** `**/*.py`, `**/*.{ts,tsx,js,mjs,css,json}`, dependency files
- **Activation:** by file pattern
- **Reason:** a reviewer must see the change, not differences of style between people and agents

## Package managers
Python MUST use **uv** and JavaScript or TypeScript MUST use **pnpm**. `pip install`, `npm install`, `npx` and
`yarn` MUST NOT be used: they leave the dependency unrecorded or create a second lockfile.

| To | Python, at the root | JavaScript, in the project folder |
|---|---|---|
| Install | `uv sync` | `pnpm install` |
| Add | `uv add "<name>==<version>"` | `pnpm add --save-exact <name>@<version>` |
| Add for development | `uv add --dev "<name>==<version>"` | `pnpm add --save-dev --save-exact <name>@<version>` |
| Remove | `uv remove <name>` | `pnpm remove <name>` |
| Check the lockfile | `uv lock --check` | `pnpm install --frozen-lockfile` |

- Every add or remove MUST have approval first ([environment](environment.md)) and MUST follow
  [the stack policy](../../memory-bank/stack.md).
- `uv.lock` and `pnpm-lock.yaml` MUST be committed with the change that caused them.
- A lockfile MUST NOT be edited by hand. On a merge conflict, regenerate it with `uv lock` or `pnpm install`.
- Projects that still have `package-lock.json` have not been migrated. Before changing their dependencies, propose the
  migration (`pnpm import`, remove `package-lock.json`, update the Dockerfile) as its own commit.

## Naming
| Piece | Style | Checked by |
|---|---|---|
| Python functions, variables, modules | `snake_case` | `uv run ruff check` (N) |
| Python classes | `PascalCase` | `uv run ruff check` (N) |
| TypeScript functions, variables | `camelCase` | Review |
| React components, types | `PascalCase` | Review |

Names and values defined in a company briefing MUST be copied exactly, including letter case.

## Formatting and linting
| What | Command | Configuration |
|---|---|---|
| Python style and errors | `uv run ruff check <files>` | `pyproject.toml` |
| Python format | `uv run ruff format --check <files>` | `pyproject.toml` |
| JavaScript, TypeScript, CSS and JSON format | `pnpm dlx prettier@3.10.3 --check <files>` | `.prettierrc.json` |
| Tracker lint | `pnpm lint` in `uis/talent-pipeline-tracker` | `eslint.config.mjs` |
| Types | `pnpm exec tsc --noEmit` in the project | `tsconfig.json` |
| Indentation, encoding, final newline | The editor | `.editorconfig` |

- Commands MUST run on the files of the change, not on the whole repository.
- Reformatting existing lines MUST go in its own commit, or not happen.

## Where things go
A new file MUST go in the folder [architecture](../../memory-bank/architecture.md) gives it. Code used by two projects
MUST live in `packages/`. A new app or service MUST include a `README.md`.
