"""Nightly job: export the telemetry of one day to CSV and run the business pipeline.

It exports yesterday (UTC), or the date in TARGET_DATE. See docs/nightly-export.md.
"""

import csv
import json
import logging
import os
import signal
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
import shlex
import subprocess
import sys

from dotenv import load_dotenv
from sqlmodel import create_engine, text

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / '.env')
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.job_runner import (  # noqa: E402
    claim_processing,
    create_run,
    has_completed_for_date,
    has_processing_lock,
    update_run_status,
)


JOB_NAME = 'nightly_export'


def configure_logging() -> logging.Logger:
    logger = logging.getLogger(JOB_NAME)
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter(
            '%(asctime)s %(levelname)s job=%(job_name)s status=%(status)s %(message)s'
        ))
        logger.addHandler(handler)
    logger.propagate = False
    return logger


def resolve_target_date() -> date:
    override = os.environ.get('TARGET_DATE')
    if override:
        return date.fromisoformat(override)
    return datetime.now(timezone.utc).date() - timedelta(days=1)


def open_database_engine():
    database_url = os.environ.get('SUPABASE_DATABASE_URL')
    if not database_url:
        host = os.environ.get('SUPABASE_DB_HOST')
        port = os.environ.get('SUPABASE_DB_PORT')
        database = os.environ.get('SUPABASE_DB_DATABASE') or os.environ.get('SUPABASE_DB_NAME')
        username = os.environ.get('SUPABASE_DB_USER')
        password = os.environ.get('SUPABASE_DB_PASSWORD')
        if not all((host, port, database, username, password)):
            raise RuntimeError('Database environment variables are not configured')
        database_url = f'postgresql+psycopg://{username}:{password}@{host}:{port}/{database}'
    elif database_url.startswith('postgresql://'):
        database_url = database_url.replace('postgresql://', 'postgresql+psycopg://', 1)
    elif database_url.startswith('postgres://'):
        database_url = database_url.replace('postgres://', 'postgresql+psycopg://', 1)
    return create_engine(database_url, pool_pre_ping=True)


def export_telemetry_csv(target_date: date) -> tuple[Path, int]:
    start = datetime.combine(target_date, time.min, tzinfo=timezone.utc)
    end = start + timedelta(days=1)
    csv_path = ROOT / 'data' / 'raw' / f'telemetry_{target_date.isoformat()}.csv'
    csv_path.parent.mkdir(parents=True, exist_ok=True)

    if csv_path.exists():
        with csv_path.open(newline='', encoding='utf-8') as source:
            return csv_path, sum(1 for _ in csv.reader(source)) - 1

    engine = open_database_engine()
    with engine.connect() as connection:
        rows = connection.execute(text("""
            select id, timestamp, service, event_type, level, value, message, tags
            from public.telemetry_events
            where timestamp >= :start and timestamp < :end
            order by timestamp, id
        """), {'start': start, 'end': end}).mappings().all()

    fieldnames = ['id', 'timestamp', 'service', 'event_type', 'level', 'value', 'message', 'tags']
    # Written aside and renamed at the end, so an interrupted export is never taken for a finished one.
    partial_path = csv_path.with_suffix('.csv.partial')
    with partial_path.open('w', newline='', encoding='utf-8') as destination:
        writer = csv.DictWriter(destination, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            output = dict(row)
            if isinstance(output.get('tags'), (dict, list)):
                output['tags'] = json.dumps(output['tags'], sort_keys=True)
            writer.writerow(output)
    partial_path.replace(csv_path)
    return csv_path, len(rows)


def run_pipeline() -> None:
    """Run the pipeline in its own process, so that its failures cannot damage this one."""
    command = os.environ.get('PIPELINE_COMMAND')
    result = subprocess.run(
        shlex.split(command) if command else [sys.executable, 'data/pipelines/pipeline.py'],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    if result.returncode != 0:
        details = (result.stderr.strip() or result.stdout.strip())[-2000:]
        raise RuntimeError(f'Pipeline exited with code {result.returncode}: {details}')


class JobStopped(Exception):
    """The process was asked to stop. Not InterruptedError: subprocess ignores that one and keeps waiting."""


def stop(signal_number, frame):
    # Turns a stop request into an exception, so the run is marked as failed and not left as processing.
    raise JobStopped(f'Stopped by signal {signal_number}')


def main() -> int:
    logger = configure_logging()

    def log(level: int, status: str, message: str, *values) -> None:
        logger.log(level, message, *values, extra={'job_name': JOB_NAME, 'status': status})

    signal.signal(signal.SIGTERM, stop)
    run_id = None
    try:
        target_date = resolve_target_date()
        if has_processing_lock(JOB_NAME):
            log(logging.INFO, 'cancelled', 'Another run is already processing')
            return 0
        if has_completed_for_date(JOB_NAME, target_date):
            log(logging.INFO, 'skipped_duplicate', '%s was already exported', target_date)
            return 0

        create_run(JOB_NAME, target_date)
        run_id = claim_processing(JOB_NAME, target_date)
        if run_id is None:
            log(logging.INFO, 'cancelled', 'Another run is already processing')
            return 0
        log(logging.INFO, 'processing', 'Exporting %s', target_date)
        csv_path, row_count = export_telemetry_csv(target_date)
        run_pipeline()
        update_run_status(run_id, 'completed')
        log(logging.INFO, 'completed', 'csv=%s rows=%d', csv_path.relative_to(ROOT), row_count)
        return 0
    except BaseException as error:
        log(logging.ERROR, 'failed', '%s: %s', type(error).__name__, error)
        if run_id is not None:
            update_run_status(run_id, 'failed', f'{type(error).__name__}: {error}')
        raise


if __name__ == '__main__':
    raise SystemExit(main())
