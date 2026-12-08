import csv
from pathlib import Path

from domain.clock import format_utc, utc_now
from domain.enums import DeliveryStatus
from domain.enums import RecordType
from domain.enums import Stage
from application.use_cases.stage_log import SUCCEEDED
from application.use_cases.stage_log import insert_stage
from infrastructure.databases.sqlite import ConnectionManager

DETAIL_COLUMNS = (
    "record_type",
    "code",
    "collection_code",
    "client_code",
    "client_name",
    "region",
    "status",
    "operation_date",
    "execution_version",
)
TOTAL_COLUMNS = (
    "operation_date",
    "region",
    "client_code",
    "collections",
    "late_deliveries",
    "completed_deliveries",
    "occurrences",
    "execution_version",
)

_COLLECTIONS = """
SELECT
    collections.collection_code,
    collections.status,
    collections.region,
    collections.operation_date,
    clients.client_code,
    clients.name AS client_name
FROM collections
JOIN clients ON clients.id = collections.client_id
"""
_DELIVERIES = """
SELECT
    deliveries.delivery_id,
    deliveries.final_status,
    deliveries.late,
    collections.collection_code,
    collections.region,
    collections.operation_date,
    clients.client_code,
    clients.name AS client_name
FROM deliveries
JOIN collections ON collections.id = deliveries.collection_id
JOIN clients ON clients.id = collections.client_id
"""
_OCCURRENCES = """
SELECT
    occurrences.occurrence_id,
    occurrences.resolution_status,
    collections.collection_code,
    collections.region,
    collections.operation_date,
    clients.client_code,
    clients.name AS client_name
FROM occurrences
JOIN collections ON collections.id = occurrences.collection_id
JOIN clients ON clients.id = collections.client_id
"""


def build_consolidated(database_path, output_directory, clock=None, execution_version=None, stage=None):
    clock = clock or utc_now
    stage = stage or Stage.CONSOLIDATED
    started_at = format_utc(clock())
    version = execution_version or started_at
    manager = ConnectionManager(database_path)
    try:
        manager.initialize()
        rows_read = manager.query(
            "SELECT COUNT(*) AS total FROM raw_intake WHERE status = 'valid'"
        )[0]["total"]
        detail = _detail_rows(
            manager.query(_COLLECTIONS),
            manager.query(_DELIVERIES),
            manager.query(_OCCURRENCES),
            version,
        )
        dates = []
        if detail:
            dates = _write_dates(Path(output_directory), detail, version)
        finished_at = format_utc(clock())
        written = len(detail)
        insert_stage(
            manager,
            stage,
            SUCCEEDED,
            version,
            started_at,
            finished_at,
            rows_read,
            written,
            0,
        )
        manager.commit()
    except Exception:
        manager.rollback()
        raise
    finally:
        manager.close()
    return {
        "rows_read": rows_read,
        "rows_written": written,
        "rows_rejected": 0,
        "started_at": started_at,
        "finished_at": finished_at,
        "execution_version": version,
        "dates": dates,
    }


def _detail_rows(collections, deliveries, occurrences, version):
    rows = []
    for item in sorted(collections, key=lambda row: row["collection_code"]):
        rows.append(_line(
            RecordType.COLLECTION,
            item["collection_code"],
            item["collection_code"],
            item,
            item["status"],
            version,
        ))
    for item in sorted(deliveries, key=lambda row: row["delivery_id"]):
        line = _line(
            RecordType.DELIVERY,
            item["delivery_id"],
            item["collection_code"],
            item,
            item["final_status"],
            version,
        )
        line["late"] = item["late"]
        rows.append(line)
    for item in sorted(occurrences, key=lambda row: row["occurrence_id"]):
        rows.append(_line(
            RecordType.OCCURRENCE,
            item["occurrence_id"],
            item["collection_code"],
            item,
            item["resolution_status"],
            version,
        ))
    return rows


def _line(record_type, code, collection_code, source, status, version):
    return {
        "record_type": record_type.value,
        "code": code,
        "collection_code": collection_code,
        "client_code": source["client_code"],
        "client_name": source["client_name"],
        "region": source["region"],
        "status": status,
        "operation_date": source["operation_date"],
        "execution_version": version,
    }


def _write_dates(output_directory, detail, version):
    by_date = {}
    for row in detail:
        by_date.setdefault(row["operation_date"], []).append(row)
    dates = sorted(by_date)
    for day in dates:
        folder = output_directory / day
        folder.mkdir(parents=True, exist_ok=True)
        rows = by_date[day]
        _write_csv(folder / "daily_operations.csv", DETAIL_COLUMNS, rows)
        _write_csv(folder / "daily_totals.csv", TOTAL_COLUMNS, _totals(rows, version))
    return dates


def _totals(rows, version):
    groups = {}
    for row in rows:
        key = (row["operation_date"], row["region"], row["client_code"])
        group = groups.setdefault(key, {
            "operation_date": row["operation_date"],
            "region": row["region"],
            "client_code": row["client_code"],
            "collections": 0,
            "late_deliveries": 0,
            "completed_deliveries": 0,
            "occurrences": 0,
            "execution_version": version,
        })
        if row["record_type"] == RecordType.COLLECTION.value:
            group["collections"] += 1
        elif row["record_type"] == RecordType.DELIVERY.value:
            if row["late"] == 1:
                group["late_deliveries"] += 1
            if row["status"] == DeliveryStatus.DELIVERED.value:
                group["completed_deliveries"] += 1
        else:
            group["occurrences"] += 1
    return [groups[key] for key in sorted(groups)]


def _write_csv(path, columns, rows):
    with open(str(path), "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row[column] for column in columns})
