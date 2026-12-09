"""Consolidated CSV export. One date folder with the four daily files."""

import csv
import shutil
from pathlib import Path

from domain.enums import DeliveryStatus
from domain.enums import ExportFormat
from domain.enums import RecordType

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
    "late_arrival",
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


class CsvExportWriter:
    name = ExportFormat.CSV.value

    def write(self, output_directory, detail, version, drop_dates=None):
        by_date = _grouped(detail)
        root = Path(output_directory)
        for day in sorted(by_date):
            folder = root / day
            folder.mkdir(parents=True, exist_ok=True)
            rows = by_date[day]
            _write_csv(folder / "daily_operations.csv", DETAIL_COLUMNS, rows)
            _write_csv(folder / "daily_totals.csv", TOTAL_COLUMNS, _totals(rows, version))
            _write_csv(
                folder / "daily_status.csv",
                STATUS_COLUMNS,
                _status_totals(rows, version),
            )
            _write_csv(
                folder / "daily_performance.csv",
                PERFORMANCE_COLUMNS,
                _performance(rows, version),
            )
        for day in drop_dates or ():
            folder = root / day
            if folder.is_dir():
                shutil.rmtree(folder)


def _grouped(detail):
    by_date = {}
    for row in detail:
        by_date.setdefault(row["operation_date"], []).append(row)
    return by_date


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
