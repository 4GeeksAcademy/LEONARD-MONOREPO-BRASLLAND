# Vision, user stories and definition of done

Sources: [`BRIEFING.md`](../BRIEFING.md) for the company, people and problems; the procedures in
[`docs/company/`](../docs/company/) where a story names one. Anything marked *decision* was agreed for this project.

## Problem
Brasaland runs 14 grills in two countries with the tools of a single restaurant. Ingredient orders have no
inventory data behind them, headquarters cannot see what happens in a location without phoning, and the CEO
decides from PDF reports that arrive on Tuesday.

## What we are building
One internal platform, built by Brasaland Digital, that turns daily work in each location into data the
corporate team can use, plus a public website that represents the brand in both markets.

## For whom
| Person | Area | What they lack today |
|---|---|---|
| Mariana Restrepo | Executive Leadership | Answers about the business without phone calls |
| Felipe Guerrero | Restaurant Operations | Visibility of the 14 locations |
| Lucía Fernández | Procurement and Suppliers | Consolidated view of spend across both markets |
| Camila Ospina | Marketing and Digital Experience | Data about who the customers are |
| Ashley Turner | People and Culture | One process that fits two labour markets |
| Jake Morrison | Training and Quality Standards | Current, findable training material |
| Nicolás Park | Technology | A platform instead of spreadsheets |

## Out of scope (*decision*)
- Replacing the point-of-sale systems of either country. We may read from them, not replace them.
- Currency conversion inside operational data: every amount keeps the currency of its location.
- Online ordering on the public site, until a ticket asks for it.

## User stories
Each one can be pasted into a GitHub issue as is.

### US-1 · Ingredient stock per location — Restaurant Operations
As **Felipe Guerrero**, I want the current stock of each ingredient so that supervisors stop phoning kitchens.
- [ ] Stock equals the sum of entries minus the sum of exits; no screen or endpoint can set it directly.
- [ ] An exit larger than the available stock is rejected and nothing is saved.
- [ ] Every entry and exit shows its location, date and the user who recorded it.

### US-2 · Waste recorded with a reason — Restaurant Operations
As **Felipe Guerrero**, I want waste separated from consumption so that I can audit the worst locations.
- [ ] An exit is either consumption or waste; no third value is accepted.
- [ ] Waste can be totalled per location for a date range.
- [ ] The categories and escalation limits match [`waste-protocol.md`](../docs/company/waste-protocol.md).

### US-3 · One supplier directory — Procurement and Suppliers
As **Lucía Fernández**, I want suppliers of both countries in one directory so that I can compare what we pay.
- [ ] Suppliers can be filtered by country and by category.
- [ ] A rate always shows its currency: COP for Colombia, USD for the United States.
- [ ] A suspended supplier stays visible and is marked as suspended.

### US-4 · Loyalty registration — Marketing and Digital Experience
As **Camila Ospina**, I want customers to register for Brasa Points online so that the stamp card stops being our only record.
- [ ] The form refuses anyone under 18 and anyone who has not accepted the terms.
- [ ] Each rejected field explains what to correct.
- [ ] The page can be completed with a keyboard only and on a phone.

### US-5 · Candidate pipeline — People and Culture
As **Ashley Turner**, I want each candidate's stage in one place so that hiring in both countries follows one process.
- [ ] A candidate has exactly one current stage.
- [ ] Moving a candidate is visible without reloading the page.
- [ ] Candidate data is only visible after signing in.

### US-6 · Weekly numbers without a PDF — Executive Leadership
As **Mariana Restrepo**, I want purchases, waste and stock-outs per location each week so that I stop waiting for Tuesday's report.
- [ ] The week runs Monday to Sunday and the report names its dates.
- [ ] Colombia and Florida are shown separately, each in its own currency, never added together.
- [ ] Running the same week twice gives the same numbers.

## Definition of done (*decision*)
A change is done when all of these are true:
1. Every acceptance criterion of its ticket has been checked, one by one.
2. Automated tests cover the new behaviour and the whole suite passes.
3. Names and values match the briefing of that ticket.
4. No secret, personal data or environment file is part of the change.
5. The documents it makes outdated were updated in the same pull request, including this memory bank.
6. Another person has reviewed the pull request.
