---
name: check-briefing-values
description: Check that the names and values in a feature are exactly those of its Brasaland briefing. Use before committing any change that defines fields, categories, statuses, locations, messages or expected totals.
---

# Check briefing values

**Objective:** find every name or value that differs between a briefing and the code that implements it.

This skill only reports. It changes nothing.

## Inputs
| Input | Required | Example |
|---|---|---|
| `briefing` | Yes | Path or URL of the briefing of the project |
| `paths` | Yes | `services/api/routers/incidents.py`, `uis/backoffice/src/incidents.js` |

If the briefing is missing, stop and ask for it. Do not reconstruct it from the code.

## Steps
1. List from the briefing every entity, field, type, allowed value, label, message, route and expected figure.
2. For each one, search for the exact text in `paths`, with `git grep -n -F -- "<value>" <paths>`.
3. Compare letter case, accents, plurals and the complete set of allowed values.
4. Search in the opposite direction: list the allowed values that the code accepts and the briefing does not have.
5. When the briefing gives expected figures, run the feature and write down the figures obtained.

## Output
A table with one row per name or value:

| Briefing | Code | Where (`file:line`) | Result |
|---|---|---|---|
| `equipment_failure` | `EQUIPMENT` | `packages/shared/incidents.py:8` | Different |

The result is `Equal`, `Different`, `Missing` or `Not in the briefing`.

## Acceptance criteria
- [ ] The table has as many rows as the list made in step 1, plus those found in step 4.
- [ ] Every row except `Missing` has a `file:line` that exists.
- [ ] Every expected figure has the figure obtained and the command that produced it.
- [ ] `git status --short` shows the same before and after running the skill.
- [ ] The report ends with the number of rows of each result.
