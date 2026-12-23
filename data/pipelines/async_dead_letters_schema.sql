create schema if not exists reporting;

create table if not exists reporting.async_dead_letters (
  id uuid primary key default gen_random_uuid(),
  task_id text not null,
  attempt_number integer not null check (attempt_number > 0),
  error_message text not null,
  failed_at timestamptz not null default now()
);

create index if not exists idx_async_dead_letters_task_id
  on reporting.async_dead_letters (task_id);
