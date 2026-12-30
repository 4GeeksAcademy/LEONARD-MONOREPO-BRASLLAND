# Brasaland Weekly Business Performance Pipeline

## Purpose

Produce the Weekly Location Cost & Waste Report for the COO and the CEO: Purchase Cost, Waste Cost, Waste Ratio, Stockout Frequency and Price Alert Frequency of each location, calculated every Monday from the inventory events in `telemetry_events`.

## Current State

The backoffice sends its events to `POST /telemetry/events`, which stores them in `public.telemetry_events`. The technical report, `GET /telemetry/report`, answers engineering questions from that table: how many events arrive each day, how many are errors and how long each endpoint takes.

The available source events are:

| Event | KPI use |
|---|---|
| `inbound_order_created` | Purchase cost |
| `stock_waste_registered` | Waste cost and waste ratio |
| `stock_threshold_triggered` | Stockout frequency |
| `ingredient_price_variance_detected` | Price alert frequency |
| `outbound_order_created` | Operational volume context only; not a KPI |

## Business Gap

The technical report says whether the platform works, not how the restaurants are doing. It cannot answer:

1. How much did each location spend on ingredients this week?
2. How much did it lose in waste, and which part of its purchases is that?
3. How many times was it about to run out of something?
4. How many times did a supplier change a price more than expected?

This pipeline answers them. It only reads `telemetry_events`: it does not change `services/telemetry/analysis.py` or `GET /telemetry/report`, and its results go to tables of the `reporting` schema.

## Data Flow

```mermaid
flowchart LR
  A[telemetry_events read-only] --> B[extract_week]
  B --> C[transform_weekly_location_performance]
  C --> D[load_weekly_location_performance]
  D --> E[reporting.weekly_location_performance]
  D --> F[reporting.pipeline_runs]
  C -. cache .-> G[In-process transformation cache]
  D -. optional .-> H[write_pipeline_eval_snapshot]
```

## Execution Vocabulary

- Flow: `weekly_business_performance`
- Critical extract task: `extract_week`
- Critical transform task: `transform_weekly_location_performance`
- Critical load task: `load_weekly_location_performance`
- Optional evaluation task: `write_pipeline_eval_snapshot`
- Destination: `reporting.weekly_location_performance`
- Run log: `reporting.pipeline_runs`

## ISO Week Grain

The grain is one row per `(location_id, week_start)`. `week_start` is the Monday of the ISO week in UTC. Data is selected from Monday 00:00 UTC through the next Monday 00:00 UTC. The schedule runs weekly for Monday morning.

## Source Extraction

`extract_week(target_week_start)` reads `telemetry_events` read-only. It filters exactly to:

- `inbound_order_created`
- `stock_waste_registered`
- `stock_threshold_triggered`
- `ingredient_price_variance_detected`
- `outbound_order_created`

Outbound orders provide operational volume context only and do not enter a KPI measure.

**Format.** One row per event. `event_type` is text and `tags` is a JSON object with the properties of the event. The task returns a list of dictionaries:

```json
{
  "event_type": "inbound_order_created",
  "properties": { "locationId": "COL-01", "country": "CO", "currency": "COP", "productCategory": "protein", "totalCost": 8420000 }
}
```

**Update cadence.** Events arrive all day, in small batches, a few seconds after each action. The pipeline reads them once a week, when the week has ended.

**Records that change.** Events are only inserted, never updated. The daily actions behind them can be corrected, and a correction is another event. What can change is the total of a week already published, if one of its events arrives late. The pipeline never adds to the previous total: it reads the whole week again and replaces the row of each location, found by `(location_id, week_start)`.

## Transformation

`transform_weekly_location_performance(rows, target_week_start)` groups by `(location_id, week_start, country, currency)`.

