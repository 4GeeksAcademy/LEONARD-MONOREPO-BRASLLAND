create schema if not exists reporting;

create table if not exists reporting.weekly_location_performance (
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

create table if not exists reporting.pipeline_runs (
  run_id uuid primary key default gen_random_uuid(),
  started_at timestamptz not null,
  ended_at timestamptz,
  records_processed integer not null default 0,
  status text not null,
  captured_errors text,
  constraint ck_pipeline_runs_status
    check (status in ('RUNNING', 'COMPLETED', 'FAILED'))
);
