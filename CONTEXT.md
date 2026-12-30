# Context

**Brasaland** is a chain of 14 grill restaurants founded in Medellín in 2008, with locations in Colombia and
Florida and around 115 employees. This monorepo belongs to **Brasaland Digital**, the internal team building the
platform that replaces its spreadsheets, WhatsApp orders and weekly PDFs.

Start here. Open only the documents your task needs. How work is done is in [AGENTS.md](AGENTS.md).

## Memory bank
| Document | Read it when |
|---|---|
| [vision](memory-bank/vision.md) | You define or review what a feature must achieve, or need the definition of done |
| [status](memory-bank/status.md) | You start a session, or meet a question nobody has answered |
| [progress](memory-bank/progress.md) | You need to know which features exist |
| [projectbrief](memory-bank/projectbrief.md) | You need domain vocabulary and identifiers |
| [architecture](memory-bank/architecture.md) | You are about to create a file or folder |
| [techContext](memory-bank/techContext.md) | You change existing code and need to know how it is built |
| [stack](memory-bank/stack.md) | You are thinking of adding any library or tool |
| [conventions](memory-bank/conventions.md) | You write code or documentation |
| [commands](memory-bank/commands.md) | You need to run or test something |
| [taboos](memory-bank/taboos.md) | Before you propose a shortcut |
| [environment](memory-bank/environment.md) | You touch configuration, secrets or personal data |

## Company documents, kept whole
| Document | Read it when |
|---|---|
| [BRIEFING](BRIEFING.md) | You need the company, its areas and its people in full |
| [Supplier ordering](docs/company/supplier-ordering.md) | You work on orders, minimum stock or approvals |
| [Waste protocol](docs/company/waste-protocol.md) | You work on waste, alerts or escalation |
| [Menu allergens](docs/company/menu-allergens.md) | Anything shown to a customer mentions a dish |
| [Loyalty program](docs/company/loyalty-program.md) | You work on Brasa Points |

## Technical documentation
| Document | Read it when |
|---|---|
| [Incident file rules](Context-company.md) | You work on the incident CSV or its validation |
| [Incident analyzer checks](docs/incident-analysis/README.md) | You change the analyzer and need its expected figures |
| [Telemetry guide](docs/telemetry/README.md) | You add or change an event |
| [Telemetry plan](docs/telemetry/telemetry-plan.md) | You need why an event exists |
| [Event schemas](docs/telemetry/event-schemas.json) | You need the exact properties of an event |
| [Containers](docs/containerization.md) | You run the project with Docker |
| [Agent rule probes](docs/agent-rules/probes.md) | You change a rule and need to prove it works |
| [Completeness audit](docs/COMPLETENESS_AUDIT.md) | You look for known gaps in early milestones |

## Keep it true
In the same pull request, update this index and the memory bank whenever a technology comes in, documentation is
added, an architecture decision is made or the project status changes.
