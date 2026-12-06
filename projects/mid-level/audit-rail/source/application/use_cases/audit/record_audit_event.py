from datetime import datetime
from enum import Enum

AUDIT_USER = "system"


def record_audit_event(unit_of_work, event_type, entity, old, new):
    unit_of_work.audit_events.save(
        {
            "type": event_type,
            "user": AUDIT_USER,
            "entity": entity,
            "old": _plain(old),
            "new": _plain(new),
        }
    )


def _plain(value):
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    return value
