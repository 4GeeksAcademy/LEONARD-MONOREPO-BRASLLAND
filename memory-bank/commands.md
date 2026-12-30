# Build, test and execution commands

Source: configuration files in this repository. A command is listed only if it was run and worked.

## Verified from the repository root
| Purpose | Command | Defined in |
|---|---|---|
| Unit tests with coverage | `uv run pytest --cov` | `pyproject.toml` |
| Shared package tests | `npm test` | `package.json` |

## Pending
| What | Event that forces it |
|---|---|
| Single command that installs everything | A decision to manage the JavaScript projects as one workspace |
| Single lint command | Ticket "minimum rules for working with agents" |
| Deployment | The first deployment to the server |
