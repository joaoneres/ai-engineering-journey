import json
from datetime import timedelta
from pathlib import Path

from domain.catalog import DESTINATIONS
from domain.clock import format_utc, utc_now
from domain.exceptions import FileRefusal
from infrastructure.databases.sqlite import ConnectionManager
from infrastructure.files.read_records import read_records

FORMATS = {"csv": "csv", "json": "json", "parquet": "parquet"}

INSERT_INTAKE = """
INSERT INTO raw_intake (
    source_file,
    source_format,
    raw_payload,
    ingested_at,
    status,
    target_table,
    attempt_count
) VALUES (?, ?, ?, ?, 'pending', ?, 0)
"""


def attach_file(database_path, file_path, target_table, clock=None):
    if target_table not in DESTINATIONS:
        raise FileRefusal(
            "target table must be clients, units, collections, deliveries, or occurrences"
        )
    path = Path(file_path)
    source_format = FORMATS.get(path.suffix.lower().lstrip("."))
    if source_format is None:
        suffix = path.suffix.lower().lstrip(".") or "(none)"
        raise FileRefusal("extension '{0}' is not csv, json, or parquet".format(suffix))
    if not path.is_file():
        raise FileRefusal("file not found: {0}".format(file_path))

    records = read_records(str(path), source_format)
    moment = (clock or utc_now)()
    manager = ConnectionManager(database_path)
    try:
        manager.initialize()
        for index, record in enumerate(records):
            payload = json.dumps(record, ensure_ascii=False, sort_keys=True)
            ingested_at = format_utc(moment + timedelta(microseconds=index))
            manager.execute(
                INSERT_INTAKE,
                [str(file_path), source_format, payload, ingested_at, target_table],
            )
        manager.commit()
    except Exception:
        manager.rollback()
        raise
    finally:
        manager.close()
    return len(records)
