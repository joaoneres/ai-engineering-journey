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
    "unit_code",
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
STATUS_COLUMNS = (
    "operation_date",
    "region",
    "client_code",
    "record_type",
    "status",
    "total",
    "execution_version",
)
PERFORMANCE_COLUMNS = (
    "operation_date",
    "region",
    "client_code",
    "deliveries",
    "late_rate",
    "completion_rate",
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
    clients.name AS client_name,
    units.unit_code
FROM deliveries
JOIN collections ON collections.id = deliveries.collection_id
JOIN clients ON clients.id = collections.client_id
JOIN units ON units.id = deliveries.unit_id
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
            dates = _write_dates(manager, Path(output_directory), detail, version)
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
        "unit_code": source.get("unit_code") or "",
        "region": source["region"],
        "status": status,
        "operation_date": source["operation_date"],
        "execution_version": version,
    }


def _write_dates(manager, output_directory, detail, version):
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
        _write_csv(folder / "daily_status.csv", STATUS_COLUMNS, _status_totals(rows, version))
        _write_csv(folder / "daily_performance.csv", PERFORMANCE_COLUMNS, _performance(rows, version))
        _replace_date(manager, day, rows)
    return dates


def _replace_date(manager, day, rows):
    manager.execute("DELETE FROM daily_operations WHERE operation_date = ?", [day])
    columns = ", ".join(DETAIL_COLUMNS)
    placeholders = ", ".join(["?"] * len(DETAIL_COLUMNS))
    statement = "INSERT INTO daily_operations ({0}) VALUES ({1})".format(columns, placeholders)
    for row in rows:
        manager.execute(statement, [row[column] for column in DETAIL_COLUMNS])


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


def _status_totals(rows, version):
    groups = {}
    for row in rows:
        key = (
            row["operation_date"],
            row["region"],
            row["client_code"],
            row["record_type"],
            row["status"],
        )
        group = groups.setdefault(key, {
            "operation_date": row["operation_date"],
            "region": row["region"],
            "client_code": row["client_code"],
            "record_type": row["record_type"],
            "status": row["status"],
            "total": 0,
            "execution_version": version,
        })
        group["total"] += 1
    return [groups[key] for key in sorted(groups, key=_status_order)]


def _performance(rows, version):
    groups = {}
    for row in rows:
        key = (row["operation_date"], row["region"], row["client_code"])
        group = groups.setdefault(key, {
            "operation_date": row["operation_date"],
            "region": row["region"],
            "client_code": row["client_code"],
            "deliveries": 0,
            "late_deliveries": 0,
            "completed_deliveries": 0,
            "execution_version": version,
        })
        if row["record_type"] != RecordType.DELIVERY.value:
            continue
        group["deliveries"] += 1
        if row["late"] == 1:
            group["late_deliveries"] += 1
        if row["status"] == DeliveryStatus.DELIVERED.value:
            group["completed_deliveries"] += 1
    performance = []
    for key in sorted(groups):
        group = groups[key]
        deliveries = group["deliveries"]
        performance.append({
            "operation_date": group["operation_date"],
            "region": group["region"],
            "client_code": group["client_code"],
            "deliveries": deliveries,
            "late_rate": _rate(group["late_deliveries"], deliveries),
            "completion_rate": _rate(group["completed_deliveries"], deliveries),
            "execution_version": version,
        })
    return performance


def _rate(part, whole):
    if whole == 0:
        return ""
    return "{0:.4f}".format(part / whole)


def _status_order(key):
    record_type, status = key[3], key[4]
    rank = {
        RecordType.COLLECTION.value: 0,
        RecordType.DELIVERY.value: 1,
        RecordType.OCCURRENCE.value: 2,
    }
    return (key[0], key[1], key[2], rank[record_type], status)


def _write_csv(path, columns, rows):
    with open(str(path), "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row[column] for column in columns})
