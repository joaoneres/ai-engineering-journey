import json
from datetime import datetime, timedelta, timezone
from enum import Enum

from domain.catalog import DESTINATIONS, SPEC
from domain.clock import format_utc, utc_now
from domain.enums import Stage
from domain.enums.parse_enum import parse_enum
from domain.exceptions import ValidationError
from application.use_cases.stage_log import SUCCEEDED
from application.use_cases.stage_log import insert_stage
from infrastructure.unit_of_work.sqlite_unit_of_work import SqliteUnitOfWork

# A new parent id wakes pending children that cite it, even when their wait has not elapsed.
CHILD_LINKS = {
    "clients": (("collections", "client_code"), ("deliveries", "client_code")),
    "units": (("deliveries", "unit"),),
    "collections": (("deliveries", "collection_code"), ("occurrences", "collection_code")),
    "deliveries": (("occurrences", "delivery_id"),),
}
TABLE_RANK = {name: index for index, name in enumerate(DESTINATIONS)}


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
    with SqliteUnitOfWork(database_path) as unit_of_work:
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
        )
        unit_of_work.commit()
    return {
        "rows_read": rows_read,
        "rows_written": rows_written,
        "rows_rejected": rows_rejected,
        "started_at": started_at,
        "finished_at": finished_at,
        "execution_version": version,
    }


def _wake_children(raw_intake, parent_row):
    code = _business_code(parent_row)
    if code is None:
        return []
    woken = []
    for target, field in CHILD_LINKS.get(parent_row["target_table"], ()):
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
    if _blank(code) or not isinstance(code, str):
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
    rank = TABLE_RANK.get(child["target_table"], len(TABLE_RANK))
    insert_at = len(rest)
    for position, row in enumerate(rest):
        if TABLE_RANK.get(row["target_table"], len(TABLE_RANK)) >= rank:
            insert_at = position
            break
    rest.insert(insert_at, child)
    return work[:index] + rest


def _apply_row(unit_of_work, row, now):
    decision = _decide(unit_of_work.records, row)
    if decision["status"] == "valid":
        unit_of_work.records.insert(row["target_table"], decision["values"])
        unit_of_work.raw_intake.mark_valid(row["id"], format_utc(now))
        return "written"
    if decision["status"] == "rejected":
        unit_of_work.raw_intake.mark_rejected(row["id"], decision["reason"])
        return "rejected"
    attempt_count = int(row["attempt_count"]) + 1
    eligible_at = format_utc(now + timedelta(minutes=5 * attempt_count))
    unit_of_work.raw_intake.mark_waiting(
        row["id"],
        decision["reason"],
        attempt_count,
        eligible_at,
    )
    return "pending"


def _decide(records, row):
    target = row["target_table"]
    if target not in DESTINATIONS:
        return {"status": "rejected", "reason": "invalid type: target_table"}
    try:
        payload = json.loads(row["raw_payload"])
    except json.JSONDecodeError:
        return {"status": "rejected", "reason": "invalid type: raw_payload"}
    if not isinstance(payload, dict):
        return {"status": "rejected", "reason": "invalid type: raw_payload"}

    spec = SPEC[target]
    values, failure = _fields(payload, spec["fields"])
    if failure is not None:
        return {"status": "rejected", "reason": failure}

    code = values[spec["code"]]
    if records.find_id(target, code) is not None:
        return {
            "status": "rejected",
            "reason": "business code already exists: {0}".format(code),
        }

    missing = []
    for parent in spec["parents"]:
        raw_code = payload.get(parent.payload)
        if _blank(raw_code):
            if parent.required:
                return {
                    "status": "rejected",
                    "reason": "missing field: {0}".format(parent.payload),
                }
            values[parent.child_column] = None
            continue
        if not isinstance(raw_code, str):
            return {"status": "rejected", "reason": "invalid type: {0}".format(parent.payload)}
        found = records.find_id(parent.parent_table, raw_code)
        if found is None:
            missing.append("{0} {1}".format(parent.payload, raw_code))
            continue
        values[parent.child_column] = found
    if missing:
        return {"status": "pending", "reason": "parent not found: {0}".format(", ".join(missing))}
    return {"status": "valid", "values": values}


def _fields(payload, fields):
    values = {}
    for field in fields:
        raw = payload.get(field.name)
        if _blank(raw):
            if field.required:
                return None, "missing field: {0}".format(field.name)
            values[field.name] = None
            continue
        parsed = _parse(field.kind, raw)
        if parsed is None:
            return None, "invalid type: {0}".format(field.name)
        values[field.name] = parsed
    return values, None


def _parse(kind, raw):
    if isinstance(kind, type) and issubclass(kind, Enum):
        return _parse_enum(kind, raw)
    if kind == "text":
        if isinstance(raw, str):
            return raw
        return None
    if kind == "bool":
        if raw is True or raw == "true":
            return 1
        if raw is False or raw == "false":
            return 0
        return None
    if kind == "date":
        return _parse_date(raw)
    if kind == "timestamp":
        return _parse_timestamp(raw)
    return None


def _parse_enum(enum_type, raw):
    if not isinstance(raw, str):
        return None
    try:
        return parse_enum(enum_type, raw).value
    except ValidationError:
        return None


def _parse_date(raw):
    if not isinstance(raw, str):
        return None
    try:
        datetime.strptime(raw, "%Y-%m-%d")
    except ValueError:
        return None
    return raw


def _parse_timestamp(raw):
    if not isinstance(raw, str):
        return None
    text = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    else:
        parsed = parsed.astimezone(timezone.utc)
    return parsed.strftime("%Y-%m-%dT%H:%M:%SZ")


def _blank(value):
    return value is None or value == ""
