"""Replay one date or one origin without duplicating keys or rewriting other dates."""

import json
from datetime import timedelta

from domain.enums import SourceName
from domain.exceptions import FileRefusal
from domain.services.clock import format_utc, utc_now
from application.runtime import open_unit_of_work
from application.use_cases.build_consolidated import build_consolidated
from application.use_cases.ingest_source import ingest_source
from application.use_cases.run_job import run_job
from infrastructure.factories import source_connector


def reprocess(
    database_path,
    output_directory,
    day=None,
    source_name=None,
    path=None,
    clock=None,
):
    """Reprocess one operation date or one named origin."""
    if (day is None) == (source_name is None):
        raise FileRefusal("reprocess must be a date or a source")
    if day is not None:
        _require_date(day)
        result = build_consolidated(
            database_path,
            output_directory,
            clock=clock,
            only_date=day,
        )
        result["kind"] = "date"
        result["ingested"] = 0
        return result
    if source_name not in [item.value for item in SourceName]:
        raise FileRefusal("source must be {0}".format(SourceName.accepted_label()))
    return _source(
        database_path,
        output_directory,
        source_name,
        path,
        clock,
    )


def _source(database_path, output_directory, source_name, path, clock):
    clock = clock or utc_now
    started = clock()
    ingested = ingest_source(
        database_path,
        source_name,
        path=path,
        clock=lambda: started,
        execution_version=format_utc(started),
    )
    job = {
        "rows_written": 0,
        "rows_updated": 0,
        "rows_rejected": 0,
        "rows_deduplicated": 0,
    }
    if ingested:
        job = run_job(
            database_path,
            clock=lambda: started + timedelta(seconds=1),
            execution_version=format_utc(started),
        )
    dates = []
    written = 0
    version = format_utc(started)
    if ingested:
        dates = _touched_dates(database_path, source_name, format_utc(started))
        for day in dates:
            result = build_consolidated(
                database_path,
                output_directory,
                clock=lambda: started + timedelta(seconds=2),
                execution_version=version,
                only_date=day,
            )
            written += result["rows_written"]
    return {
        "kind": "source",
        "source_name": source_name,
        "ingested": ingested,
        "rows_read": job.get("rows_read", 0),
        "rows_written": written,
        "rows_rejected": job.get("rows_rejected", 0),
        "rows_updated": job.get("rows_updated", 0),
        "rows_deduplicated": job.get("rows_deduplicated", 0),
        "dates": dates,
        "execution_version": version,
        "started_at": format_utc(started),
        "finished_at": format_utc(started + timedelta(seconds=2)),
    }


def _touched_dates(database_path, source_name, ingested_at):
    connector = source_connector(source_name)
    target = connector.target_table
    with open_unit_of_work(database_path) as unit_of_work:
        rows = unit_of_work.raw_intake.list_since(source_name, ingested_at)
        payloads = [_payload(row) for row in rows]
        dates = set()
        for payload in payloads:
            for day in _payload_dates(unit_of_work, target, payload):
                if day:
                    dates.add(day)
        return sorted(dates)


def _payload_dates(unit_of_work, target, payload):
    if target == "collections":
        return [payload.get("operation_date")]
    if target in ("deliveries", "occurrences"):
        day = unit_of_work.records.lookup(
            "collections",
            payload.get("collection_code"),
            "operation_date",
        )
        return [day]
    if target == "clients":
        return unit_of_work.daily_operations.list_dates_for("client_code", payload.get("client_code"))
    if target == "units":
        return unit_of_work.daily_operations.list_dates_for("unit_code", payload.get("unit_code"))
    return []


def _payload(row):
    try:
        payload = json.loads(row["raw_payload"])
    except (TypeError, json.JSONDecodeError):
        return {}
    if not isinstance(payload, dict):
        return {}
    return payload


def _require_date(day):
    parts = day.split("-")
    if len(day) != 10 or len(parts) != 3:
        raise FileRefusal("date must be YYYY-MM-DD")
    if not all(part.isdigit() for part in parts):
        raise FileRefusal("date must be YYYY-MM-DD")
    if len(parts[0]) != 4 or len(parts[1]) != 2 or len(parts[2]) != 2:
        raise FileRefusal("date must be YYYY-MM-DD")
