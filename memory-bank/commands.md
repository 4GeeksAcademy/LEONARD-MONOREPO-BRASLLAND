# Build, test and execution commands

Source: configuration files in this repository. A command is listed only if it was run and worked.

## Verified from the repository root
| Purpose | Command | Defined in |
|---|---|---|
| Unit tests with coverage | `uv run pytest --cov` | `pyproject.toml` |
| Shared package tests | `npm test` | `package.json` |
| Python lint of the files you changed | `uv run ruff check <files>` | `pyproject.toml` |

Rules in force: [`.agents/rules/conventions.md`](../.agents/rules/conventions.md).

## Pending
| What | Event that forces it |
|---|---|
| Single command that installs everything | A decision to manage the JavaScript projects as one workspace |
| Deployment | The first deployment to the server |
