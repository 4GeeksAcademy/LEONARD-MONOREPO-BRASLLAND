# Brasaland Weekly Business Performance Pipeline

## Purpose

Create one weekly location-performance row for each location and ISO week, using only Brasaland telemetry source events. The pipeline does not calculate sales KPIs.

## Current State Analysis

Brasaland stores telemetry batches in `telemetry_events`. The Part 1 draft currently includes a daily sales-oriented model in `docs/telemetry/PIPELINE_DESIGN.md`, `services/api/telemetry/reporting_flows.py`, and `services/api/routers/reporting/endpoints.py`. That draft contradicts the company BRIEFING and is discarded for this implementation. This design supersedes it.

The available source events are:

| Event | KPI use |
|---|---|
| `inbound_order_created` | Purchase cost |
| `stock_waste_registered` | Waste cost and waste ratio |
| `stock_threshold_triggered` | Stockout frequency |
| `ingredient_price_variance_detected` | Price alert frequency |
| `outbound_order_created` | Operational volume context only; not a KPI |

## Business Gap

Operations needs a Monday-defined ISO week view for each location and currency. The destination must answer:

1. Purchase cost per location.
2. Waste cost per location.
3. Waste ratio.
4. Stockout event frequency.
5. Price alert event frequency.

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

## Idempotency

`load_weekly_location_performance` upserts on `(location_id, week_start)`. Re-running the same week updates the existing row instead of creating duplicates. The run log records one execution separately from destination KPI rows.

## Resilience

Extract retries external database access because transient connection and timeout failures are recoverable. Load retries database upserts because transient transaction and pool failures are recoverable. Retry counts and delays are justified in code comments.

`write_pipeline_eval_snapshot` is optional and non-critical. It receives `return_state=True`; failure is captured in the run log and does not interrupt extract -> transform -> load.

An extract or transform task failure is handled with `return_state=True` by the flow. A completed failure state prevents load from running and is written to the run log.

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

All endpoints live in `services/reporting/` and use the pipeline modules for data access.

- `GET /reporting/weekly-location-performance`: optional `week_start`; defaults to the most recent computed week.
- `GET /reporting/pipeline-runs/latest`: latest run status and metadata.
- `POST /reporting/pipeline-runs`: triggers a manual pipeline run.

## Verification

The implementation must prove:

- The five BRIEFING source event types are the only extracted event types.
- No COP and USD totals share a row.
- The same week produces identical destination rows when run twice.
- The run log contains both executions, each with start/end, records processed, final status and captured errors.
