import csv
import logging
import os
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
import subprocess
import sys

from dotenv import load_dotenv
from sqlmodel import create_engine, text

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / '.env')
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.job_runner import (  # noqa: E402
    create_run,
    has_completed_for_date,
    claim_processing,
    claim_processing,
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
    with csv_path.open('w', newline='', encoding='utf-8') as destination:
        writer = csv.DictWriter(destination, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            output = dict(row)
            if isinstance(output.get('tags'), (dict, list)):
                import json
                output['tags'] = json.dumps(output['tags'], sort_keys=True)
            writer.writerow(output)
    return csv_path, len(rows)


def main() -> int:
    logger = configure_logging()
    run_id = None
    target_date = resolve_target_date()

    extra = {'job_name': JOB_NAME, 'status': 'starting'}

    try:
        if has_processing_lock(JOB_NAME):
            extra['status'] = 'cancelled'
            logger.info('Another nightly_export instance is already processing', extra=extra)
            return 0

        if has_completed_for_date(JOB_NAME, target_date):
            extra['status'] = 'skipped_duplicate'
            logger.info('Nightly export skipped as duplicate', extra=extra)
            return 0

        run_id = create_run(JOB_NAME, target_date)
        claimed_run_id = claim_processing(JOB_NAME, target_date)
        if claimed_run_id is None:
            extra['status'] = 'cancelled'
            logger.info('Another nightly_export instance is already processing', extra=extra)
            return 0
        run_id = claimed_run_id
        extra['status'] = 'processing'
        logger.info('Nightly export started', extra=extra)

        csv_path, row_count = export_telemetry_csv(target_date)

        pipeline_command = os.environ.get('PIPELINE_COMMAND')
        if pipeline_command:
            command = pipeline_command
        else:
            command = f'{sys.executable} data/pipelines/pipeline.py'
        result = subprocess.run(
            command,
            cwd=ROOT,
            shell=True,
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            error_message = result.stderr.strip() or f'Pipeline subprocess exited {result.returncode}'
            raise RuntimeError(error_message)

        update_run_status(run_id, 'completed')
        extra['status'] = 'completed'
        logger.info(
            'Nightly export finished; csv=%s rows=%d',
            csv_path,
            row_count,
            extra=extra,
        )
        return 0
    except Exception as error:
        if run_id is not None:
            update_run_status(run_id, 'failed', str(error))
        extra['status'] = 'failed'
        logger.error('Nightly export failed: %s', error, extra=extra)
        return 1
    finally:
        if run_id is not None:
            state = __import__('services.job_runner', fromlist=['get_run_state']).get_run_state(JOB_NAME, target_date)
            if state and state['status'] == 'processing':
                update_run_status(run_id, 'failed', 'Process interrupted before terminal status')


if __name__ == '__main__':
    raise SystemExit(main())
