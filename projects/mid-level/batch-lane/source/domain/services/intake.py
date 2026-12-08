import json
from datetime import datetime, timedelta, timezone
from enum import Enum

from domain.services.catalog import DESTINATIONS, SPEC
from domain.services.clock import format_utc
from domain.entities.operational_record import build_record
from domain.enums.parse_enum import parse_enum
from domain.exceptions import BusinessRuleError
from domain.exceptions import ParentNotReady
from domain.exceptions import ValidationError


def accept(records, row):
    """Validate a raw row and build the operational record."""
    target, values = validate(records, row)
    return transform(target, values)


def validate(records, row):
    """Accept, reject, or wait. This does not build or store the record."""
    target = row["target_table"]
    if target not in DESTINATIONS:
        raise ValidationError("invalid type: target_table")
    payload = _payload(row["raw_payload"])
    spec = SPEC[target]
    values = _fields(payload, spec["fields"])
    code = values[spec["code"]]
    if records.find_id(target, code) is not None:
        raise BusinessRuleError("business code already exists: {0}".format(code))
    missing = []
    for parent in spec["parents"]:
        raw_code = payload.get(parent.payload)
        if _blank(raw_code):
            if parent.required:
                raise ValidationError("missing field: {0}".format(parent.payload))
            values[parent.child_column] = None
            continue
        if not isinstance(raw_code, str):
            raise ValidationError("invalid type: {0}".format(parent.payload))
        found = records.find_id(parent.parent_table, raw_code)
        if found is None:
            missing.append("{0} {1}".format(parent.payload, raw_code))
            continue
        values[parent.child_column] = found
    if missing:
        raise ParentNotReady("parent not found: {0}".format(", ".join(missing)))
    return target, values


def transform(target, values):
    """Build the operational record from values that already passed validation."""
    return build_record(target, values)


def schedule_retry(now, attempt_count):
    attempt = int(attempt_count) + 1
    when = format_utc(now + timedelta(minutes=5 * attempt))
    return attempt, when


def _payload(raw_payload):
    try:
        payload = json.loads(raw_payload)
    except json.JSONDecodeError:
        raise ValidationError("invalid type: raw_payload")
    if not isinstance(payload, dict):
        raise ValidationError("invalid type: raw_payload")
    return payload


def _fields(payload, fields):
    values = {}
    for field in fields:
        raw = payload.get(field.name)
        if _blank(raw):
            if field.required:
                raise ValidationError("missing field: {0}".format(field.name))
            values[field.name] = None
            continue
        values[field.name] = _parse(field.kind, field.name, raw)
    return values


def _parse(kind, name, raw):
    if isinstance(kind, type) and issubclass(kind, Enum):
        return _parse_enum(kind, name, raw)
    if kind == "text":
        if isinstance(raw, str):
            return raw
        raise ValidationError("invalid type: {0}".format(name))
    if kind == "bool":
        if raw is True or raw == "true":
            return 1
        if raw is False or raw == "false":
            return 0
        raise ValidationError("invalid type: {0}".format(name))
    if kind == "date":
        return _parse_date(name, raw)
    if kind == "timestamp":
        return _parse_timestamp(name, raw)
    raise ValidationError("invalid type: {0}".format(name))


def _parse_enum(enum_type, name, raw):
    if not isinstance(raw, str):
        raise ValidationError("invalid type: {0}".format(name))
    try:
        return parse_enum(enum_type, raw).value
    except ValidationError:
        raise ValidationError("invalid type: {0}".format(name))


def _parse_date(name, raw):
    if not isinstance(raw, str):
        raise ValidationError("invalid type: {0}".format(name))
    try:
        datetime.strptime(raw, "%Y-%m-%d")
    except ValueError:
        raise ValidationError("invalid type: {0}".format(name))
    return raw


def _parse_timestamp(name, raw):
    if not isinstance(raw, str):
        raise ValidationError("invalid type: {0}".format(name))
    text = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        raise ValidationError("invalid type: {0}".format(name))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    else:
        parsed = parsed.astimezone(timezone.utc)
    return parsed.strftime("%Y-%m-%dT%H:%M:%SZ")


def _blank(value):
    return value is None or value == ""
