# Milestone 2: restaurant operations logic

Typed, pure functions for sales, waste and location performance. Names, fields and rules come from the briefing in
`content/contexts/02-coding-fundamentals`.

| File | Responsibility |
|---|---|
| `src/types/index.ts` | Entities |
| `src/utils/collections.ts` | Filters and sorting |
| `src/utils/search.ts` | Linear and binary search |
| `src/utils/transformations.ts` | Revenue, margin, currency, scores and reports |
| `src/utils/validations.ts` | Business rules |
| `src/data/sampleData.ts` | Sample data of the briefing |

## Commands

```bash
npm install
```

```bash
npm run typecheck
```

```bash
npm test
```

```bash
npm run serve
```

The last one serves `index.html`, a page with a button per operation. It uses `dist/`, so run `npm run build` after a change.

## Decisions the briefing leaves open

- Operating days are counted from 1 January of `openingYear`. Functions that depend on the date accept `today` as a
  last optional argument, so the same input always gives the same result.
- `filterSalesByDateRange` compares exact instants. To include a whole last day, pass its final moment.
- A location that sells below cost has a negative margin, and scores 0 in that part.
- Sales of an item missing from the menu are left out of the margin, because their cost is unknown.
