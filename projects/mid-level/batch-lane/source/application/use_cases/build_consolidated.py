from pathlib import Path

from domain.services.clock import format_utc, utc_now
from domain.enums import RecordType
from domain.enums import Stage
from domain.services.lineage import CONSOLIDATED_STAGES
from domain.services.lineage import consolidated_destination
from domain.services.lineage import table_for_record_type
from domain.services.merge import stale_dates
from application.use_cases.stage_log import SUCCEEDED
from application.use_cases.stage_log import insert_stage
from application.runtime import open_unit_of_work
from infrastructure.factories.exports import export_writers


def build_consolidated(
    database_path,
    output_directory,
    clock=None,
    execution_version=None,
    stage=None,
    only_date=None,
):
    clock = clock or utc_now
    stage = stage or Stage.LOAD
    started_at = format_utc(clock())
    version = execution_version or started_at
    with open_unit_of_work(database_path) as unit_of_work:
        rows_read = unit_of_work.raw_intake.count_valid()
        detail = _detail_rows(
            unit_of_work.daily_operations.list_collections(),
            unit_of_work.daily_operations.list_deliveries(),
            unit_of_work.daily_operations.list_occurrences(),
            version,
        )
        if only_date:
            detail = [row for row in detail if row["operation_date"] == only_date]
        dates, dropped = _replace_dates(
            unit_of_work.daily_operations,
            detail,
            only_date=only_date,
        )
        finished_at = format_utc(clock())
        written = len(detail)
        insert_stage(
            unit_of_work.run_log,
            stage,
            SUCCEEDED,
            version,
            started_at,
            finished_at,
            rows_read,
            written,
            0,
            detail="date:{0}".format(only_date) if only_date else None,
        )
        _mark_lineage(unit_of_work, detail, version, finished_at)
        unit_of_work.commit()
    if detail or dropped:
        _write_files(Path(output_directory), detail, version, dropped)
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
        "late_arrival": source.get("late_arrival") or 0,
    }


def _mark_lineage(unit_of_work, detail, version, updated_at):
    for row in detail:
        table = table_for_record_type(row["record_type"])
        if table is None:
            continue
        found = unit_of_work.lineage.get(table, row["code"])
        if found is None:
            continue
        found = dict(found)
        found["stages"] = CONSOLIDATED_STAGES
        found["destination"] = consolidated_destination(table, row["operation_date"])
        found["execution_version"] = version
        found["updated_at"] = updated_at
        unit_of_work.lineage.upsert(found)


def _grouped(detail):
    by_date = {}
    for row in detail:
        by_date.setdefault(row["operation_date"], []).append(row)
    return by_date


def _replace_dates(daily_operations, detail, only_date=None):
    by_date = _grouped(detail)
    if only_date:
        if only_date in by_date:
            daily_operations.replace_date(only_date, by_date[only_date])
            return [only_date], []
        if only_date in daily_operations.list_dates():
            daily_operations.drop_date(only_date)
            return [], [only_date]
        return [], []
    dates = sorted(by_date)
    dropped = stale_dates(daily_operations.list_dates(), dates)
    for day in dates:
        daily_operations.replace_date(day, by_date[day])
    for day in dropped:
        daily_operations.drop_date(day)
    return dates, dropped


def _write_files(output_directory, detail, version, drop_dates):
    for writer in export_writers():
        writer.write(str(output_directory), detail, version, drop_dates=drop_dates)
