import importlib
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

TASK_ID = "584b8ebc-7449-45dd-aa62-f5de9b7185f8"


@pytest.fixture
def queue(monkeypatch):
    monkeypatch.setenv("REDIS_URL", "redis://127.0.0.1:1/0")  # Nothing listens there.
    queue = importlib.import_module("services.celery_app")
    monkeypatch.setattr(queue, "RETRY_BASE_SECONDS", 0)
    return queue


@pytest.fixture
def client(queue):
    from services.reporting.endpoints import router, tasks_router

    app = FastAPI()
    app.include_router(router)
    app.include_router(tasks_router)
    return TestClient(app)


@pytest.fixture
def pipeline(monkeypatch):
    """Replaces the pipeline. Each call takes the next outcome; `weeks` records what it received."""
    outcomes, weeks = [], []

    def run(week):
        weeks.append(week)
        outcome = outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr("data.pipelines.pipeline.weekly_business_performance", run)
    return SimpleNamespace(outcomes=outcomes, weeks=weeks)


def test_a_task_recovers_on_a_later_attempt(queue, pipeline):
    completed = {"status": "COMPLETED", "captured_errors": None}
    pipeline.outcomes += [RuntimeError("no connection"), {"status": "FAILED", "captured_errors": "load"}, completed]
    task = queue.run_weekly_business_performance.apply(args=["2026-07-13"])
    assert task.result == completed
    assert [str(week) for week in pipeline.weeks] == ["2026-07-13"] * 3


def test_an_exhausted_task_goes_to_the_dead_letters(queue, pipeline, monkeypatch):
    letters = []
    monkeypatch.setattr(queue, "persist_dead_letter", lambda *letter: letters.append(letter))
    pipeline.outcomes += [RuntimeError("no connection")] * 4
    task = queue.run_weekly_business_performance.apply(task_id=TASK_ID)
    assert task.state == "FAILURE"
    assert letters == [(TASK_ID, 4, "RuntimeError: no connection")]


def test_the_original_error_survives_when_the_dead_letter_cannot_be_saved(queue, pipeline, monkeypatch):
    def fail(*letter):
        raise ConnectionError("database down")

    monkeypatch.setattr(queue, "persist_dead_letter", fail)
    pipeline.outcomes += [RuntimeError("no connection")] * 4
    assert str(queue.run_weekly_business_performance.apply().result) == "no connection"


def test_each_wait_doubles(queue, monkeypatch):
    monkeypatch.setattr(queue, "RETRY_BASE_SECONDS", 10)
    task, waits = queue.run_weekly_business_performance, []

    def retry(exc, countdown):
        waits.append(countdown)
        return exc

    monkeypatch.setattr("data.pipelines.pipeline.weekly_business_performance", lambda week: 1 / 0)
    monkeypatch.setattr(task, "retry", retry)
    for retries in range(3):
        task.push_request(retries=retries, id=TASK_ID)
        with pytest.raises(ZeroDivisionError):
            task.run()
        task.pop_request()
    assert waits == [10, 20, 40]


@pytest.mark.parametrize(("body", "week"), [(None, None), ({"week_start": "2026-07-13"}, "2026-07-13")])
def test_the_endpoint_queues_only_the_date(client, queue, monkeypatch, body, week):
    sent = []
    monkeypatch.setattr(
        queue.run_weekly_business_performance, "apply_async",
        lambda args, retry: sent.append(args) or SimpleNamespace(id=TASK_ID),
    )
    response = client.post("/reporting/pipeline-runs", json=body)
    assert (response.status_code, response.json()) == (202, {"task_id": TASK_ID})
    assert sent == [[week]]


@pytest.mark.parametrize(("state", "result", "expected"), [
    ("PENDING", None, ("pending", None)),
    ("STARTED", {"pid": 7}, ("started", None)),
    ("RETRY", RuntimeError("host db.internal"), ("started", None)),
    ("SUCCESS", {"rows_written": 5}, ("success", {"rows_written": 5})),
    ("FAILURE", RuntimeError("host db.internal"), ("failure", {"error": "The task failed after all its attempts."})),
])
def test_the_status_follows_the_task(client, queue, monkeypatch, state, result, expected):
    # The backend is one object per thread, so the class is what has to be replaced.
    monkeypatch.setattr(type(queue.app.backend), "get_task_meta", lambda backend, task_id: {"status": state, "result": result})
    answer = client.get(f"/tasks/{TASK_ID}").json()
    assert (answer["status"], answer["result"]) == expected


def test_a_queue_that_is_down_answers_503(client):
    assert client.post("/reporting/pipeline-runs").status_code == 503
    assert client.get(f"/tasks/{TASK_ID}").status_code == 503


def test_a_task_id_must_be_valid(client):
    assert client.get("/tasks/not-an-id").status_code == 422
