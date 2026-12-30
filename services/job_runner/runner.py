from datetime import date, datetime, timezone
from enum import Enum
import os
from pathlib import Path

from sqlalchemy.exc import IntegrityError
from sqlmodel import create_engine, text


JOB_NAME = 'nightly_export'
VALID_STATUSES = ('pending', 'processing', 'completed', 'failed')


class JobStatus(str, Enum):
    pending = 'pending'
    processing = 'processing'
    completed = 'completed'
    failed = 'failed'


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


def create_run(job_name: str, target_date: date) -> str:
    if not target_date:
        raise ValueError('target_date is required')
    if job_name != JOB_NAME:
        raise ValueError('job_name must be nightly_export')

    engine = open_database_engine()
    with engine.begin() as connection:
        row = connection.execute(text("""
            insert into reporting.job_runs
              (job_name, target_date, status, started_at, finished_at, error_message, created_at)
            values
              (:job_name, :target_date, 'pending', null, null, null, now())
            on conflict (job_name, target_date) do nothing
            returning id
        """), {'job_name': job_name, 'target_date': target_date}).first()

    if row is None:
        existing = get_run_state(job_name, target_date)
        if existing is None:
            raise RuntimeError('Unable to create or resolve job run')
        return str(existing['id'])
    return str(row[0])


def update_run_status(
    run_id: str,
    status: JobStatus | str,
    error_message: str | None = None,
) -> None:
    status_value = status.value if isinstance(status, JobStatus) else status
    if status_value not in VALID_STATUSES:
        raise ValueError(f'Invalid job status: {status_value}')

    with open_database_engine().begin() as connection:
        if status_value == JobStatus.processing.value:
            connection.execute(text("""
                update reporting.job_runs
                   set status = 'processing',
                       started_at = coalesce(started_at, now()),
                       finished_at = null,
                       error_message = null
                 where id = :run_id
            """), {'run_id': run_id})
        elif status_value == JobStatus.completed.value:
            connection.execute(text("""
                update reporting.job_runs
                   set status = 'completed',
                       finished_at = now(),
                       error_message = null
                 where id = :run_id
            """), {'run_id': run_id})
        elif status_value == JobStatus.failed.value:
            connection.execute(text("""
                update reporting.job_runs
                   set status = 'failed',
                       finished_at = now(),
                       error_message = :error_message
                 where id = :run_id
            """), {'run_id': run_id, 'error_message': error_message})
        else:
            connection.execute(text("""
                update reporting.job_runs
                   set status = 'pending',
                       finished_at = null,
                       error_message = :error_message
                 where id = :run_id
            """), {'run_id': run_id, 'error_message': error_message})


def claim_processing(job_name: str, target_date: date) -> str | None:
    """Claim the date as processing, or return None if another run has the lock.

    A failed date can be claimed again. The index uq_job_runs_one_processing decides
    when two processes try at the same moment.
    """
    if not target_date:
        raise ValueError('target_date is required')
    try:
        with open_database_engine().begin() as connection:
            row = connection.execute(text("""
                update reporting.job_runs
                   set status = 'processing',
                       started_at = now(),
                       finished_at = null,
                       error_message = null
                 where job_name = :job_name
                   and target_date = :target_date
                   and status in ('pending', 'failed')
                   and not exists (
                     select 1
                     from reporting.job_runs
                     where job_name = :job_name
                       and status = 'processing'
                   )
                returning id
            """), {'job_name': job_name, 'target_date': target_date}).first()
    except IntegrityError:
        return None
    return str(row[0]) if row is not None else None


def get_run_state(job_name: str, target_date: date) -> dict | None:
    engine = open_database_engine()
    with engine.connect() as connection:
        row = connection.execute(text("""
            select id, job_name, target_date, status, started_at,
                   finished_at, error_message, created_at
            from reporting.job_runs
            where job_name = :job_name and target_date = :target_date
        """), {'job_name': job_name, 'target_date': target_date}).mappings().first()
    return dict(row) if row is not None else None


def has_processing_lock(job_name: str = JOB_NAME) -> bool:
    engine = open_database_engine()
    with engine.connect() as connection:
        row = connection.execute(text("""
            select exists (
                select 1 from reporting.job_runs
                where job_name = :job_name and status = 'processing'
            )
        """), {'job_name': job_name}).scalar()
    return bool(row)


def has_completed_for_date(job_name: str, target_date: date) -> bool:
    engine = open_database_engine()
    with engine.connect() as connection:
        row = connection.execute(text("""
            select exists (
                select 1 from reporting.job_runs
                where job_name = :job_name
                  and target_date = :target_date
                  and status = 'completed'
            )
        """), {'job_name': job_name, 'target_date': target_date}).scalar()
    return bool(row)
