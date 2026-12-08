from collections import namedtuple

Field = namedtuple("Field", ["name", "kind", "required"])
Parent = namedtuple("Parent", ["payload", "parent_table", "child_column", "required"])

DESTINATIONS = ("clients", "collections", "deliveries", "occurrences")

SPEC = {
    "clients": {
        "code": "client_code",
        "fields": (
            Field("client_code", "text", True),
            Field("name", "text", True),
            Field("segment", "text", True),
            Field("city", "text", True),
            Field("state", "text", True),
            Field("region", "text", True),
            Field("active", "bool", True),
        ),
        "parents": (),
    },
    "collections": {
        "code": "collection_code",
        "fields": (
            Field("collection_code", "text", True),
            Field("region", "text", True),
            Field("owner", "text", True),
            Field("status", "text", True),
            Field("expected_deadline", "date", True),
            Field("actual_deadline", "date", False),
            Field("operation_date", "date", True),
        ),
        "parents": (
            Parent("client_code", "clients", "client_id", True),
        ),
    },
    "deliveries": {
        "code": "delivery_id",
        "fields": (
            Field("delivery_id", "text", True),
            Field("region", "text", True),
            Field("unit", "text", True),
            Field("channel", "text", True),
            Field("delivered_at", "date", False),
            Field("original_deadline", "date", True),
            Field("final_status", "text", True),
            Field("late", "bool", True),
            Field("success", "bool", True),
        ),
        "parents": (
            Parent("collection_code", "collections", "collection_id", True),
            Parent("client_code", "clients", "client_id", True),
        ),
    },
    "occurrences": {
        "code": "occurrence_id",
        "fields": (
            Field("occurrence_id", "text", True),
            Field("type", "text", True),
            Field("description", "text", True),
            Field("timestamp", "timestamp", True),
            Field("owner", "text", True),
            Field("severity", "text", True),
            Field("resolution_status", "text", True),
        ),
        "parents": (
            Parent("collection_code", "collections", "collection_id", True),
            Parent("delivery_id", "deliveries", "delivery_id", False),
        ),
    },
}
