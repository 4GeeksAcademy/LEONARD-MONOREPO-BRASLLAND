# Frontend Audit Report

## Results

Scores are Lighthouse 0-100; LCP is milliseconds. All measurements used the same production URLs and form factors before and after. INP was unavailable in every navigation lab run.

| Page and form factor | Phase | Performance | Accessibility | Best Practices | SEO | LCP (ms) | CLS | INP |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Corporate home, desktop | Before | 100 | 94 | 100 | 80 | 241 | 0 | unavailable |
| Corporate home, desktop | After | 100 | 100 | 100 | 100 | 236 | 0 | unavailable |
| Corporate home, mobile | Before | 99 | 94 | 100 | 80 | 772 | 0 | unavailable |
| Corporate home, mobile | After | 100 | 100 | 100 | 100 | 782 | 0 | unavailable |
| Backoffice incident manager, desktop | Before | 100 | 96 | 100 | 90 | 120 | 0.0314 | unavailable |
| Backoffice incident manager, desktop | After | 100 | 100 | 100 | 90 | 114 | 0.0314 | unavailable |

Each value is a single lab run. Small timing and performance-score differences can be noise; no speed improvement is claimed from those differences. INP needs field data or a representative interaction measurement; Lighthouse did not provide it here.

## Corrections

- Added corporate page title and a truthful description of the current under-construction page. The measured accessibility score rose 94 to 100 and SEO rose 80 to 100 on both form factors. This was the largest measured score change because two missing document metadata checks were resolved.
- Reset the backoffice logout button background and darkened footer text to fix measured contrast failures. The backoffice accessibility score rose from 96 to 100 together with the brand-name fix below.
- Removed the brand link's conflicting accessible-name override so its visible text supplies the name. The backoffice label-content-name mismatch no longer appears in the after report.
- Extracted the shared icon-button component and integrated it in supplier and inventory views. This removes duplicate DOM/ARIA construction; no measurable performance gain is attributed to the extraction.

## Regression Check

Production browser click-through used isolated test authentication and a disposable local PostgreSQL database:

- Corporate home heading was visible at desktop and mobile widths. The current placeholder has no interactive navigation or form to exercise.
- Backoffice incident manager loaded and its status filter changed. Incident creation **failed**: the existing handler disables form controls before reading `FormData`, so validation rejects the submitted body. The same ordering exists in baseline commit `64eb8da`; it was not changed by this audit.
- Supplier list rendered the shared icon buttons; the registration dialog opened and closed, and the country filter changed.
- Inventory rendered the shared direct-edit button; clicking it submitted an attempt and the API returned the expected 403 rejection. Logout returned to login.

These checks do not prove every workflow. The telemetry build configuration also produced a pre-existing malformed endpoint request during the audit; it is outside this frontend audit's changes.

## Artifacts

Screenshots and complete Lighthouse JSON are under [audit/before](audit/before/) and [audit/after](audit/after/). Each `*-scores.png` shows the Lighthouse score panel rendered from that run's JSON; each `*-page.png` shows the rendered page. The corporate page renders are identical before and after because the correction changed document metadata, not painted content. The backoffice page screenshot shows an authenticated empty incident list before the smoke-test data was created.

## Second Round

The backoffice changed after the first round: new inventory, weekly report and system health pages. They were measured again, in production mode and signed in, on desktop.

| Page | Phase | Performance | Accessibility | Best Practices | SEO | CLS |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Incident manager | After | 100 | 100 | 100 | 90 | 0.021 |
| Inventory | Before the font fix | 96 to 100 | 100 | 100 | 90 | 0.027 to 0.120 |
| Inventory | After | 100 | 100 | 100 | 90 | 0.023 |
| Weekly report | After | 100 | 100 | 100 | 90 | 0.019 |
| System health | Before the font fix | 90 to 97 | 100 | 100 | 90 | 0.109 to 0.216 |
| System health | After | 100 | 100 | 100 | 90 | 0.031 |

"Before" is the range of two runs and "after" the same result in two runs.

- **Correction.** Lighthouse showed that the content moved when the web fonts arrived: the page was first painted in another font, with other widths. The backoffice already hides the page while it checks the session, so `uis/backoffice/src/auth.js` now loads the fonts during that wait, for one second at most.
- **An attempt that did not work.** Reserving the height of the page to keep the footer still did not reduce the shift, because the footer was not the cause. It was undone.
- **What had the biggest impact.** In the backoffice, the font fix: it is the only one that removes something that people see. On the corporate site, the title and the description.
- **What remains.** SEO stays at 90 because the backoffice has no meta description. It is a private tool that search engines cannot open, so nothing was added only to raise the number.
- Creating incidents, which failed in the first round, was fixed with the incident manager.
