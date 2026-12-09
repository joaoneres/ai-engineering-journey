"""Keep one intake row per business code. Newer item time wins; tie uses ingested_at."""

import json


def item_timestamp(target_table, payload):
    """Return the business timestamp, or None when the table has none."""
    if not isinstance(payload, dict):
        return None
    if target_table == "collections":
        value = payload.get("operation_date")
    elif target_table == "deliveries":
        value = payload.get("delivered_at") or payload.get("original_deadline")
    elif target_table == "occurrences":
        value = payload.get("timestamp")
    else:
        return None
    if value is None or value == "":
        return None
    return str(value)


def prefer(left, right):
    """True when left should be kept over right."""
    table = left["target_table"]
    left_time = item_timestamp(table, _payload(left))
    right_time = item_timestamp(table, _payload(right))
    if left_time and right_time and left_time != right_time:
        return left_time > right_time
    return left["ingested_at"] > right["ingested_at"]


def _payload(row):
    try:
        payload = json.loads(row["raw_payload"])
    except (TypeError, json.JSONDecodeError):
        return {}
    if not isinstance(payload, dict):
        return {}
    return payload
