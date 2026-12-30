# Anti-patterns and taboos

- **Scope:** the whole repository
- **Activation:** always
- **Reason:** each of these makes something look finished when it is not

| MUST NOT | Because | Instead |
|---|---|---|
| Silence an error: `except: pass`, an empty `catch` | The failure appears later, without a trace | Handle the specific error, or let it rise |
| Use `any` or `@ts-ignore` | It turns off the check that would find the mistake | Type the value, or `unknown` and narrow it |
| Turn a linter off: `eslint-disable`, `# noqa`, `--no-verify` | The rule stops protecting everyone | Fix the cause, or propose changing the rule |
| Delete, skip or weaken a failing test | A red test is information | Fix it, or stop and explain why the test is wrong |
| Write URLs, ports or identifiers in the code | They work on one machine only | Read an environment variable and add it to `.env.example` |
| Add a library for what a few lines or the standard library do | Each one is maintained forever | Write the lines |
| Invent a field, value or figure missing from a briefing | It looks like a decision and nobody reviews it | Ask, or mark it as pending in `memory-bank/status.md` |
| Claim that something was tested without running it | The reviewer trusts it | Say what was run and what was not |

## Company red lines
| MUST NOT | Because | Comes from |
|---|---|---|
| Add COP and USD, or convert without showing the rate | The result is false in both markets | [BRIEFING](../../BRIEFING.md): two-country operation, Procurement negotiates separately in each market |
| Use real names, contracts, schedules or contact data of the ~115 employees or of candidates | Two labour markets, and it is personal data | [BRIEFING](../../BRIEFING.md): People and Culture |
| Use real customer data from the loyalty programme | It is personal data | [BRIEFING](../../BRIEFING.md): Marketing and Digital Experience |
| Write to a point-of-sale system, or assume both countries share one | They are different systems and are taking money right now | [BRIEFING](../../BRIEFING.md): Technology |
| Tell a customer that a dish is free of an allergen or of cross-contamination | It is a safety statement the company does not make | [Menu allergens](../../docs/company/menu-allergens.md): protocol, point 3 |
