# Anti-patterns and explicit taboos

Sources: CTO ticket; [`BRIEFING.md`](../BRIEFING.md) for the ones about the business.

## Already decided
| Never | Because |
|---|---|
| Fill a gap in a briefing with an assumption | It looks like a decision and nobody reviews it |
| Add a dependency that has not passed [`stack.md`](./stack.md) | It enters unverified and stays |
| Add or compare COP and USD amounts without saying so | The result means nothing in either market |
| Write a stock figure directly | The trace of who moved what is lost |
| State that a dish has no risk of cross-contamination | It is customer safety: see [`menu-allergens.md`](../docs/company/menu-allergens.md) |
| Paste a company document into this folder | It costs tokens in every session and decides nothing |

## Pending
| What | Event that forces it |
|---|---|
| Forbidden code patterns, with alternatives | Ticket "minimum rules for working with agents" |
| Forbidden libraries | The first rejection under the stack policy |
