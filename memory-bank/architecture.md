# Architectural boundaries and patterns

Sources: the `README.md` of each folder in this monorepo; business constraints from [`BRIEFING.md`](../BRIEFING.md).

## What each folder is responsible for
| Folder | Belongs here | Does not belong here |
|---|---|---|
| `uis/` | Frontend projects, one folder each | Business rules shared by two apps |
| `services/` | APIs and background workers, one folder each | Screens |
| `packages/` | Code used by more than one app or service | Code with a single consumer |
| `components/` | Milestone 2 TypeScript logic | New shared code: use `packages/` |
| `data/raw/` | Original data before processing | Data with personal information |
| `data/process/` | Results of a pipeline and their transformations | Hand-edited data |
| `data/pipelines/` | Jobs that move or transform data | API endpoints |
| `data/eval/` | Evaluation sets and their results | Training data |
| `agents/` | AI agents that are part of the product | Instructions for coding agents: use `.agents/` |
| `skills/`, `mcps/`, `workflows/` | Product skills, MCP servers and automations | Coding agent skills: use `.agents/skills/` |
| `infra/`, `cron/` | Deployment and scheduling configuration | Secrets |
| `scripts/` | Small helpers run by hand or by a scheduler | Tools with their own dependencies: use `internal/` |
| `internal/` | Packaged tools for the engineering team | Product features |
| `docs/` | Documentation that crosses projects | Notes for one component: use its README |
| `memory-bank/` | Curated context for agents | Copies of company documents |

## Constraints that come from the business
- Two markets, two currencies: a figure without its currency is a defect.
- Fourteen locations: every operational record says which location it belongs to.
- Point-of-sale systems differ by country: nothing may assume a single one.

## Pending
| What | Event that forces it |
|---|---|
| Which data store new features use, given that the code has two | The next feature that persists data |
| How a location is identified: numbers, codes and names are all in use | The first feature that joins data from two areas |
| Communication between services | The second service in production |
