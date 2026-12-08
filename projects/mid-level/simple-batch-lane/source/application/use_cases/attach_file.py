import json
from datetime import timedelta
from pathlib import Path

from domain.catalog import DESTINATIONS
from domain.clock import format_utc, utc_now
from domain.exceptions import FileRefusal
from infrastructure.files.read_records import read_records
from infrastructure.unit_of_work.sqlite_unit_of_work import SqliteUnitOfWork

FORMATS = {"csv": "csv", "json": "json", "parquet": "parquet"}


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
    pending = []
    for index, record in enumerate(records):
        pending.append({
            "source_file": str(file_path),
            "source_format": source_format,
            "raw_payload": json.dumps(record, ensure_ascii=False, sort_keys=True),
            "ingested_at": format_utc(moment + timedelta(microseconds=index)),
            "target_table": target_table,
        })
    with SqliteUnitOfWork(database_path) as unit_of_work:
        unit_of_work.raw_intake.add_pending(pending)
        unit_of_work.commit()
    return len(records)
