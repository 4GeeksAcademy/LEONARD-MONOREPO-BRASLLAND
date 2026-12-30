# Progress

Source: the state of this repository. Update it in every pull request that finishes or starts a feature.

## In the repository
| Feature | Where |
|---|---|
| Public website | `index.html`, `application.html`, `validation.js` |
| Restaurant operations logic in TypeScript | `components/milestone2` |
| Talent pipeline tracker, with login and password recovery | `uis/talent-pipeline-tracker` |
| Supplier directory | `services/api/routers/suppliers.py`, `uis/backoffice` |
| Incident analyzer and incident manager | `packages/incident_analysis`, `services/api/routers/incidents.py`, `uis/backoffice` |
| Ingredient inventory | `services/api/routers/inventory.py`, `uis/backoffice` |
| Telemetry plan and capture | `docs/telemetry`, `uis/backoffice/src/services` |
| Weekly performance pipeline and report | `data/pipelines`, `services/reporting` |
| Nightly job | `scripts/nightly_export.py`, `services/job_runner`, `cron` |

## Known gaps
- `uis/website` is a placeholder page. The real public site is still the static one at the root.
- Two databases: TinyDB for users, suppliers and incidents, Supabase for inventory.
- Test files outside `services/api/tests/unit` do not run with the default `pytest` command.
- The JavaScript projects still use `package-lock.json` instead of pnpm.
- `services/admin-api` is an unused scaffold.

## Next
1. Bring the existing features in line with their briefings, in the order of the syllabus.
2. Store telemetry and report on it.
3. Milestones on forecasting, retrieval and agents.
