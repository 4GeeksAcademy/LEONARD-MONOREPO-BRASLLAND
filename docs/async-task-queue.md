# Asynchronous pipeline task queue

The reporting API enqueues weekly pipeline runs in Celery. Redis is the broker and
result backend; the API, worker, Redis, and Flower are separate Compose services.

## Local operation

```sh
docker compose up -d redis async-worker flower
docker compose logs -f async-worker
```

Submit a run with `POST /reporting/pipeline-runs` and a JSON body containing
`week_start` (ISO date). The API responds with HTTP `202` and a `task_id`. Poll
`GET /tasks/{task_id}` for the lifecycle state and result. Flower is available at
[http://localhost:5555](http://localhost:5555) when the service is running.

To check worker and retry logs:

```sh
docker compose logs --tail=200 async-worker
```

The task logs include task ID, attempt number, duration on success/final failure,
retry countdown and error text. Exhausted failures are also written to
`reporting.async_dead_letters`; that persistence needs the configured database.

## Verification notes

The worker image builds independently from the `services/` context. A queue
independence smoke test enqueued a task while no worker was running (Redis queue
length was 1), then started a standalone worker and observed it receive the task
(queue length returned to 0). The task reached the Prefect pipeline, but this
workspace could not resolve its configured Supabase database hostname, so the
ETL failed and Celery correctly emitted a retry. This verifies queueing and
worker consumption, not successful database-backed pipeline completion.

This workspace's Docker bridge also did not allow containers to connect to the
Redis service IP, although the published Redis port was reachable through the
bridge gateway. The gateway address used for that diagnostic is environment-
specific; do not copy it into Compose. In a normal Compose network, use the
service URL `redis://redis:6379/0` (or configure `REDIS_URL` for your deployment).

The reporting router imports Celery lazily inside the enqueue/status handlers so
API module import does not require a broker connection or `REDIS_URL`.
