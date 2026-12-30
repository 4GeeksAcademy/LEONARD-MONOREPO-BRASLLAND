# Nightly telemetry export

Every day at 02:00 UTC, `scripts/nightly_export.py`:

1. Exports the previous day of `telemetry_events` to `data/raw/telemetry_YYYY-MM-DD.csv`. If the file exists, it is reused.
2. Runs `data/pipelines/pipeline.py` in a separate process.
3. Records the result in `reporting.job_runs`.

It runs in the `scheduler` container, outside the API. The schedule is `0 2 * * *`, in `cron/nightly-export.cron`.

## Setup

Run `data/pipelines/job_runs_schema.sql` in the Supabase SQL Editor. It can be run again on an existing table.

## Run it by hand

```bash
TARGET_DATE=2026-07-13 uv run python scripts/nightly_export.py
```

Without `TARGET_DATE` it exports yesterday (UTC).

## What happens in each case

| Situation | Log status | Exit code |
|---|---|---|
| Finished | `completed` | 0 |
| Another run is processing, whatever its date | `cancelled` | 0 |
| That date was already completed | `skipped_duplicate` | 0 |
| Any error, including a pipeline failure or a stop request | `failed` | 1 |

A failed date can be run again. A cancelled one is not retried by itself: run it by hand with its `TARGET_DATE`.

If the machine is switched off during a run, its row stays as `processing` and blocks the next ones.
Check that no job is running and release it:

```sql
UPDATE reporting.job_runs SET status = 'failed', finished_at = now(), error_message = 'Machine stopped'
WHERE job_name = 'nightly_export' AND status = 'processing';
```

## Logs

```bash
docker compose logs scheduler
```

Each line has the time, level, job name and status.
