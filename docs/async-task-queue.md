# Asynchronous task queue

The weekly pipeline takes from several seconds to minutes: it reads a week of events, calculates the
KPIs and repeats what fails. It was the slowest operation of the API, so it now runs in a worker.

```
Client -> API -> Redis -> worker -> result in Redis
                             \-> reporting.async_dead_letters, if every attempt fails
```

The API, the worker, Redis and Flower are separate Compose services. All read `REDIS_URL`.

## Setup

1. Run `data/pipelines/async_dead_letters_schema.sql` in the Supabase SQL Editor.
2. Start the services:

   ```bash
   docker compose up -d redis async-worker flower
   ```

Flower is at http://localhost:5555. Redis and Flower accept connections only from this computer,
because they have no password.

## Use

| Endpoint | Answer |
|---|---|
| `POST /reporting/pipeline-runs` | 202 with `{"task_id": "..."}`. The body is optional: `{"week_start": "2026-07-13"}`. Without it, the last full week |
| `GET /tasks/{task_id}` | `task_id`, `status` and `result` |

| Status | Meaning |
|---|---|
| `pending` | Waiting for a worker. Celery gives the same answer for a `task_id` that does not exist |
| `started` | Running, or waiting for its next attempt |
| `success` | `result` has the summary of the run |
| `failure` | Every attempt failed. The cause is in the logs and in the dead letters |

Both answer 503 if Redis is not available. Results are kept for seven days.

## Failures

- A failed task is tried again up to three times, 10, 20 and 40 seconds later: four attempts in all.
  `TASK_RETRY_BASE_SECONDS` changes the first wait.
- After the last one, `reporting.async_dead_letters` receives the `task_id`, the attempt, the error
  and the time. If the database is what failed, the error stays in the worker log and in Redis.
- A message is confirmed only when its task ends, so if a worker dies its task goes back to the queue.
  Running the same week twice is safe: the pipeline replaces its rows.
- A task is stopped after 30 minutes.

To see the failed tasks:

```sql
SELECT task_id, attempt_number, error_message, failed_at FROM reporting.async_dead_letters ORDER BY failed_at DESC;
```

## Logs

```bash
docker compose logs -f async-worker
```

A task that fails every attempt, tested with a first wait of one second:

```
01:12:23 WARNING task_id=584b8ebc-7449-45dd-aa62-f5de9b7185f8 attempt=1 status=retry duration_seconds=1.105 error=...
01:12:25 WARNING task_id=584b8ebc-7449-45dd-aa62-f5de9b7185f8 attempt=2 status=retry duration_seconds=1.096 error=...
01:12:28 WARNING task_id=584b8ebc-7449-45dd-aa62-f5de9b7185f8 attempt=3 status=retry duration_seconds=1.093 error=...
01:12:33 ERROR task_id=584b8ebc-7449-45dd-aa62-f5de9b7185f8 attempt=4 status=failure duration_seconds=1.092 error=...
```

![Flower with a completed and a failed task](async-tasks/flower.png)
