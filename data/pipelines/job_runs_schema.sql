create schema if not exists reporting;

create table if not exists reporting.job_runs (
  id uuid primary key default gen_random_uuid(),
  job_name text not null,
  target_date date not null,
  status text not null,
  started_at timestamptz,
  finished_at timestamptz,
  error_message text,
  created_at timestamptz not null default now(),
  constraint ck_job_runs_status
    check (status in ('pending', 'processing', 'completed', 'failed')),
  constraint uq_job_runs_job_name_target_date
    unique (job_name, target_date)
);

create index if not exists idx_job_runs_job_name_target_date
  on reporting.job_runs (job_name, target_date);

-- Only one run of a job can be processing at a time, whatever its date.
create unique index if not exists uq_job_runs_one_processing
  on reporting.job_runs (job_name) where status = 'processing';
