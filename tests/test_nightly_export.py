import logging
import signal
from datetime import date

import pytest

from scripts import nightly_export


@pytest.fixture
def job(monkeypatch, tmp_path):
    """The job with its database and pipeline replaced; `calls` records what it did."""
    calls = []
    csv_path = tmp_path / "telemetry.csv"
    monkeypatch.setattr(nightly_export, "ROOT", tmp_path)
    monkeypatch.setenv("TARGET_DATE", "2026-07-13")
    monkeypatch.setattr(nightly_export.signal, "signal", lambda *arguments: None)
    replacements = {
        "has_processing_lock": lambda job_name: False,
        "has_completed_for_date": lambda job_name, day: False,
        "create_run": lambda job_name, day: calls.append(("create", day)),
        "claim_processing": lambda job_name, day: "run-1",
        "update_run_status": lambda run_id, status, error=None: calls.append((status, error)),
        "export_telemetry_csv": lambda day: (csv_path, 3),
        "run_pipeline": lambda: calls.append(("pipeline", None)),
    }
    for name, replacement in replacements.items():
        monkeypatch.setattr(nightly_export, name, replacement)
    logger = logging.getLogger(nightly_export.JOB_NAME)
    monkeypatch.setattr(logger, "propagate", True)
    monkeypatch.setattr(nightly_export, "configure_logging", lambda: logger)
    logger.setLevel(logging.INFO)
    return calls


def statuses(caplog):
    return [(record.levelname, record.job_name, record.status) for record in caplog.records]


def test_a_successful_run_exports_and_then_runs_the_pipeline(job, caplog):
    assert nightly_export.main() == 0
    assert job == [("create", date(2026, 7, 13)), ("pipeline", None), ("completed", None)]
    assert statuses(caplog) == [("INFO", "nightly_export", "processing"), ("INFO", "nightly_export", "completed")]


@pytest.mark.parametrize(("check", "status"), [
    ("has_processing_lock", "cancelled"), ("has_completed_for_date", "skipped_duplicate"),
])
def test_it_stops_without_touching_anything(job, caplog, monkeypatch, check, status):
    monkeypatch.setattr(nightly_export, check, lambda *arguments: True)
    assert nightly_export.main() == 0
    assert job == []
    assert statuses(caplog) == [("INFO", "nightly_export", status)]


def test_it_stops_when_another_process_claims_first(job, caplog, monkeypatch):
    monkeypatch.setattr(nightly_export, "claim_processing", lambda *arguments: None)
    assert nightly_export.main() == 0
    assert ("pipeline", None) not in job and statuses(caplog)[-1][2] == "cancelled"


@pytest.mark.parametrize("error", [RuntimeError("Pipeline exited with code 1"), nightly_export.JobStopped("Stopped by signal 15")])
def test_an_error_is_recorded_and_propagated(job, caplog, monkeypatch, error):
    def fail():
        raise error

    monkeypatch.setattr(nightly_export, "run_pipeline", fail)
    with pytest.raises(type(error)):
        nightly_export.main()
    assert job[-1] == ("failed", f"{type(error).__name__}: {error}")
    assert statuses(caplog)[-1] == ("ERROR", "nightly_export", "failed")


def test_an_existing_csv_is_not_exported_again(monkeypatch, tmp_path):
    monkeypatch.setattr(nightly_export, "ROOT", tmp_path)
    monkeypatch.setattr(nightly_export, "open_database_engine", lambda: pytest.fail("the database was read"))
    path = tmp_path / "data" / "raw" / "telemetry_2026-07-13.csv"
    path.parent.mkdir(parents=True)
    path.write_text('id,tags\n1,"a\nb"\n2,c\n')
    assert nightly_export.export_telemetry_csv(date(2026, 7, 13)) == (path, 2)


def test_a_failing_pipeline_command_raises(monkeypatch):
    monkeypatch.setenv("PIPELINE_COMMAND", "sh -c 'echo no connection >&2; exit 3'")
    with pytest.raises(RuntimeError, match="code 3: no connection"):
        nightly_export.run_pipeline()


def test_target_date_defaults_to_yesterday(monkeypatch):
    monkeypatch.delenv("TARGET_DATE", raising=False)
    assert (nightly_export.datetime.now(nightly_export.timezone.utc).date() - nightly_export.resolve_target_date()).days == 1


def test_a_stop_request_interrupts_the_pipeline(monkeypatch):
    monkeypatch.setenv("PIPELINE_COMMAND", "sleep 20")
    previous = signal.signal(signal.SIGALRM, nightly_export.stop)
    signal.alarm(1)
    try:
        with pytest.raises(nightly_export.JobStopped):
            nightly_export.run_pipeline()
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)
