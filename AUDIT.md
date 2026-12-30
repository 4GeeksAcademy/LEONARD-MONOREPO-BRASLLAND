# Frontend Performance Audit

## Scope and Method

- Corporate site: `uis/website`, home `/`, desktop and mobile. The current home is an under-construction placeholder, not a complete corporate site.
- Backoffice: `uis/backoffice`, incident manager `/backoffice/incidents/`, desktop. It is served through the production `uis/talent-pipeline-tracker` Next.js proxy and an isolated local API.

Measurements used production builds (`npm --prefix uis/website run build`, `npm --prefix uis/backoffice run build`, and `npm --prefix uis/talent-pipeline-tracker run build`) and `next start`, not development mode. Lighthouse 13.8.0 ran in headless Chromium 153 against `http://127.0.0.1:3010/` and `http://127.0.0.1:3011/backoffice/incidents/`. Desktop used Lighthouse's desktop preset; mobile used its default mobile settings. The authenticated backoffice run retained the local test session (`disableStorageReset`) and visited the page before each measurement; before and after used separate browser profiles.

One run per configuration is directional evidence, not a statistical benchmark. Lighthouse navigation lab runs did not report INP: no field dataset or scripted interaction-derived INP was available. INP is recorded as unavailable, not zero. Raw reports and screenshots are in `audit/before/` and `audit/after/`; reports contain full settings and timings.

## Root Causes

1. Corporate home title and description: the root Next layout exported no `metadata`, so production HTML contained neither a document title nor a meta description. This caused the title accessibility and meta-description SEO failures. Adding metadata addresses the cause without replacing the placeholder or restructuring the application.
2. Backoffice contrast: `.nav-link` styles a link and a button alike, but did not reset the logout button's browser-default light background. The light foreground on that default background had 1.02:1 contrast. The shared footer's `#7b8981` text on `#f6f8f7` was 3.43:1. Both were below the 4.5:1 normal-text threshold.
3. Backoffice accessible name: the brand link's explicit `aria-label` omitted visible `brasaland.` / `DIGITAL / BACKOFFICE` text. Removing the conflicting override exposes its visible name.
4. Lighthouse also identified JavaScript, render-blocking CSS, cache and image-discovery opportunities. The site is a minimal Next placeholder, while the incident dashboard loads its CSS, client bundle and decorative food image at startup. These are observations, not proof that a specific proposed change improves performance; no speculative framework or asset rewrite was applied.

## Duplication Analysis

Line references below are from baseline commit `64eb8da`.

1. **Icon buttons:** `uis/backoffice/src/suppliers.js:53` created a button, title, accessible label and decorative Lucide icon; `uis/backoffice/src/inventory.js:187` repeated the same construction for the direct-edit button. These are the same interactive UI pattern, not merely similar text. Extracted `uis/backoffice/src/components/icon-button.js` as a reusable component and integrated it in both views; the duplicated constructors were removed.
2. **DOM node factory:** `uis/backoffice/src/incidents.js:67`, `uis/backoffice/src/suppliers.js:46`, and `uis/backoffice/src/inventory.js:33` each create an element and optionally assign text and a class. A shared `createNode(tag, text, className)` module could replace those identical blocks. It was not extracted in this audit because the icon-button component already satisfies the requested extraction and changing unrelated call sites would expand the refactor.

## Evidence

See [REPORT.md](REPORT.md) for all scores, LCP, CLS, INP availability, corrections and click-through results. The before/after screenshots and Lighthouse JSON are committed under `audit/`.
