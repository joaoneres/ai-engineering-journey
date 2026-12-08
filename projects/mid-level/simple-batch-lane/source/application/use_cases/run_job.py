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
from infrastructure.databases.sqlite import TABLES, ConnectionManager

QUEUE = """
SELECT *
FROM raw_intake
WHERE status = 'pending'
  AND (next_eligible_at IS NULL OR next_eligible_at <= ?)
ORDER BY CASE target_table
    WHEN 'clients' THEN 0
    WHEN 'units' THEN 1
    WHEN 'collections' THEN 2
    WHEN 'deliveries' THEN 3
    WHEN 'occurrences' THEN 4
    ELSE 5
END,
ingested_at DESC
"""


def run_job(database_path, clock=None, execution_version=None, stage=None):
    clock = clock or utc_now
    stage = stage or Stage.QUEUE_PASS
    started = clock()
    started_at = format_utc(started)
    version = execution_version or started_at
    manager = ConnectionManager(database_path)
    rows_read = 0
    rows_written = 0
    rows_rejected = 0
    rows_pending = 0
    try:
        manager.initialize()
        rows = manager.query(QUEUE, [started_at])
        for row in rows:
            rows_read += 1
            outcome = _apply_row(manager, row, started)
            if outcome == "written":
                rows_written += 1
            elif outcome == "rejected":
                rows_rejected += 1
            elif outcome == "pending":
                rows_pending += 1
            else:
                raise RuntimeError("unknown row outcome")
            manager.commit()
        finished_at = format_utc(clock())
        if rows_read != rows_written + rows_rejected + rows_pending:
            raise RuntimeError("run counts do not balance")
        insert_stage(
            manager,
            stage,
            SUCCEEDED,
            version,
            started_at,
            finished_at,
            rows_read,
            rows_written,
            rows_rejected,
        )
        manager.commit()
    except Exception:
        manager.rollback()
        raise
    finally:
        manager.close()
    return {
        "rows_read": rows_read,
        "rows_written": rows_written,
        "rows_rejected": rows_rejected,
        "started_at": started_at,
        "finished_at": finished_at,
        "execution_version": version,
    }


def _apply_row(manager, row, now):
    decision = _decide(manager, row)
    if decision["status"] == "valid":
        columns = list(decision["values"])
        placeholders = ", ".join(["?"] * len(columns))
        column_list = ", ".join(columns)
        manager.execute(
            "INSERT INTO {0} ({1}) VALUES ({2})".format(
                row["target_table"], column_list, placeholders
            ),
            [decision["values"][column] for column in columns],
        )
        manager.execute(
            """
            UPDATE raw_intake
            SET status = 'valid',
                rejection_reason = NULL,
                processed_at = ?,
                next_eligible_at = NULL
            WHERE id = ?
            """,
            [format_utc(now), row["id"]],
        )
        return "written"
    if decision["status"] == "rejected":
        manager.execute(
            """
            UPDATE raw_intake
            SET status = 'rejected',
                rejection_reason = ?,
                next_eligible_at = NULL
            WHERE id = ?
            """,
            [decision["reason"], row["id"]],
        )
        return "rejected"
    attempt_count = int(row["attempt_count"]) + 1
    eligible_at = format_utc(now + timedelta(minutes=5 * attempt_count))
    manager.execute(
        """
        UPDATE raw_intake
        SET status = 'pending',
            rejection_reason = ?,
            attempt_count = ?,
            next_eligible_at = ?
        WHERE id = ?
        """,
        [decision["reason"], attempt_count, eligible_at, row["id"]],
    )
    return "pending"


def _decide(manager, row):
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
    existing = manager.query(
        "SELECT id FROM {0} WHERE {1} = ?".format(target, TABLES[target]),
        [code],
    )
    if existing:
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
        found = manager.query(
            "SELECT id FROM {0} WHERE {1} = ?".format(parent.parent_table, TABLES[parent.parent_table]),
            [raw_code],
        )
        if not found:
            missing.append("{0} {1}".format(parent.payload, raw_code))
            continue
        values[parent.child_column] = found[0]["id"]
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