- `total_purchase_cost`: sum inbound order cost by location and currency.
- `total_waste_cost`: sum waste cost by location and currency.
- `waste_ratio`: `total_waste_cost / total_purchase_cost`; zero if purchase cost is zero.
- `stockout_events_count`: count `stock_threshold_triggered` events.
- `price_alert_events_count`: count `ingredient_price_variance_detected` events.

COP and USD never share an aggregate row. A location/currency pair remains separate.

## Destination Schema

```sql
create table reporting.weekly_location_performance (
  id uuid primary key default gen_random_uuid(),
  location_id text not null,
  country text not null,
  week_start date not null,
  total_purchase_cost numeric not null default 0,
  total_waste_cost numeric not null default 0,
  waste_ratio numeric not null default 0,
  stockout_events_count integer not null default 0,
  price_alert_events_count integer not null default 0,
  currency text not null,
  computed_at timestamptz not null default now(),
  unique (location_id, week_start)
);
```

The pipeline run log is `reporting.pipeline_runs` with:

- `run_id uuid`
- `started_at timestamptz`
- `ended_at timestamptz`
- `records_processed integer`
- `status text`
- `captured_errors text`

## Execution Log Design

Each execution writes one row in `reporting.pipeline_runs`:

| Field | Type | Why an audit needs it |
|---|---|---|
| `run_id` | `uuid` | Tells apart two runs of the same week, and links the row with the answer of the manual trigger |
| `started_at` | `timestamptz` | Shows whether the Monday run started, and at what time. Without a row, it never ran |
| `ended_at` | `timestamptz`, empty while running | With `started_at` gives the duration. If it stays empty, the process died |
| `records_processed` | `integer` | Separates a week without activity (0 events, `COMPLETED`) from a failed one, and shows sudden drops |
| `status` | `text`: `RUNNING`, `COMPLETED` or `FAILED` | Tells whether the report can be trusted |
| `captured_errors` | `text`, empty if there are none | Says which step failed and why, without searching the logs |

`started_at` is written before the extraction. `ended_at` and the final status are written when the load ends or when a critical step fails.

- RUNNING is written at run start and remains in progress until a terminal update.
- COMPLETED is written after load_weekly_location_performance succeeds.
- FAILED is written after a critical extract, transform, or load failure, including retries.
- captured_errors contains the task name and failure text for partial or complete failures. Optional snapshot failure is captured but does not invalidate a successful run.

## Prefect Configuration Blocks

- **Database**: the connection to Supabase. Locally it comes from `SUPABASE_DATABASE_URL`, or from the `SUPABASE_DB_*` variables, in `.env`. In a Prefect deployment it is a `Secret` block.
- **Schedule**: `0 7 * * 1` in UTC, every Monday at 07:00.

Relevant states: `Running` while a task works, `Completed` when it ends, `Failed` when its retries run out. Between attempts it is `AwaitingRetry`.

## Idempotency

The load is one transaction that upserts by `(location_id, week_start)`.

If it fails halfway, for example in row 9 of 14, the database undoes the first 8, so the report never shows half a week. The run is marked `FAILED`. The second run reads the week again, calculates the same 14 rows and writes them: those that already existed are replaced and none is duplicated. The result is the same as that of a run without failures.

## Resilience

Extract retries external database access because transient connection and timeout failures are recoverable. Load retries database upserts because transient transaction and pool failures are recoverable. Retry counts and delays are justified in code comments.

`write_pipeline_eval_snapshot` is optional and non-critical. It receives `return_state=True`; failure is captured in the run log and does not interrupt extract -> transform -> load.

If the extraction or the transformation fails, the load does not run and the error is written to the run log.

## Caching

`transform_weekly_location_performance` caches successful transformation output. The cache key includes the target ISO week, source record count/checksum, and pipeline schema version. The cache expires after 24 hours. This is valid for a weekly run because source telemetry and schema semantics are stable until the next scheduled execution or an explicit recomputation.

## Execution and Schedule

Intended schedule: every Monday at 07:00 UTC.

Manual CLI run:

```bash
python data/pipelines/pipeline.py
```

