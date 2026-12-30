# Caching and performance report

## 1. Frontend decisions (`uis/talent-pipeline-tracker`)

### Lazy loading (`next/dynamic`)

| Component | Where | Why its load can wait |
|---|---|---|
| `CandidateForm` | `candidates/new`, `candidates/[id]/edit` | The page heading and the way back appear at once; the form, the largest component, follows. While it loads the page says "Loading form...". |
| `CandidateNotesPanel` (taken out of `CandidateDetailClient`) | Candidate detail | The notes are below the profile. The recruiter can read the profile and change its stage before they are ready. While they load the page says "Loading notes...". |

The candidate page still owns the notes and the messages, so nothing changes for the recruiter.
The size of the bundles was not measured: the benefit is an estimate.

### `useMemo`

`app/page.tsx` calculates the candidates per stage and the average experience with
`useMemo(..., [response?.data])`. It goes through the whole list, sorts the stages, and depends only
on the data received. The benefit is small, because the page never receives more than 100 candidates.

## 2. Backend decisions (`services/api`)

`cache.py` has `TTLCache`: it lives in the memory of the API, is safe between threads, limits its
size and forgets each entry after its TTL. If the data changes while a value is being calculated,
that value is returned but not kept.

### Cached endpoints

| Endpoint | Cost without cache | Expected frequency | TTL | Key | Invalidation |
|---|---|---|---|---|---|
| `GET /api/incidents/summary` | 80 ms: reads and counts every incident | Each visit to the incident manager | 30 s | One | Creating an incident or changing its status |
| `GET /inventory/products` | 18 ms for one location, 45 ms for the chain: adds up every movement | Each visit to the stock and order pages | 15 s | Country and location | Creating a product, a delivery or an exit |
| `GET /telemetry/report` | Loads the events of the period into Pandas | Visits to the system health page | 60 s | Dates requested | None: events arrive all the time, and the report is about past days |

Everyone who has signed in sees the same data in these answers, so sharing them leaks nothing.
Signing in is checked before the cache is read.

### Measurements

Local PostgreSQL 16 and TinyDB, 20,000 incidents, 400 ingredients, 150,000 movements. Median of 20
requests, in one process. Production times will differ: Supabase is reached over the network.

| Endpoint | Without cache | With cache |
|---|---|---|
| `/api/incidents/summary` | 79.5 ms | 4.2 ms |
| `/inventory/products` | 44.5 ms | 4.4 ms |
| `/inventory/products?country=CO&location_id=1` | 18.4 ms | 4.4 ms |
| `/suppliers` (not cached) | 6.1 ms | 5.4 ms |
| `/auth/me` (not cached) | 4.3 ms | 4.4 ms |

The incident summary also counted the whole list once per possible value. It now counts it once per
field: that was a better fix than hiding the cost behind the cache.

To repeat them, load a **test** database with `python scripts/seed_load_data.py`. The API logs the
time of each request (`api.timing`).

## 3. Tradeoffs

- **Freshness against speed.** A change made through the API is seen at once. One made directly in
  Supabase can take 15 s to appear in the stock and 30 s in the incident counts. Stock has the
  shorter TTL because people decide purchases with it. An exit never trusts the cache: it adds up the
  movements again before accepting it.
- **One cache per process.** Today the API runs as one process. With several, a write would clear
  only its own cache and the others could be out of date until the TTL ends. Redis would solve it.
- **Clearing everything.** A write clears all the product lists, not only those of its location. It
  costs some extra calculations and cannot leave one behind.

## 4. All the endpoints

| Endpoint | Cost | Frequency | Data changes | Decision |
|---|---|---|---|---|
| `GET /api/incidents/summary` | High | High | Sometimes | Cached |
| `GET /inventory/products` | High | High | Often | Cached, short TTL |
| `GET /telemetry/report` | High | Low | All the time | Cached |
| `GET /inventory/orders` | High: 333 ms for one location | Medium | Often | **Not cached.** It includes who made each order and changes with every movement. It needs pages, not a cache |
| `GET /inventory/products/{id}` | Medium | Medium | Often | Not cached. It is read just before an exit and must be exact |
| `GET /api/incidents` | Medium | High | Sometimes | Not cached. Its many filter combinations would rarely repeat |
| `GET /api/incidents/{id}` | Low | Medium | Sometimes | Not cached |
| `GET /suppliers`, `GET /suppliers/{id}` | Low: 6 ms, 15 rows | Medium | Rarely | Not cached. There is nothing to gain |
| `GET /reporting/weekly-location-performance`, `GET /reporting/pipeline-runs/latest` | Low: already calculated by the pipeline | Low | Weekly | Not cached |
| `GET /auth/me`, `GET /profiles/me`, `GET /users`, `GET /users/{id}` | Low | High for `me` | Rarely | Not cached. Personal data |
| `GET /api/incidents/results/export` | Low | Low | Per session | Not cached here. It already keeps the result of each browser apart |
| `GET /health`, `GET /` | None | High | Never | Not cached |
| Every `POST`, `PUT`, `PATCH` and `DELETE` | - | - | - | Never cached. They change data, and those of incidents and inventory clear the caches |
