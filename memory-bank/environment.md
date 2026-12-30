# Environment and access rules

Sources: CTO ticket; [`.env.example`](../.env.example); [`BRIEFING.md`](../BRIEFING.md).

## Already decided
- Secrets live in `.env`, which is ignored by git. `.env.example` lists the variable names only.
- A secret never appears in code, logs, commits, prompts, screenshots or test data.
- Personal data of the ~115 employees, candidates and customers is never used in examples. Invent it.
- Permissions are the same for everyone who works with an agent, whatever their seniority.

## Pending
| What | Event that forces it |
|---|---|
| Actions that need human approval | Ticket "minimum rules for working with agents" |
| Who holds production credentials and how they are rotated | The first deployment to the server |
| Retention of personal data in each country | The first feature that stores real customer or candidate data |
