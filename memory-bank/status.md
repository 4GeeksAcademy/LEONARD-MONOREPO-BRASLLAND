# Current status

Source: the state of this repository. Feature-by-feature detail lives in [`progress.md`](./progress.md).

- The memory bank, `CONTEXT.md`, `AGENTS.md` and `.agents/rules/` are in place.
- The repository already holds code from later milestones. It was built before this memory bank, so where the two
  disagree, raise it instead of assuming either is right.

## Questions waiting for a person
| Question | Why it matters | Who |
|---|---|---|
| Does 1 Brasa Point cost 5 USD (website briefing) or 10 USD ([`loyalty-program.md`](../docs/company/loyalty-program.md))? | The website publishes a figure to customers | Camila Ospina |
| Is the emergency-order limit of 500 USD converted at the day's rate? | It decides which orders in COP need approval | Lucía Fernández |
| Is waste measured per shift, as the protocol says, or per exit, as the inventory records it? | It decides whether the 2 kg note can be automated | Felipe Guerrero |

## Next
- Run the probes in [`docs/agent-rules/probes.md`](../docs/agent-rules/probes.md) and record both results.
- Decide when to migrate the projects that still use `package-lock.json` to pnpm.
