# Tech stack: entry policy

Source: CTO ticket "base context for the monorepo before the first feature".

**No technology is recorded here yet.** This register is filled one entry at a time, by the pull request that
introduces the technology. Code from later milestones is described in [`techContext.md`](./techContext.md); those
technologies have not gone through this policy, so they are not listed as approved.

## Entry policy
1. The source is official (project site, official registry or official repository) and a person opened it.
2. The library is well known and maintained: recent releases and answered issues.
3. The version is exact. `latest`, `^`, `~` and `>=` are not accepted.
4. The API used is the current one in the official documentation, checked on the day, not recalled from memory.
5. The reason says what the project cannot do reasonably without it.

If any point fails, the technology is not added and the question goes to the CTO.

## Record template
Copy this block for each new technology.

```markdown
### <name>
- Exact version:
- Official source (URL):
- Verified by / on (YYYY-MM-DD):
- Reason for the choice:
- Used in:
```

## Pending
| What | Event that forces it |
|---|---|
| First entry in the register | The first pull request that adds a dependency under this policy |
| Entries for technologies already in the code | A CTO decision to audit them against the policy |
