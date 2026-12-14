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