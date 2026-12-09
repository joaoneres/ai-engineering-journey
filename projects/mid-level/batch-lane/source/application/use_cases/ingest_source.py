import json
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import as_completed
from datetime import timedelta

from domain.enums import IngestMode
from domain.enums import Stage
from domain.services.clock import format_utc, utc_now
from domain.services.source_delta import changed_records
from domain.services.source_delta import last_business_code
from application.runtime import open_unit_of_work
from application.use_cases.stage_log import SUCCEEDED
from application.use_cases.stage_log import insert_stage
from infrastructure.factories import source_connector

# Cap concurrent origin reads. Extra origins wait. SQLite still writes one at a time.
READ_WORKERS = 4


def ingest_source(database_path, source_name, path=None, clock=None, execution_version=None):
    """Read one named origin into raw_intake. A later load skips unchanged payloads from that origin."""
    connector, batches = _read_origin(source_name, path)
    return _store(database_path, connector, batches, clock, execution_version)


def ingest_sources(database_path, origins, clock=None, execution_version=None):
    """Read many origins, at most READ_WORKERS at once, then write them in order."""
    jobs = _jobs(origins)
    if not jobs:
        return 0
    loaded = _read_parallel(jobs)
    written = 0
    for connector, batches in loaded:
        written += _store(database_path, connector, batches, clock, execution_version)
    return written


def _jobs(origins):
    jobs = []
    for origin in origins:
        if isinstance(origin, (list, tuple)):
            path = origin[1] if len(origin) > 1 else None
            jobs.append((origin[0], path))
        else:
            jobs.append((origin, None))
    return jobs


def _read_origin(source_name, path=None):
    connector = source_connector(source_name, path)
    return connector, _batches(connector)


def _batches(connector):
    read_batches = getattr(connector, "read_batches", None)
    if callable(read_batches):
        items = read_batches()
    else:
        items = [(connector.target_table, connector.read())]
    batches = []
    for item in items:
        if len(item) == 2:
            batches.append((item[0], item[1], connector.source_format))
        else:
            batches.append(item)
    return batches


def _read_parallel(jobs):
    workers = min(READ_WORKERS, len(jobs))
    if workers <= 1:
        return [_read_origin(name, path) for name, path in jobs]
    loaded = [None] * len(jobs)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(_read_origin, name, path): index
            for index, (name, path) in enumerate(jobs)
        }
        for future in as_completed(futures):
            loaded[futures[future]] = future.result()
    return loaded


def _store(database_path, connector, batches, clock, execution_version):
    moment = (clock or utc_now)()
    started_at = format_utc(moment)
    source_file = getattr(connector, "path", connector.name)
    rows_read = 0
    pending = []
    last_point = None
    known_origin = False
    with open_unit_of_work(database_path) as unit_of_work:
        for target, records, source_format in batches:
            rows_read += len(records)
            known = unit_of_work.raw_intake.list_payloads(
                target,
                source_name=connector.name,
            )
            if known:
                known_origin = True
            records = changed_records(records, target, known)
            for record in records:
                pending.append({
                    "source_file": source_file,
                    "source_name": connector.name,
                    "source_format": source_format,
                    "raw_payload": json.dumps(record, ensure_ascii=False, sort_keys=True),
                    "ingested_at": format_utc(
                        moment + timedelta(microseconds=len(pending))
                    ),
                    "target_table": target,
                })
            point = last_business_code(records, target)
            if point is not None:
                last_point = point
        mode = IngestMode.INCREMENTAL if known_origin else IngestMode.BATCH
        unit_of_work.raw_intake.add_pending(pending)
        finished_at = format_utc(moment)
        version = execution_version or started_at
        previous = unit_of_work.checkpoints.get(connector.name)
        if last_point is None and previous is not None:
            last_point = previous["last_point"]
        unit_of_work.checkpoints.upsert({
            "source_name": connector.name,
            "last_point": last_point,
            "interval_start": started_at,
            "interval_end": finished_at,
            "batch_id": version,
            "status": SUCCEEDED.value,
            "quantity": len(pending),
            "updated_at": finished_at,
        })
        insert_stage(
            unit_of_work.run_log,
            Stage.INGESTION,
            SUCCEEDED,
            version,
            started_at,
            finished_at,
            rows_read,
            len(pending),
            0,
            mode.value,
        )
        unit_of_work.commit()
    return len(pending)