The CLI targets the most recently completed ISO week unless a week override is implemented and documented.

## API Endpoints

They live in `services/reporting/`, need a session like the rest of the API, and have no calculations.

| Endpoint | Purpose | Function of `data/pipelines/pipeline.py` that it calls |
|---|---|---|
| `GET /reporting/weekly-location-performance` | KPIs of a week for the dashboard. `week_start` is optional; by default, the last one calculated | `open_database_engine`, to read `reporting.weekly_location_performance` |
| `GET /reporting/pipeline-runs/latest` | Status of the last run | `open_database_engine`, to read `reporting.pipeline_runs` |
| `POST /reporting/pipeline-runs` | Manual run | `weekly_business_performance`, the main flow |

## Function and Flow Mapping

| Flow or task | Stage | If it fails |
|---|---|---|
| Flow `weekly_business_performance` | Runs the rest in order and writes the run log | - |
| Task `extract_week` | Extraction | Retried, then the run fails |
| Task `transform_weekly_location_performance` | Transformation | The run fails |
| Task `load_weekly_location_performance` | Load | Retried, then the run fails |
| Task `write_pipeline_eval_snapshot` | Optional check file | The run continues |

## Answers to Key Design Questions

### Idempotency

1. **Duplicates at the source.** `eventId` is the primary key of `telemetry_events`, so an event sent twice is stored once.
2. **Run again after a failure.** Explained in [Idempotency](#idempotency).
3. **Late events.** Running the week again replaces its totals. `computed_at` says when they were last calculated, and each run keeps its own row in the log.

### Observability

4. **Silence or absence.** A `COMPLETED` run with 0 records means that no event arrived; no row for that Monday means that the pipeline did not run. If the technical report also shows no `api_request_completed` events those days, the capture is what failed.
5. **Traceability.** `run_id` identifies the run and `week_start` the events that it read. Each event keeps its own `timestamp` and `eventId`.
6. **Growth or loss of data.** Compare `records_processed` with the previous weeks and count how many of the 14 locations have a row. A location that disappears is more likely a capture problem than a week without purchases.

### Recoverability

7. **Database outage.** Extraction and load are retried. If they still fail, the whole week is run again: it takes seconds, so saving intermediate checkpoints is not worth it.
8. **Events without connection.** It belongs to the browser, not to the pipeline. It keeps the events in memory and tries four times in about four seconds; then it discards them. A longer cut loses events, and that risk is accepted: storing them in the browser would leave work data on shared computers.
9. **Sending an event again.** The API also answers 200 when the event was already stored, so the browser can repeat a request without duplicating anything.

### Cross-cutting

10. **Two runs at once.** Both calculate the same week from the same events and replace the same rows, so the result is correct whichever ends last. The log has one row for each.

COP and USD are never added together: a location works in one currency and each row says which.

## Design Consistency with the Telemetry Plan

| Source event | Real schema properties | Pipeline use |
|---|---|---|
| `inbound_order_created` | `totalCost`, `currency`, `country`, `locationId`, `productCategory` | Purchase cost; location, country and currency dimensions |
| `stock_waste_registered` | `cost`, `quantity`, `reason`, `currency`, `country` | Waste cost; location and currency dimensions |
| `stock_threshold_triggered` | `currentStock`, `minimumThreshold`, `daysUntilStockout` | Count stockout events |
| `ingredient_price_variance_detected` | `expectedPrice`, `actualPrice`, `variance` | Count price alert events |
| `outbound_order_created` | Order context properties | Operational volume context only; no KPI |

Location IDs remain `COL-01` through `COL-10` and `FLA-01` through `FLA-04`. Event `country` and `currency` are used as supplied.

## Verification

The implementation must prove:

- The five BRIEFING source event types are the only extracted event types.
- No COP and USD totals share a row.
- The same week produces identical destination rows when run twice.
- The run log contains both executions, each with start/end, records processed, final status and captured errors.
