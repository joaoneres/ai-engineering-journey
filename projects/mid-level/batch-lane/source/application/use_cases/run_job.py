import json

from domain.services.catalog import SPEC
from domain.services.catalog import child_links
from domain.services.catalog import queue_rank
from domain.services.clock import format_utc, utc_now
from domain.enums import Stage
from domain.exceptions import BusinessRuleError
from domain.exceptions import ParentNotReady
from domain.exceptions import ValidationError
from domain.services.intake import schedule_retry
from domain.services.intake import transform
from domain.services.intake import validate
from domain.services.late_arrival import PERIOD_TABLES
from domain.services.late_arrival import is_late_arrival
from application.runtime import open_unit_of_work
from application.use_cases.stage_log import SUCCEEDED
from application.use_cases.stage_log import insert_stage


def run_sync(database_path, clock=None, execution_version=None):
    return run_job(
        database_path,
        clock=clock,
        execution_version=execution_version,
        stage=Stage.SYNC,
        pending=True,
    )


def run_job(database_path, clock=None, execution_version=None, stage=None, pending=False):
    clock = clock or utc_now
    if stage is None:
        stage = Stage.SYNC if pending else Stage.QUEUE_PASS
    started = clock()
    started_at = format_utc(started)
    version = execution_version or started_at
    rows_read = 0
    rows_written = 0
    rows_rejected = 0
    rows_pending = 0
    with open_unit_of_work(database_path) as unit_of_work:
        work = unit_of_work.raw_intake.list_queue(None if pending else started_at)
        index = 0
        while index < len(work):
            row = work[index]
            index += 1
            rows_read += 1
            outcome = _apply_row(unit_of_work, row, started)
            woken = []
            if outcome == "written":
                rows_written += 1
                woken = _wake_children(unit_of_work.raw_intake, row)
            elif outcome == "rejected":
                rows_rejected += 1
            elif outcome == "pending":
                rows_pending += 1
            else:
                raise RuntimeError("unknown row outcome")
            unit_of_work.commit()
            for child in woken:
                work = _place_at_group_front(work, index, child)
        finished_at = format_utc(clock())
        if rows_read != rows_written + rows_rejected + rows_pending:
            raise RuntimeError("run counts do not balance")
        _record_pass(
            unit_of_work,
            version,
            started_at,
            finished_at,
            rows_read,
            rows_written,
            rows_rejected,
            rows_pending,
        )
        unit_of_work.commit()
    return {
        "rows_read": rows_read,
        "rows_written": rows_written,
        "rows_rejected": rows_rejected,
        "rows_delayed": rows_pending,
        "started_at": started_at,
        "finished_at": finished_at,
        "execution_version": version,
    }


def _wake_children(raw_intake, parent_row):
    code = _business_code(parent_row)
    if code is None:
        return []
    woken = []
    for target, field in child_links(parent_row["target_table"]):
        for child in raw_intake.list_pending_for(target):
            if not _cites(child, field, code):
                continue
            raw_intake.clear_wait(child["id"])
            child["next_eligible_at"] = None
            woken.append(child)
    return woken


def _business_code(row):
    try:
        payload = json.loads(row["raw_payload"])
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    code = payload.get(SPEC[row["target_table"]]["code"])
    if code is None or code == "" or not isinstance(code, str):
        return None
    return code


def _cites(row, field, code):
    try:
        payload = json.loads(row["raw_payload"])
    except json.JSONDecodeError:
        return False
    return isinstance(payload, dict) and payload.get(field) == code


def _place_at_group_front(work, index, child):
    if any(row["id"] == child["id"] for row in work[:index]):
        return work
    rest = [row for row in work[index:] if row["id"] != child["id"]]
    rank = queue_rank(child["target_table"])
    insert_at = len(rest)
    for position, row in enumerate(rest):
        if queue_rank(row["target_table"]) >= rank:
            insert_at = position
            break
    rest.insert(insert_at, child)
    return work[:index] + rest


def _apply_row(unit_of_work, row, now):
    try:
        target, values = validate(unit_of_work.records, row)
    except ParentNotReady as error:
        attempt, eligible_at = schedule_retry(now, row["attempt_count"])
        unit_of_work.raw_intake.mark_waiting(row["id"], str(error), attempt, eligible_at)
        return "pending"
    except (ValidationError, BusinessRuleError) as error:
        unit_of_work.raw_intake.mark_rejected(row["id"], str(error))
        return "rejected"
    record = transform(target, values)
    _load(unit_of_work, row, record, now)
    return "written"


def _load(unit_of_work, row, record, now):
    """Store one transformed record and mark its intake row valid."""
    late = 1 if _late_arrival(unit_of_work, row) else 0
    if record.table in PERIOD_TABLES:
        record.values["late_arrival"] = late
    unit_of_work.records.insert(record.table, record.values)
    unit_of_work.raw_intake.mark_valid(row["id"], format_utc(now), late)


def _late_arrival(unit_of_work, row):
    try:
        payload = json.loads(row["raw_payload"])
    except json.JSONDecodeError:
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    target = row["target_table"]
    if target == "collections":
        day = payload.get("operation_date")
    elif target in ("deliveries", "occurrences"):
        day = unit_of_work.records.lookup(
            "collections", payload.get("collection_code"), "operation_date"
        )
    else:
        day = None
    closed = set()
    if day and unit_of_work.daily_operations.has_date(day):
        closed.add(day)
    return is_late_arrival(target, day, closed)


def _record_pass(unit_of_work, version, started_at, finished_at, rows_read, rows_written, rows_rejected, rows_delayed):
    """Record validation, transformation, and load. Each keeps its own counts."""
    accepted = rows_written
    _insert(
        unit_of_work,
        Stage.VALIDATION,
        version,
        started_at,
        finished_at,
        rows_read,
        accepted,
        rows_rejected,
        rows_delayed=rows_delayed,
    )
    _insert(unit_of_work, Stage.TRANSFORMATION, version, started_at, finished_at, accepted, accepted, 0)
    _insert(unit_of_work, Stage.LOAD, version, started_at, finished_at, accepted, accepted, 0)


def _insert(unit_of_work, stage, version, started_at, finished_at, rows_read, rows_written, rows_rejected, rows_delayed=0):
    insert_stage(
        unit_of_work.run_log,
        stage,
        SUCCEEDED,
        version,
        started_at,
        finished_at,
        rows_read,
        rows_written,
        rows_rejected,
        rows_inserted=rows_written,
        rows_delayed=rows_delayed,
    )
